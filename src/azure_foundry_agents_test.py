#!/usr/bin/env python3
"""
Azure AI Foundry Agents API RAG Performance Test
===============================================

Single file test harness for Azure AI Foundry Agents API with Azure AI Search RAG.
All dependencies inlined for easy customer sharing.

Usage:
    python azure_foundry_agents_test.py

Requirements:
    pip install azure-ai-projects azure-identity azure-search-documents openai python-dotenv opentelemetry-api opentelemetry-sdk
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

# Azure AI Foundry imports
from azure.ai.projects import AIProjectClient
from azure.identity import DefaultAzureCredential

# Agents models
from azure.ai.agents.models import (
    AgentThreadCreationOptions,
    ThreadMessageOptions,
    FileSearchTool,
    AgentsNamedToolChoice,
    FilePurpose,
)

# Azure Search imports
from azure.search.documents import SearchClient
from azure.search.documents.models import VectorizedQuery
from azure.core.credentials import AzureKeyCredential

# OpenAI for embeddings
from openai import AsyncAzureOpenAI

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

        service_name = os.getenv("OTEL_SERVICE_NAME", "foundry-agents-test")
        os.environ.setdefault("OTEL_SERVICE_NAME", service_name)

        # Azure Monitor configuration if connection string provided
        connection_string = os.getenv("APPLICATIONINSIGHTS_CONNECTION_STRING")
        if connection_string:
            try:
                from azure.monitor.opentelemetry import configure_azure_monitor
                configure_azure_monitor(connection_string=connection_string)
                logger.info("Azure Monitor tracing configured (foundry agents)")
            except Exception as amex:
                logger.warning(f"Azure Monitor configuration failed (foundry agents): {amex}")

        # Instrument OpenAI SDK for span emission (for embeddings)
        try:
            from opentelemetry.instrumentation.openai_v2 import OpenAIInstrumentor
            OpenAIInstrumentor().instrument()
            logger.info("OpenAI SDK instrumentation enabled")
        except Exception as oex:
            logger.warning(f"OpenAI SDK instrumentation failed: {oex}")

        # Store tracer and meter for test usage
        self.tracer = trace.get_tracer(__name__)
        self.meter = metrics.get_meter(__name__)

        # Performance metrics
        self.api_latency = self.meter.create_histogram("api_latency", description="API call latency in seconds")
        self.requests_total = self.meter.create_counter("requests_total", description="Total API requests")
        self.errors_total = self.meter.create_counter("errors_total", description="Total API errors")

    def close(self):
        """Close any telemetry resources"""
        pass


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

            # Initialize Azure OpenAI client for embeddings
            if self.config.openai_key:
                from openai import AzureOpenAI
                self.openai_client = AzureOpenAI(
                    azure_endpoint=self.config.openai_endpoint,
                    api_key=self.config.openai_key,
                    api_version=self.config.openai_api_version
                )
                logger.info("AzureOpenAI embeddings client initialized with API key")
            else:
                try:
                    from azure.identity import DefaultAzureCredential
                    from openai import AzureOpenAI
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

            # Create vectorized query
            vector_query = VectorizedQuery(
                vector=query_embedding,
                k_nearest_neighbors=top_k,
                fields="contentVector"
            )

            # Perform hybrid search
            search_results = self.search_client.search(
                search_text=query,
                vector_queries=[vector_query],
                top=top_k,
                select=["content", "title", "url"]
            )

            # Convert to SearchResult objects
            results = []
            for result in search_results:
                results.append(SearchResult(
                    content=result.get('content', ''),
                    title=result.get('title', 'Unknown'),
                    source=result.get('url', ''),
                    score=result.get('@search.score', 0.0)
                ))

            return results

        except Exception as e:
            logger.error(f"Search failed: {e}")
            return []


# =============================================================================
# MAIN TEST HARNESS
# =============================================================================

@dataclass
class TestResults:
    """Test results structure with scenario information"""
    success_rate: float
    successful_tests: int
    total_tests: int
    average_api_time: float
    average_total_time: float
    average_citations: float
    failures: List[str]
    results: List[Dict[str, Any]]
    scenario: str = "UNKNOWN"


class AzureFoundryAgentsTest:
    """Azure AI Foundry Agents API test harness with RAG scenarios

    TEST SCENARIOS:
    ==============
    
    1. FILE_SEARCH_BASELINE - Built-in file_search tool with vector store attachment
       - Uses agent's native file_search capability
       - Documents pre-uploaded and attached to vector store
       - Activated by: AGENTS_VECTOR_STORE_BASELINE=true
    
    2. AZURE_AI_SEARCH_RAG - External Azure AI Search for document retrieval
       - Custom retrieval using Azure AI Search hybrid search
       - Context injected into prompt before sending to agent
       - Activated by: AGENTS_VECTOR_STORE_BASELINE=false (default)
    """

    def __init__(self):
        # Load environment
        load_environment_variables()
        self.env_vars = get_env_vars()

        # Initialize telemetry
        self.telemetry = SimpleTelemetry()
        self.tracer = self.telemetry.tracer

        # Initialize clients
        self.client = None
        self.agent = None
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
        self.vector_store_mode = os.getenv("AGENTS_VECTOR_STORE_BASELINE", "false").lower() == "true"

    async def initialize(self) -> bool:
        """Initialize Azure AI Foundry client and create agent"""
        try:
            with self.tracer.start_as_current_span("foundry_agents_initialize") as span:
                # Initialize AI Foundry project client
                project_endpoint = self.env_vars.get("AI_FOUNDRY_PROJECT_ENDPOINT")
                if not project_endpoint:
                    raise ValueError("Missing AI_FOUNDRY_PROJECT_ENDPOINT")
                
                credential = DefaultAzureCredential()
                self.client = AIProjectClient(
                    endpoint=project_endpoint,
                    credential=credential
                )

                # Initialize Azure AI Search RAG if needed
                if not self.vector_store_mode:
                    search_config = SearchConfig(
                        search_endpoint=self.env_vars.get("AZURE_SEARCH_ENDPOINT"),
                        search_key=self.env_vars.get("AZURE_SEARCH_KEY"),
                        index_name=self.env_vars.get("AZURE_SEARCH_INDEX_NAME", "power-platform-docs"),
                        openai_endpoint=self.env_vars.get("AZURE_OPENAI_ENDPOINT"),
                        openai_key=self.env_vars.get("AZURE_OPENAI_API_KEY"),
                        openai_api_version=self.env_vars.get("AZURE_OPENAI_API_VERSION", "2024-12-01-preview"),
                        embedding_deployment=self.env_vars.get("AZURE_EMBEDDING_DEPLOYMENT", "text-embedding-3-small")
                    )
                    self.search_rag = SimpleAzureAISearchRAG(search_config)

                # Create agent with file_search tool
                deployment_name = self.env_vars.get("AGENTS_MODEL_DEPLOYMENT", "gpt-4o-mini")
                
                # Create FileSearchTool
                if self.vector_store_mode:
                    # Upload file and create vector store for FILE_SEARCH_BASELINE scenario
                    logger.info("Vector store mode enabled - uploading file and creating vector store")
                    
                    # Check if file exists
                    if not os.path.exists(self.file_path):
                        raise FileNotFoundError(f"File not found: {self.file_path}")
                    
                    # Upload the file
                    logger.info(f"Uploading file: {self.file_path}")
                    self.uploaded_file = self.client.agents.files.upload_and_poll(
                        file_path=self.file_path, 
                        purpose=FilePurpose.AGENTS
                    )
                    logger.info(f"Uploaded file, file ID: {self.uploaded_file.id}")
                    
                    # Create vector store with the uploaded file
                    logger.info("Creating vector store with uploaded file")
                    self.vector_store = self.client.agents.vector_stores.create_and_poll(
                        file_ids=[self.uploaded_file.id], 
                        name="power-platform-vectorstore"
                    )
                    logger.info(f"Created vector store, vector store ID: {self.vector_store.id}")
                    
                    # Create FileSearchTool with vector store
                    file_search_tool = FileSearchTool(vector_store_ids=[self.vector_store.id])
                else:
                    # Create FileSearchTool without vector store for AZURE_AI_SEARCH_RAG scenario
                    file_search_tool = FileSearchTool()
                
                logger.info("FileSearchTool created successfully")

                # Create agent with correct tool structure
                logger.info("Creating agent...")
                agent = self.client.agents.create_agent(
                    model=deployment_name,
                    name="RAG Test Agent",
                    instructions="You are a helpful assistant with access to relevant documents. Use the file_search tool to find relevant information to answer questions about Power Platform licensing and features.",
                    tools=file_search_tool.definitions,
                    tool_resources=file_search_tool.resources
                )
                logger.info(f"Agent creation completed, Agent ID: {agent.id}")
                
                # Store the agent
                self.agent = agent

                span.set_attribute("test.agent_id", self.agent.id)
                span.set_attribute("test.vector_store_mode", self.vector_store_mode)
                if self.vector_store_mode and self.vector_store:
                    span.set_attribute("test.vector_store_id", self.vector_store.id)
                    span.set_attribute("test.uploaded_file_id", self.uploaded_file.id)

                logger.info(f"Foundry Agents API initialized (vector_store_mode={self.vector_store_mode}). Agent ID: {self.agent.id}")
                if self.vector_store_mode:
                    logger.info(f"Vector store created with file: {self.file_path} (ID: {self.vector_store.id})")
                
                return True

        except Exception as e:
            logger.error(f"Failed to initialize Foundry Agents API: {e}")
            return False

    async def run_single_test(self, iteration: int) -> Dict[str, Any]:
        """Run a single test iteration for the configured scenario"""
        scenario_name = "FILE_SEARCH_BASELINE" if self.vector_store_mode else "AZURE_AI_SEARCH_RAG"
        return await self._run_single_test_internal(iteration, scenario_name)

    async def _run_single_test_internal(self, iteration: int, scenario_name: str) -> Dict[str, Any]:
        """Internal test execution for any scenario"""
        start_time = time.time()

        with self.tracer.start_as_current_span(f"foundry_agents_test_{iteration}") as span:
            span.set_attribute("test.scenario", scenario_name)
            try:
                # Get context from Azure AI Search if not using vector store mode
                context = ""
                context_time = 0.0
                
                if not self.vector_store_mode and self.search_rag:
                    context_start = time.time()
                    search_results = await self.search_rag.get_context_for_query(self.test_prompt)
                    context_time = time.time() - context_start
                    
                    if search_results:
                        context_chunks = []
                        for result in search_results:
                            context_chunks.append(f"Title: {result.title}\nSource: {result.source}\nContent: {result.content}\n")
                        context = "\n---\n".join(context_chunks)

                # Enhanced prompt with context
                if context:
                    enhanced_prompt = f"""Based on the following context, please answer the question:

Context:
{context}

Question: {self.test_prompt}

Please provide a comprehensive answer based on the context provided."""
                else:
                    enhanced_prompt = self.test_prompt

                run = None
                thread_id = None

                # Create thread before timing (setup phase)
                thread = self.client.agents.threads.create()

                # Send message to the thread before timing (setup phase)
                self.client.agents.messages.create(
                    thread_id=thread.id,
                    role="user",
                    content=enhanced_prompt
                )

                # Start timing for API execution
                api_start = time.time()

                # Create run with file_search tool if in vector store mode
                if self.vector_store_mode:
                    tool_choice = AgentsNamedToolChoice(type="file_search")
                    run = self.client.agents.runs.create(
                        thread_id=thread.id,
                        agent_id=self.agent.id,
                        tool_choice=tool_choice
                    )
                else:
                    run = self.client.agents.runs.create(
                        thread_id=thread.id,
                        agent_id=self.agent.id
                    )

                # Poll until completion
                while run.status in ["queued", "in_progress"]:
                    time.sleep(1)  # Simple 1-second polling
                    run = self.client.agents.runs.get(
                        thread_id=thread.id,
                        run_id=run.id
                    )
                
                thread_id = thread.id

                api_time = time.time() - api_start

                response_start = time.time()
                messages = self.client.agents.messages.list(thread_id=thread_id)
                response_time = time.time() - response_start

                total_time = time.time() - start_time
                round_trip_time = total_time  # explicit naming for parity with customer CHAT TIMER

                # Extract response content using official Azure AI Agents SDK properties
                response_content = ""
                citation_count = 0

                try:
                    # Use the official SDK helper properties
                    for msg in messages:
                        if msg.role == "assistant":
                            # Use the text_messages helper property from the SDK
                            if msg.text_messages:
                                for text_msg in msg.text_messages:
                                    response_content += text_msg.text.value
                            
                            # Use the file_citation_annotations helper property for accurate citation counting
                            # This counts citations specifically from the file_search tool
                            citation_count += len(msg.file_citation_annotations)
                            
                            # Break after first assistant message (most recent response)
                            if response_content:
                                break

                except Exception as e:
                    logger.error(f"Error extracting message content: {e}")
                    response_content = "Error extracting response content"

                # Record metrics
                self.telemetry.api_latency.record(api_time, {"api": "foundry_agents"})
                self.telemetry.requests_total.add(1, {"api": "foundry_agents", "status": "success"})

                span.set_attribute("test.success", True)
                span.set_attribute("test.api_time", api_time)
                span.set_attribute("test.total_time", total_time)
                span.set_attribute("test.citation_count", citation_count)
                span.set_attribute("test.scenario", scenario_name)

                return {
                    "success": True,
                    "api_time": api_time,
                    "total_time": total_time,
                    "round_trip_time": round_trip_time,
                    "ui_response_time": response_time,
                    "context_time": context_time,
                    "citation_count": citation_count,
                    "response_content": response_content,
                    "iteration": iteration,
                    "retries": 0,
                    "scenario": scenario_name
                }

            except Exception as e:
                error_msg = f"Test iteration {iteration} failed: {e}"
                logger.error(error_msg)
                
                self.telemetry.errors_total.add(1, {"api": "foundry_agents"})
                span.set_attribute("test.success", False)
                span.set_attribute("test.error", str(e))
                span.set_attribute("test.scenario", scenario_name)

                return {
                    "success": False,
                    "api_time": 0.0,
                    "total_time": time.time() - start_time,
                    "round_trip_time": 0.0,
                    "ui_response_time": 0.0,
                    "context_time": 0.0,
                    "citation_count": 0,
                    "response_content": "",
                    "error": error_msg,
                    "iteration": iteration,
                    "retries": 0,
                    "scenario": scenario_name
                }

    async def run_tests(self) -> TestResults:
        """Run all test iterations for the configured scenario"""
        scenario_name = "FILE_SEARCH_BASELINE" if self.vector_store_mode else "AZURE_AI_SEARCH_RAG"
        
        logger.info(f"Starting Foundry Agents API tests - {self.iterations} iterations")
        logger.info(f"Scenario: {scenario_name}")

        results = []
        for i in range(self.iterations):
            logger.info(f"Running iteration {i+1}/{self.iterations} ({scenario_name})")
            result = await self.run_single_test(i+1)
            results.append(result)

        # Calculate aggregate metrics
        successful_results = [r for r in results if r["success"]]
        success_rate = len(successful_results) / len(results) if results else 0.0

        average_api_time = sum(r["api_time"] for r in successful_results) / len(successful_results) if successful_results else 0.0
        average_total_time = sum(r["total_time"] for r in successful_results) / len(successful_results) if successful_results else 0.0
        average_citations = sum(r["citation_count"] for r in successful_results) / len(successful_results) if successful_results else 0.0

        failures = [r.get("error", "Unknown error") for r in results if not r["success"]]

        logger.info(f"Foundry Agents API tests completed - Success rate: {success_rate:.1%}")

        return TestResults(
            success_rate=success_rate,
            successful_tests=len(successful_results),
            total_tests=len(results),
            average_api_time=average_api_time,
            average_total_time=average_total_time,
            average_citations=average_citations,
            failures=failures,
            results=results,
            scenario=scenario_name
        )

    async def cleanup(self):
        """Clean up resources"""
        try:
            if self.agent and self.client:
                self.client.agents.delete_agent(self.agent.id)
                logger.info(f"Agent {self.agent.id} deleted")
        except Exception as e:
            logger.error(f"Error during agent cleanup: {e}")

        try:
            if self.vector_store_mode and self.vector_store and self.client:
                self.client.agents.vector_stores.delete(self.vector_store.id)
                logger.info(f"Vector store {self.vector_store.id} deleted")
        except Exception as e:
            logger.error(f"Error during vector store cleanup: {e}")
            
        try:
            if self.vector_store_mode and self.uploaded_file and self.client:
                self.client.agents.files.delete(file_id=self.uploaded_file.id)
                logger.info(f"Uploaded file {self.uploaded_file.id} deleted")
        except Exception as e:
            logger.error(f"Error during file cleanup: {e}")

        try:
            if self.telemetry:
                self.telemetry.close()
        except Exception as e:
            logger.error(f"Error closing telemetry: {e}")

    def save_results(self, results: TestResults, run_dir: str = None) -> str:
        """Save results to JSON file in proper directory structure"""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        
        if run_dir:
            # Use provided directory (from comparison framework)
            filename = Path(run_dir) / f"foundry_agents_results_{timestamp}.json"
        else:
            # Create results directory structure for standalone runs
            project_root = Path(__file__).parent.parent
            results_dir = project_root / "results"
            run_dir = results_dir / f"run_{timestamp}"
            run_dir.mkdir(parents=True, exist_ok=True)
            filename = run_dir / f"foundry_agents_results_{timestamp}.json"

        # Prepare results for JSON serialization
        results_dict = {
            "test_metadata": {
                "timestamp": datetime.now().isoformat(),
                "iterations": self.iterations,
                "vector_store_mode": self.vector_store_mode,
                "test_prompt": self.test_prompt,
                "scenario": results.scenario
            },
            "summary": {
                "success_rate": results.success_rate,
                "successful_tests": results.successful_tests,
                "total_tests": results.total_tests,
                "average_api_time": results.average_api_time,
                "average_total_time": results.average_total_time,
                "average_citations": results.average_citations,
                "failures": results.failures
            },
            "results": results.results
        }

        with open(filename, 'w', encoding='utf-8') as f:
            json.dump(results_dict, f, indent=2, ensure_ascii=False)

        return str(filename)


# =============================================================================
# MAIN EXECUTION
# =============================================================================

async def main():
    """Main execution function"""
    print("AZURE AI FOUNDRY AGENTS API RAG TEST")
    print("=" * 50)
    
    tester = AzureFoundryAgentsTest()
    
    if not await tester.initialize():
        print("Failed to initialize Foundry Agents API")
        return False
    
    try:
        results = await tester.run_tests()
        
        # Save results only when running standalone (not when called from run_comparison.py)
        filename = tester.save_results(results)
        
        # Print summary
        print("\nTEST RESULTS:")
        print(f"   Success Rate: {results.success_rate:.1%}")
        print(f"   Avg API Time: {results.average_api_time:.2f}s")
        print(f"   Avg Citations: {results.average_citations:.1f}")
        print(f"Results saved to: {filename}")
        
        return True
        
    finally:
        await tester.cleanup()


if __name__ == "__main__":
    try:
        success = asyncio.run(main())
        if not success:
            sys.exit(1)
    except KeyboardInterrupt:
        print("\nTest interrupted by user")
        sys.exit(1)
    except Exception as e:
        print(f"Unexpected error: {e}")
        logger.error(f"Unexpected error: {e}", exc_info=True)
        sys.exit(1)