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
            print(f"✅ Loaded environment variables from {env_path}")
        else:
            load_dotenv()
            print("✅ Loaded environment variables from .env file")
    except ImportError:
        print("⚠️  python-dotenv not available, using system environment variables only")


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
    raw_data: List[Dict[str, Any]]
    scenario: str = "UNKNOWN"


class AzureFoundryAgentsTest:
    """Azure AI Foundry Agents API test harness with multiple RAG scenarios

    TEST SCENARIOS:
    ==============
    
    1. FILE_SEARCH_BASELINE - Built-in file_search tool with vector store attachment
       - Uses agent's native file_search capability
       - Documents pre-uploaded and attached to vector store
       - Most direct comparison to customer's file_search approach
       - Activated by: USE_VECTOR_STORE_BASELINE=true
    
    2. AZURE_AI_SEARCH_RAG - External Azure AI Search for document retrieval
       - Custom retrieval using Azure AI Search hybrid search
       - Documents indexed in external search service
       - Context injected into prompt before sending to agent
       - Activated by: USE_VECTOR_STORE_BASELINE=false
    
    CONFIGURATION FLAGS:
    ===================
    - AGENTS_MANUAL_POLLING=true -> explicit thread/run polling loop (vs shortcut)
    - USE_VECTOR_STORE_BASELINE=true -> FILE_SEARCH_BASELINE scenario
    - AGENTS_POLL_INTERVAL_SECONDS (default 1) -> polling frequency
    - AGENTS_RATE_LIMIT_RETRIES (default 2) -> retry attempts
    - FORCE_FILE_SEARCH=true -> force agent to use file_search tool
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

        # Test configuration
        self.iteration_delay = float(os.getenv("TEST_ITERATION_DELAY_SECONDS", "2"))  # unified delay apples-to-apples
        self.iterations = int(os.getenv('TEST_ITERATIONS', '10'))
        self.test_prompt = os.getenv(
            'TEST_PROMPT',
            'What are the key licensing considerations for Power Platform?'
        )

        # Parity flags for comparison symmetry
        self.manual_polling = os.getenv("AGENTS_MANUAL_POLLING", "false").lower() == "true"
        self.vector_store_mode = os.getenv("AGENTS_VECTOR_STORE_BASELINE", "false").lower() == "true"
        self.poll_interval = float(os.getenv("AGENTS_POLL_INTERVAL_SECONDS", "1"))
        self.retry_limit = int(os.getenv("AGENTS_RATE_LIMIT_RETRIES", "2"))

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
                
                # Create FileSearchTool without parameters initially
                file_search_tool = FileSearchTool()
                print("🔧 DEBUG: FileSearchTool created")

                # Create agent with correct tool structure
                print("🔧 DEBUG: About to create agent...")
                agent = self.client.agents.create_agent(
                    model=deployment_name,
                    name="RAG Test Agent",
                    instructions="You are a helpful assistant with access to relevant documents. Use the file_search tool to find relevant information to answer questions.",
                    tools=file_search_tool.definitions,
                    tool_resources=file_search_tool.resources
                )
                print(f"🔧 DEBUG: Agent creation completed")
                
                # Store the agent
                self.agent = agent
                print(f"🔧 DEBUG: Agent stored: {self.agent.id}")

                span.set_attribute("test.agent_id", self.agent.id)
                print("🔧 DEBUG: span.set_attribute(agent_id) completed")
                span.set_attribute("test.manual_polling", self.manual_polling)
                print("🔧 DEBUG: span.set_attribute(manual_polling) completed")
                span.set_attribute("test.vector_store_mode", self.vector_store_mode)
                print("🔧 DEBUG: span.set_attribute(vector_store_mode) completed")

                logger.info(f"Foundry Agents API initialized (manual_polling={self.manual_polling}, vector_store_mode={self.vector_store_mode}). Agent ID: {self.agent.id}")
                
                return True

        except Exception as e:
            logger.error(f"Failed to initialize Foundry Agents API: {e}")
            return False

    def get_current_scenario_name(self) -> str:
        """Get the name of the current test scenario"""
        if self.vector_store_mode:
            return "FILE_SEARCH_BASELINE"
        else:
            return "AZURE_AI_SEARCH_RAG"
    
    def get_scenario_description(self) -> str:
        """Get detailed description of current scenario"""
        if self.vector_store_mode:
            return ("FILE_SEARCH_BASELINE: Built-in file_search tool with vector store attachment. "
                   "Documents pre-uploaded and attached to agent's vector store. "
                   "Agent uses native file_search capability for document retrieval.")
        else:
            return ("AZURE_AI_SEARCH_RAG: External Azure AI Search for document retrieval. "
                   "Custom retrieval using Azure AI Search hybrid search. "
                   "Context injected into prompt before sending to agent.")

    async def run_file_search_baseline_test(self, iteration: int) -> Dict[str, Any]:
        """
        FILE_SEARCH_BASELINE Test Scenario
        ==================================
        
        What it tests: Built-in file_search tool with vector store attachment
        How it works: Uses agent's native file_search capability with pre-uploaded documents
        What makes it unique: Direct file_search tool usage, no custom retrieval logic
        
        This scenario most closely mirrors the customer's original approach using 
        the file_search tool with documents attached to a vector store.
        """
        return await self._run_single_test_internal(iteration, "FILE_SEARCH_BASELINE")
    
    async def run_azure_ai_search_rag_test(self, iteration: int) -> Dict[str, Any]:
        """
        AZURE_AI_SEARCH_RAG Test Scenario  
        =================================
        
        What it tests: External Azure AI Search for document retrieval
        How it works: Custom retrieval using Azure AI Search hybrid search + context injection
        What makes it unique: External search service, custom prompt enhancement
        
        This scenario demonstrates how to use external Azure AI Search for RAG
        instead of relying on built-in vector store attachments.
        """
        return await self._run_single_test_internal(iteration, "AZURE_AI_SEARCH_RAG")

    async def run_single_test(self, iteration: int) -> Dict[str, Any]:
        """
        Run a single test iteration for the configured scenario
        
        Delegates to the appropriate scenario-specific test method based on
        the USE_VECTOR_STORE_BASELINE environment variable.
        """
        if self.vector_store_mode:
            return await self.run_file_search_baseline_test(iteration)
        else:
            return await self.run_azure_ai_search_rag_test(iteration)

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

                api_start = time.time()
                retries = 0
                run = None
                thread_id = None

                if self.manual_polling:
                    # Explicit thread + message + run + polling loop (true apples-to-apples comparison)
                    thread_options = AgentThreadCreationOptions(
                        messages=[
                            ThreadMessageOptions(role="user", content=enhanced_prompt)
                        ]
                    )
                    thread = self.client.agents.threads.create(
                        messages=thread_options.messages,
                        tool_resources=thread_options.tool_resources,
                        metadata=thread_options.metadata
                    )
                    thread_id = thread.id

                    tool_choice = None
                    force_file_search = os.getenv("FORCE_FILE_SEARCH", "false").lower() == "true"
                    if force_file_search:
                        tool_choice = AgentsNamedToolChoice(type="file_search")

                    while True:
                        try:
                            run = self.client.agents.runs.create(
                                thread_id=thread_id,
                                agent_id=self.agent.id,
                                tool_choice=tool_choice if tool_choice else None,
                            )
                            break
                        except Exception as rex:
                            if ("rate limit" in str(rex).lower() or "429" in str(rex)) and retries < self.retry_limit:
                                retries += 1
                                await asyncio.sleep(5 * retries)
                                continue
                            raise

                    # Poll loop
                    while run.status in ["queued", "in_progress", "cancelling"]:
                        await asyncio.sleep(self.poll_interval)
                        run = self.client.agents.runs.get(
                            thread_id=thread_id,
                            run_id=run.id
                        )
                else:
                    # Original shortcut path (implicit polling)
                    thread_options = AgentThreadCreationOptions(
                        messages=[ThreadMessageOptions(role="user", content=enhanced_prompt)]
                    )
                    run = self.client.agents.create_thread_and_process_run(
                        agent_id=self.agent.id,
                        thread=thread_options
                    )
                    thread_id = run.thread_id

                api_time = time.time() - api_start

                response_start = time.time()
                messages = self.client.agents.messages.list(thread_id=thread_id)
                response_time = time.time() - response_start

                total_time = time.time() - start_time
                round_trip_time = total_time  # explicit naming for parity with customer CHAT TIMER

                # Extract response content
                response_content = ""
                citation_count = 0

                # Iterate directly over ItemPaged object (no .data property)
                for msg in messages:
                    if msg.role == "assistant":
                        for content in msg.content:
                            if hasattr(content, 'text'):
                                response_content = content.text.value
                                # Simple citation counting
                                citation_count = response_content.count('[') + response_content.count('Source:')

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
                    "retries": retries,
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
        scenario_name = self.get_current_scenario_name()
        scenario_desc = self.get_scenario_description()
        
        logger.info(f"Starting Foundry Agents API tests - {self.iterations} iterations")
        logger.info(f"Test Scenario: {scenario_name}")
        logger.info(f"Description: {scenario_desc}")

        results = []
        for i in range(self.iterations):
            logger.info(f"Running iteration {i+1}/{self.iterations} ({scenario_name})")
            result = await self.run_single_test(i+1)
            results.append(result)

            # Brief delay between iterations
            if i < self.iterations - 1:
                await asyncio.sleep(self.iteration_delay)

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
            raw_data=results,
            scenario=scenario_name
        )

    async def cleanup(self):
        """Clean up resources"""
        try:
            if self.agent and self.client:
                self.client.agents.delete_agent(self.agent.id)
                logger.info(f"Agent {self.agent.id} deleted")
        except Exception as e:
            logger.error(f"Error during cleanup: {e}")

        try:
            if self.telemetry:
                self.telemetry.close()
        except Exception as e:
            logger.error(f"Error closing telemetry: {e}")

    def save_results(self, results: TestResults, filename: str = None) -> str:
        """Save results to JSON file"""
        if filename is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"foundry_agents_results_{timestamp}.json"

        # Prepare results for JSON serialization
        results_dict = {
            "test_metadata": {
                "timestamp": datetime.now().isoformat(),
                "iterations": self.iterations,
                "manual_polling": self.manual_polling,
                "vector_store_mode": self.vector_store_mode,
                "poll_interval": self.poll_interval,
                "test_prompt": self.test_prompt,
                "scenario": results.scenario,
                "scenario_description": self.get_scenario_description()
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
            "raw_data": results.raw_data
        }

        with open(filename, 'w', encoding='utf-8') as f:
            json.dump(results_dict, f, indent=2, ensure_ascii=False)

        return filename


# =============================================================================
# MAIN EXECUTION
# =============================================================================

async def main():
    """Main execution function"""
    print("🤖 AZURE AI FOUNDRY AGENTS API RAG TEST")
    print("=" * 50)
    
    tester = AzureFoundryAgentsTest()
    
    if not await tester.initialize():
        print("❌ Failed to initialize Foundry Agents API")
        return False
    
    try:
        results = await tester.run_tests()
        
        # Save results
        filename = tester.save_results(results)
        
        # Print summary
        print("\n📊 TEST RESULTS:")
        print(f"   Success Rate: {results.success_rate:.1%}")
        print(f"   Avg API Time: {results.average_api_time:.2f}s")
        print(f"   Avg Citations: {results.average_citations:.1f}")
        print(f"📁 Results saved to: {filename}")
        
        return True
        
    finally:
        await tester.cleanup()


if __name__ == "__main__":
    try:
        success = asyncio.run(main())
        if not success:
            sys.exit(1)
    except KeyboardInterrupt:
        print("\n⚠️ Test interrupted by user")
        sys.exit(1)
    except Exception as e:
        print(f"❌ Unexpected error: {e}")
        logger.error(f"Unexpected error: {e}", exc_info=True)
        sys.exit(1)