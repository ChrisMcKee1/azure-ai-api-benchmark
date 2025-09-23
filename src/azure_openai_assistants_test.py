#!/usr/bin/env python3
"""
Azure OpenAI Assistants API RAG Performance Test
================================================

Single file test harness for Azure OpenAI Assistants API with Azure AI Search RAG.
All dependencies inlined for easy customer sharing.

Usage:
    python azure_openai_assistants_test.py

Requirements:
    pip install openai azure-search-documents python-dotenv opentelemetry-api opentelemetry-sdk
"""

import os
import sys
import asyncio
import json
import logging
import time
from datetime import datetime
from typing import Dict, List, Any, Optional
from dataclasses import dataclass
from pathlib import Path

# OpenAI imports
from openai import AsyncAzureOpenAI

# Azure Search imports
from azure.search.documents import SearchClient
from azure.search.documents.models import VectorizedQuery
from azure.core.credentials import AzureKeyCredential

# Azure OpenAI for embeddings (sync client for embeddings)
from openai import AzureOpenAI

# OpenTelemetry (basic setup for performance tracking)
from opentelemetry import trace, metrics
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.metrics import MeterProvider


# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


# =============================================================================
# ENVIRONMENT CONFIGURATION (inlined from setup/config/env_config.py)
# =============================================================================

def load_environment_variables():
    """Load environment variables from .env file"""
    try:
        from dotenv import load_dotenv
        env_path = Path('.env')
        if env_path.exists():
            load_dotenv(env_path)
            print(f"Loaded environment variables from {env_path}")
        else:
            load_dotenv()
            print("Loaded environment variables from .env file")
    except ImportError:
        print("python-dotenv not available, using system environment variables only")


def get_env_vars():
    """Get environment variables as a dictionary"""
    return dict(os.environ)


# =============================================================================
# TELEMETRY SETUP (simplified from shared/telemetry/otel_config.py)
# =============================================================================

class SimpleTelemetry:
    """Simplified telemetry setup for customer demo (Azure Monitor + optional OTLP + OpenAI instrumentation)"""

    def __init__(self):
        # Content capture flags
        if os.getenv("CAPTURE_MESSAGE_CONTENT", "false").lower() == "true":
            os.environ["OTEL_INSTRUMENTATION_GENAI_CAPTURE_MESSAGE_CONTENT"] = "true"
            os.environ["AZURE_TRACING_GEN_AI_CONTENT_RECORDING_ENABLED"] = "true"

        service_name = os.getenv("OTEL_SERVICE_NAME", "openai-assistants-test")
        os.environ.setdefault("OTEL_SERVICE_NAME", service_name)

        # Azure Monitor configuration if connection string provided
        connection_string = os.getenv("APPLICATIONINSIGHTS_CONNECTION_STRING")
        if connection_string:
            try:
                from azure.monitor.opentelemetry import configure_azure_monitor
                configure_azure_monitor(connection_string=connection_string)
                logger.info("Azure Monitor tracing configured (assistants)")
            except Exception as amex:
                logger.warning(f"Azure Monitor configuration failed (assistants): {amex}")

        # Instrument OpenAI SDK for span emission
        try:
            from opentelemetry.instrumentation.openai_v2 import OpenAIInstrumentor
            OpenAIInstrumentor().instrument()
            logger.info("OpenAI SDK instrumentation enabled")
        except Exception as oex:
            logger.warning(f"OpenAI SDK instrumentation failed: {oex}")

        if not isinstance(trace.get_tracer_provider(), TracerProvider):
            trace.set_tracer_provider(TracerProvider())

        otlp_endpoint = os.getenv("OTEL_EXPORTER_OTLP_ENDPOINT")
        if otlp_endpoint:
            try:
                from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
                from opentelemetry.exporter.otlp.proto.http.metric_exporter import OTLPMetricExporter
                from opentelemetry.sdk.trace.export import BatchSpanProcessor
                from opentelemetry.sdk.metrics import MeterProvider
                from opentelemetry.sdk.metrics.export import PeriodicExportingMetricReader
                span_exporter = OTLPSpanExporter(endpoint=f"{otlp_endpoint}/v1/traces")
                metric_exporter = OTLPMetricExporter(endpoint=f"{otlp_endpoint}/v1/metrics")
                provider = trace.get_tracer_provider()
                if isinstance(provider, TracerProvider):
                    provider.add_span_processor(BatchSpanProcessor(span_exporter))
                metrics.set_meter_provider(MeterProvider(
                    metric_readers=[PeriodicExportingMetricReader(metric_exporter)]
                ))
                logger.info("OTLP exporter configured (assistants)")
            except Exception as tex:
                logger.warning(f"OTLP exporter setup failed (assistants): {tex}")

        # Ensure MeterProvider exists
        from opentelemetry.sdk.metrics import MeterProvider as MP
        if not isinstance(metrics.get_meter_provider(), MP):
            metrics.set_meter_provider(MP())

        self.tracer = trace.get_tracer(__name__)
        self.meter = metrics.get_meter(__name__)

        # Performance metrics
        self.api_latency = self.meter.create_histogram("api_latency", description="API call latency in seconds")
        self.requests_total = self.meter.create_counter("requests_total", description="Total API requests")
        self.errors_total = self.meter.create_counter("errors_total", description="Total API errors")

    def get_tracer(self, _name: str):
        return self.tracer

    def get_meter(self, _name: str):
        return self.meter


# =============================================================================
# AZURE AI SEARCH RAG (simplified from shared/utils/azure_ai_search_rag.py)
# =============================================================================

@dataclass
class SearchResult:
    """Search result with content and metadata"""
    content: str
    title: str
    source: str
    score: float


@dataclass
class SearchConfig:
    """Configuration for Azure AI Search"""
    search_endpoint: str
    search_key: str
    index_name: str
    openai_endpoint: str
    openai_key: str
    openai_api_version: str
    embedding_deployment: str


class SimpleAzureAISearchRAG:
    """Simplified Azure AI Search RAG for customer demo"""

    def __init__(self, config: SearchConfig):
        self.config = config
        self.search_client = None
        self.openai_client = None
        self._initialize_clients()

    def _initialize_clients(self):
        """Initialize Azure AI Search and OpenAI clients"""
        try:
            # Initialize search client
            credential = AzureKeyCredential(self.config.search_key)
            self.search_client = SearchClient(
                endpoint=self.config.search_endpoint,
                index_name=self.config.index_name,
                credential=credential
            )

            # Initialize Azure OpenAI client for embeddings (API key or AAD fallback)
            if self.config.openai_key:
                self.openai_client = AzureOpenAI(
                    azure_endpoint=self.config.openai_endpoint,
                    api_key=self.config.openai_key,
                    api_version=self.config.openai_api_version
                )
                logger.info("AzureOpenAI embeddings client initialized with API key")
            else:
                try:
                    from azure.identity import DefaultAzureCredential
                    credential = DefaultAzureCredential()

                    def token_provider():
                        return credential.get_token("https://cognitiveservices.azure.com/.default").token

                    self.openai_client = AzureOpenAI(
                        azure_endpoint=self.config.openai_endpoint,
                        api_version=self.config.openai_api_version,
                        azure_ad_token_provider=token_provider
                    )
                    logger.info("AzureOpenAI embeddings client initialized with AAD token provider (no AZURE_OPENAI_API_KEY set)")
                except Exception as auth_ex:
                    logger.error(f"Failed AAD token provider initialization for embeddings client: {auth_ex}")
                    raise

            logger.info("Azure AI Search and OpenAI clients initialized")

        except Exception as e:
            logger.error(f"Failed to initialize clients: {e}")
            raise

    async def get_context_for_query(self, query: str, top_k: int = 5) -> List[SearchResult]:
        """Get relevant context for a query using vector similarity search"""
        try:
            # Generate embedding for the query
            embedding_response = self.openai_client.embeddings.create(
                input=query,
                model=self.config.embedding_deployment
            )
            query_embedding = embedding_response.data[0].embedding

            # Create vector query
            vector_query = VectorizedQuery(
                vector=query_embedding,
                k_nearest_neighbors=top_k,
                fields="content_vector"
            )

            # Perform hybrid search (vector + text)
            search_results = self.search_client.search(
                search_text=query,
                vector_queries=[vector_query],
                select=["content", "title", "source"],
                top=top_k
            )

            # Convert to SearchResult objects
            results = []
            for result in search_results:
                results.append(SearchResult(
                    content=result.get("content", ""),
                    title=result.get("title", "Unknown"),
                    source=result.get("source", "Unknown"),
                    score=result.get("@search.score", 0.0)
                ))

            logger.info(f"Found {len(results)} relevant documents for query")
            return results

        except Exception as e:
            logger.error(f"Search failed: {e}")
            return []


# =============================================================================
# MAIN TEST HARNESS
# =============================================================================

class AzureOpenAIAssistantsTest:
    """Azure OpenAI Assistants API RAG Test Harness

    SCENARIOS TESTED:
    =================

    1. Vector Store Baseline Scenario (file_search tool):
       - What: Assistants API with built-in file_search tool
       - Mode: ASSISTANTS_VECTOR_STORE_BASELINE=true

    2. Azure AI Search RAG Scenario (external retrieval):
       - What: Assistants API with external Azure AI Search for document retrieval
       - Mode: ASSISTANTS_VECTOR_STORE_BASELINE=false (default)
    """

    def __init__(self):
        # Load environment
        load_environment_variables()
        self.env_vars = get_env_vars()

        # Initialize telemetry
        self.telemetry = SimpleTelemetry()
        self.tracer = self.telemetry.get_tracer("openai-assistants-test")

        # Initialize clients
        self.client = None
        self.assistant = None
        self.search_rag = None
        self.uploaded_file = None
        self.vector_store = None

        # Simple test configuration
        self.iterations = int(os.getenv('TEST_ITERATIONS', '10'))
        self.test_prompt = os.getenv(
            'TEST_PROMPT',
            'What are the key licensing considerations for Power Platform?'
        )
        
        # File path for vector store scenario
        self.file_path = 'Power-Platform-Licensing-Guide-September-2025-PUB-V2.pdf'

        # Scenario configuration - simple boolean
        self.vector_store_mode = os.getenv("ASSISTANTS_VECTOR_STORE_BASELINE", "false").lower() == "true"

    async def initialize(self) -> bool:
        """Initialize Azure OpenAI client and create assistant"""
        try:
            with self.tracer.start_as_current_span("openai_assistants_initialize") as span:
                # Initialize Azure OpenAI client
                azure_openai_endpoint = self.env_vars.get("AZURE_OPENAI_ENDPOINT")
                azure_openai_api_key = self.env_vars.get("AZURE_OPENAI_API_KEY")
                api_version = self.env_vars.get("AZURE_OPENAI_API_VERSION", "2024-05-01-preview")

                if not azure_openai_endpoint:
                    raise ValueError("Missing AZURE_OPENAI_ENDPOINT")

                if azure_openai_api_key:
                    self.client = AsyncAzureOpenAI(
                        azure_endpoint=azure_openai_endpoint,
                        api_key=azure_openai_api_key,
                        api_version=api_version
                    )
                else:
                    # Attempt AAD token auth fallback
                    try:
                        from azure.identity import DefaultAzureCredential
                        credential = DefaultAzureCredential()

                        def token_provider():
                            return credential.get_token("https://cognitiveservices.azure.com/.default").token

                        self.client = AsyncAzureOpenAI(
                            azure_endpoint=azure_openai_endpoint,
                            api_version=api_version,
                            azure_ad_token_provider=token_provider
                        )
                        logger.info("AsyncAzureOpenAI client initialized with AAD token provider (no AZURE_OPENAI_API_KEY set)")
                    except Exception as auth_ex:
                        raise ValueError(f"Failed to initialize OpenAI client via AAD: {auth_ex}")

                # Initialize Azure AI Search RAG
                search_config = SearchConfig(
                    search_endpoint=self.env_vars.get("AZURE_SEARCH_ENDPOINT"),
                    search_key=self.env_vars.get("AZURE_SEARCH_KEY"),
                    index_name=self.env_vars.get("AZURE_SEARCH_INDEX_NAME", "power-platform-docs"),
                    openai_endpoint=azure_openai_endpoint,
                    openai_key=azure_openai_api_key,
                    openai_api_version=self.env_vars.get("AZURE_OPENAI_API_VERSION", "2024-08-01-preview"),
                    embedding_deployment=self.env_vars.get("AZURE_OPENAI_EMBEDDING_DEPLOYMENT", "text-embedding-ada-002")
                )

                self.search_rag = SimpleAzureAISearchRAG(search_config)

                # Create assistant
                model_deployment = self.env_vars.get("ASSISTANTS_MODEL_DEPLOYMENT", "gpt-4o-mini")

                # Configure assistant based on scenario mode
                assistant_config = {
                    "model": model_deployment,
                    "name": "powerplatform-assistants-rag-test",
                    "instructions": """You are a helpful AI assistant specializing in Microsoft Power Platform.
                    Use the provided context and file_search tool to answer questions accurately with proper citations about Power Platform licensing and features."""
                }

                # Add file_search tool and vector store for vector store baseline scenario
                if self.vector_store_mode:
                    logger.info("Vector store mode enabled - uploading file and creating vector store")
                    
                    # Check if file exists
                    if not os.path.exists(self.file_path):
                        raise FileNotFoundError(f"File not found: {self.file_path}")
                    
                    # Upload the file
                    logger.info(f"Uploading file: {self.file_path}")
                    with open(self.file_path, "rb") as f:
                        self.uploaded_file = await self.client.files.create(
                            file=f, 
                            purpose="assistants"
                        )
                    logger.info(f"Uploaded file, file ID: {self.uploaded_file.id}")
                    
                    # For SDK versions that don't support direct vector store creation,
                    # we'll attach the file to the assistant's tool_resources
                    logger.info("Configuring assistant with file_search tool and uploaded file")
                    
                    # Add file_search tool and file attachment to assistant configuration
                    assistant_config["tools"] = [{"type": "file_search"}]
                    # Note: In some SDK versions, files are attached via tool_resources or message attachments
                    # We'll use message attachments in the test methods instead
                    
                    logger.info("Assistant configured with file_search tool - files will be attached via message attachments")
                else:
                    logger.info("Assistant configured without file_search tool for Azure AI Search RAG scenario")

                self.assistant = await self.client.beta.assistants.create(**assistant_config)

                span.set_attribute("assistant.id", self.assistant.id)
                span.set_attribute("assistant.model", model_deployment)
                span.set_attribute("assistant.vector_store_mode", self.vector_store_mode)
                span.set_attribute("assistant.has_file_search", self.vector_store_mode)
                if self.vector_store_mode and self.uploaded_file:
                    span.set_attribute("assistant.uploaded_file_id", self.uploaded_file.id)

                logger.info(f"OpenAI Assistants API initialized. Assistant ID: {self.assistant.id}, Vector Store Mode: {self.vector_store_mode}")
                if self.vector_store_mode:
                    logger.info(f"File uploaded for attachment: {self.file_path} (ID: {self.uploaded_file.id})")
                return True

        except Exception as e:
            logger.error(f"Failed to initialize OpenAI Assistants API: {e}")
            return False

    async def run_single_test(self, iteration: int) -> Dict[str, Any]:
        """
        Run a single test iteration using the configured scenario.

        Delegates to scenario-specific methods based on ASSISTANTS_VECTOR_STORE_BASELINE flag.
        """
        if self.vector_store_mode:
            return await self.run_vector_store_baseline_test(iteration)
        else:
            return await self.run_azure_ai_search_rag_test(iteration)

    async def run_vector_store_baseline_test(self, iteration: int) -> Dict[str, Any]:
        """
        SCENARIO 1: Vector Store Baseline (file_search tool)

        What: Tests Assistants API with built-in file_search tool
        How: Uses assistant.tools=[{"type": "file_search"}] with vector_store attached
        Unique: Native file search capability with pre-indexed documents
        """
        start_time = time.time()

        with self.tracer.start_as_current_span(f"assistants_vector_store_test_{iteration}") as span:
            try:
                # No external retrieval - documents are pre-attached to vector store
                context_time = 0.0
                search_results = []

                # Simple prompt (file_search tool will handle retrieval)
                prompt = self.test_prompt

                # Create thread before timing (setup phase)
                thread = await self.client.beta.threads.create()

                # Send message with file attachment for file_search (setup phase - not part of AI processing)
                if self.uploaded_file:
                    await self.client.beta.threads.messages.create(
                        thread_id=thread.id,
                        role="user",
                        content=prompt,
                        attachments=[
                            {"file_id": self.uploaded_file.id, "tools": [{"type": "file_search"}]}
                        ]
                    )
                else:
                    await self.client.beta.threads.messages.create(
                        thread_id=thread.id,
                        role="user",
                        content=prompt
                    )

                # Start timing for AI processing only (run creation → completion)
                api_start = time.time()

                # Run with file_search tool (if assistant configured with it)
                run = await self.client.beta.threads.runs.create(
                    thread_id=thread.id,
                    assistant_id=self.assistant.id,
                    max_prompt_tokens=50000,
                    max_completion_tokens=4096
                )

                # Poll for completion
                while run.status in ['queued', 'in_progress', 'cancelling']:
                    await asyncio.sleep(1)  # Simple 1-second polling
                    run = await self.client.beta.threads.runs.retrieve(
                        thread_id=thread.id,
                        run_id=run.id
                    )

                api_time = time.time() - api_start

                # Check for failures
                if run.status == "failed":
                    if hasattr(run, 'last_error') and run.last_error:
                        if run.last_error.code == 'rate_limit_exceeded':
                            logger.error(f"Rate limit exceeded - iteration {iteration}")
                            raise Exception(f"Rate limit exceeded: {run.last_error.message}")

                # Get response
                response_start = time.time()
                messages = await self.client.beta.threads.messages.list(thread_id=thread.id)
                response_time = time.time() - response_start

                total_time = time.time() - start_time

                # Extract response and citations
                response_content, citation_count = self._extract_response_and_citations(messages)

                # Record metrics
                self.telemetry.api_latency.record(api_time, {"api": "openai_assistants"})
                self.telemetry.requests_total.add(1, {"api": "openai_assistants", "status": "success"})

                span.set_attribute("test.success", True)
                span.set_attribute("test.scenario", "vector_store_baseline")
                span.set_attribute("test.api_time", api_time)
                span.set_attribute("test.total_time", total_time)
                span.set_attribute("test.citation_count", citation_count)

                return {
                    "iteration": iteration,
                    "scenario": "vector_store_baseline",
                    "scenario_description": "Assistants API with file_search tool (vector store baseline)",
                    "success": True,
                    "api_time": api_time,
                    "total_time": total_time,
                    "round_trip_time": total_time,
                    "response_time": response_time,
                    "context_time": context_time,
                    "citation_count": citation_count,
                    "search_results_count": len(search_results),
                    "thread_id": thread.id,
                    "run_id": run.id,
                    "run_status": run.status,
                    "vector_store_mode": self.vector_store_mode
                }

            except Exception as e:
                return self._handle_test_error(iteration, "vector_store_baseline", e, start_time)

    async def run_azure_ai_search_rag_test(self, iteration: int) -> Dict[str, Any]:
        """
        SCENARIO 2: Azure AI Search RAG (external retrieval)

        What: Tests Assistants API with external Azure AI Search for document retrieval
        How: Retrieves context using Azure AI Search hybrid search, then sends enriched prompt
        Unique: External RAG pattern integration for dynamic document search
        """
        start_time = time.time()

        with self.tracer.start_as_current_span(f"assistants_azure_search_test_{iteration}") as span:
            try:
                # Get context from Azure AI Search
                context_start = time.time()
                search_results = await self.search_rag.get_context_for_query(self.test_prompt)
                context_time = time.time() - context_start

                # Build context for the prompt
                context_text = "\n\n".join([
                    f"Source: {result.source}\nContent: {result.content}"
                    for result in search_results[:3]  # Top 3 results
                ])

                # Enhanced prompt with context
                enhanced_prompt = f"""Based on the following context, please answer the question:

Context:
{context_text}

Question: {self.test_prompt}

Please provide citations for your answer."""

                # Create thread before timing (setup phase)
                thread = await self.client.beta.threads.create()

                # Send message with context (setup phase - not part of AI processing)
                await self.client.beta.threads.messages.create(
                    thread_id=thread.id,
                    role="user",
                    content=enhanced_prompt
                )

                # Start timing for AI processing only (run creation → completion)
                api_start = time.time()

                # Run without file_search tool (using external retrieval)
                run = await self.client.beta.threads.runs.create(
                    thread_id=thread.id,
                    assistant_id=self.assistant.id,
                    max_prompt_tokens=50000,
                    max_completion_tokens=4096
                )

                # Poll for completion
                while run.status in ['queued', 'in_progress', 'cancelling']:
                    await asyncio.sleep(1)  # Simple 1-second polling
                    run = await self.client.beta.threads.runs.retrieve(
                        thread_id=thread.id,
                        run_id=run.id
                    )

                api_time = time.time() - api_start

                # Check for failures
                if run.status == "failed":
                    if hasattr(run, 'last_error') and run.last_error:
                        if run.last_error.code == 'rate_limit_exceeded':
                            logger.error(f"Rate limit exceeded - iteration {iteration}")
                            raise Exception(f"Rate limit exceeded: {run.last_error.message}")

                # Get response
                response_start = time.time()
                messages = await self.client.beta.threads.messages.list(thread_id=thread.id)
                response_time = time.time() - response_start

                total_time = time.time() - start_time

                # Extract response and citations
                response_content, citation_count = self._extract_response_and_citations(messages)

                # Record metrics
                self.telemetry.api_latency.record(api_time, {"api": "openai_assistants"})
                self.telemetry.requests_total.add(1, {"api": "openai_assistants", "status": "success"})

                span.set_attribute("test.success", True)
                span.set_attribute("test.scenario", "azure_ai_search_rag")
                span.set_attribute("test.api_time", api_time)
                span.set_attribute("test.total_time", total_time)
                span.set_attribute("test.citation_count", citation_count)

                return {
                    "iteration": iteration,
                    "scenario": "azure_ai_search_rag",
                    "scenario_description": "Assistants API with Azure AI Search external retrieval",
                    "success": True,
                    "api_time": api_time,
                    "total_time": total_time,
                    "round_trip_time": total_time,
                    "response_time": response_time,
                    "context_time": context_time,
                    "citation_count": citation_count,
                    "search_results_count": len(search_results),
                    "thread_id": thread.id,
                    "run_id": run.id,
                    "run_status": run.status,
                    "vector_store_mode": self.vector_store_mode
                }

            except Exception as e:
                return self._handle_test_error(iteration, "azure_ai_search_rag", e, start_time)

    def _extract_response_and_citations(self, messages) -> tuple[str, int]:
        """
        Helper method to extract response content and count citations.

        Uses official OpenAI SDK annotation pattern from Microsoft documentation.
        This ensures accurate citation counting from file_search tool.

        Returns:
            tuple: (response_content, citation_count)
        """
        response_content = ""
        citation_count = 0

        # Process messages - handle different message structures
        message_list = messages.data if hasattr(messages, 'data') else messages

        for msg in message_list:
            if msg.role == "assistant":
                if msg.content and len(msg.content) > 0:
                    for content_block in msg.content:
                        if hasattr(content_block, 'text'):
                            message_content = content_block.text
                            processed_content = message_content.value
                            response_content += processed_content
                            
                            # Use official SDK annotation pattern from Microsoft documentation
                            # Count file_citation annotations (created by file_search tool)
                            if hasattr(message_content, 'annotations'):
                                for annotation in message_content.annotations:
                                    # Count file citations specifically (as per MS docs)
                                    if hasattr(annotation, 'file_citation') and annotation.file_citation:
                                        citation_count += 1

        return response_content, citation_count

    def _handle_test_error(self, iteration: int, scenario: str, error: Exception, start_time: float) -> Dict[str, Any]:
        """
        Helper method to handle test errors consistently.

        Args:
            iteration: Test iteration number
            scenario: Scenario name being tested
            error: Exception that occurred
            start_time: Test start time for calculating total time

        Returns:
            Dict: Error result dictionary
        """
        error_msg = str(error)
        logger.error(f"Test iteration {iteration} ({scenario}) failed: {error_msg}")

        # Handle rate limit errors with retry
        if "rate_limit_exceeded" in error_msg.lower() or "429" in error_msg:
            logger.warning(f"Rate limit encountered for iteration {iteration} ({scenario})")

        self.telemetry.errors_total.add(1, {"api": "openai_assistants", "error": type(error).__name__})

        return {
            "iteration": iteration,
            "scenario": scenario,
            "scenario_description": f"Assistants API {scenario} scenario",
            "success": False,
            "error": error_msg,
            "api_time": 0.0,
            "total_time": time.time() - start_time,
            "citation_count": 0
        }

    async def run_tests(self) -> Dict[str, Any]:
        """Run the complete test suite with scenario tracking"""
        # Determine current scenario
        scenario = "vector_store_baseline" if self.vector_store_mode else "azure_ai_search_rag"
        scenario_description = (
            "Assistants API with file_search tool (vector store baseline)"
            if self.vector_store_mode
            else "Assistants API with Azure AI Search external retrieval"
        )

        print(f"AZURE OPENAI ASSISTANTS API - Starting {self.iterations} iterations")
        print(f"Active Scenario: {scenario}")
        print(f"Description: {scenario_description}")
        print(f"Configuration: vector_store_mode={self.vector_store_mode}")
        print("=" * 80)

        logger.info(f"Starting OpenAI Assistants API tests - {self.iterations} iterations")
        logger.info(f"Scenario: {scenario} - {scenario_description}")

        results = []
        for i in range(self.iterations):
            logger.info(f"Running iteration {i+1}/{self.iterations} ({scenario})")
            result = await self.run_single_test(i+1)
            results.append(result)  # unified for fair comparison

        # Calculate summary statistics
        successful_results = [r for r in results if r["success"]]
        success_rate = len(successful_results) / len(results) if results else 0

        avg_api_time = sum(r["api_time"] for r in successful_results) / len(successful_results) if successful_results else 0
        avg_total_time = sum(r["total_time"] for r in successful_results) / len(successful_results) if successful_results else 0
        avg_citations = sum(r["citation_count"] for r in successful_results) / len(successful_results) if successful_results else 0

        summary = {
            "api_name": "Azure OpenAI Assistants API",
            "scenario": scenario,
            "scenario_description": scenario_description,
            "total_requests": len(results),
            "successful_requests": len(successful_results),
            "success_rate": success_rate * 100,
            "average_api_time": avg_api_time,
            "average_total_time": avg_total_time,
            "average_citations": avg_citations,
            "results": results
        }

        logger.info(f"OpenAI Assistants API tests completed - Success rate: {success_rate:.1%}")
        return summary

    async def cleanup(self):
        """Cleanup resources"""
        try:
            if self.assistant and self.client:
                await self.client.beta.assistants.delete(self.assistant.id)
                logger.info(f"Cleaned up assistant: {self.assistant.id}")
        except Exception as e:
            logger.error(f"Error during assistant cleanup: {e}")
            
        try:
            if self.vector_store_mode and self.uploaded_file and self.client:
                await self.client.files.delete(self.uploaded_file.id)
                logger.info(f"Cleaned up uploaded file: {self.uploaded_file.id}")
        except Exception as e:
            logger.error(f"Error during file cleanup: {e}")

        try:
            if self.client:
                await self.client.close()
        except Exception as e:
            logger.error(f"Error during client cleanup: {e}")


# =============================================================================
# MAIN ENTRY POINT
# =============================================================================

async def main():
    """Main entry point for OpenAI Assistants API testing"""
    print("AZURE OPENAI ASSISTANTS API RAG TEST")
    print("=" * 50)

    test_harness = AzureOpenAIAssistantsTest()

    try:
        # Initialize
        if not await test_harness.initialize():
            print("Initialization failed")
            return None

        # Run tests
        results = await test_harness.run_tests()

        # Display results
        print("\nTEST RESULTS:")
        print(f"   Success Rate: {results['success_rate']:.1f}%")
        print(f"   Avg API Time: {results['average_api_time']:.2f}s")
        print(f"   Avg Citations: {results['average_citations']:.1f}")

        # Save results to proper directory structure
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        
        # Create results directory for standalone runs
        results_dir = os.path.join("results", f"run_{timestamp}")
        os.makedirs(results_dir, exist_ok=True)
        
        results_file = os.path.join(results_dir, f"openai_assistants_results_{timestamp}.json")

        with open(results_file, 'w') as f:
            json.dump(results, f, indent=2)

        print(f"Results saved to: {results_file}")
        return results

    except Exception as e:
        print(f"Test failed: {e}")
        return None

    finally:
        await test_harness.cleanup()


if __name__ == "__main__":
    asyncio.run(main())