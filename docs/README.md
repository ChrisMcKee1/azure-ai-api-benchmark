# Azure AI API Performance Comparison Framework

Production-grade performance comparison framework for **Azure AI Foundry Agents API** vs **Azure OpenAI Assistants API** with comprehensive telemetry, metrics collection, and analysis capabilities.

**Recent Major Updates (September 2025):**

- Simplified test harnesses: removed over-engineered delays, polling configurations, and redundant flags
- Enhanced analysis agent with explicit comparative visualization requirements
- Fixed citation extraction using SDK-native annotation patterns
- Unified configuration using only essential environment variables
- Direct property access patterns for modern Python code

## Overview

This framework provides production-grade performance comparisons between Azure AI Foundry Agents API and Azure OpenAI Assistants API for RAG scenarios, with comprehensive telemetry and AI-powered analysis.

## Test Scenarios

The framework supports two main testing scenarios for both APIs:

### 1. FILE_SEARCH_BASELINE Scenario

**What it tests**: Built-in file_search tool with vector store attachment  
**How it works**: Uses each API's native file_search capability with pre-uploaded documents  
**Purpose**: Direct comparison of built-in document search capabilities  
**Environment flag**: AGENTS_VECTOR_STORE_BASELINE=true (Foundry) / ASSISTANTS_VECTOR_STORE_BASELINE=true (OpenAI)

### 2. AZURE_AI_SEARCH_RAG Scenario

**What it tests**: External Azure AI Search for document retrieval  
**How it works**: Custom retrieval using Azure AI Search hybrid search + context injection  
**Purpose**: Compare external RAG pattern integration  
**Environment flag**: AGENTS_VECTOR_STORE_BASELINE=false (Foundry) / ASSISTANTS_VECTOR_STORE_BASELINE=false (OpenAI)

## Project Structure

- **src/**: Contains the core Python scripts for the comparison
  - `run_comparison.py`: The main script to execute the comparison tests
  - `azure_foundry_agents_test.py`: Test harness for the Azure AI Foundry Agents API
  - `azure_openai_assistants_test.py`: Test harness for the Azure OpenAI Assistants API
  - `analysis_agent.py`: Result analysis and report generation with visualization
- **telemetry/**: OpenTelemetry setup, metric instruments, Azure Monitor integration
- **docs/**: Contains this README file and project documentation
- **results/**: Auto-generated test outputs with timestamped directories
- **requirements.txt**: The Python dependencies for this project

## Quick Start

### Prerequisites

- Python 3.12+ with virtual environment support
- Azure subscription with AI Foundry and OpenAI services
- (Optional) Azure AI Search service for external RAG testing

### Setup & Run

```bash
# Clone and setup
git clone <repository-url>
cd python-ai-testing

# Create virtual environment
python -m venv .venv
.\.venv\Scripts\activate  # Windows
# source .venv/bin/activate  # Linux/Mac

# Install dependencies
pip install -r requirements.txt

# Configure environment (see .env.example)
cp .env.example .env
# Edit .env with your Azure credentials

# Run comparison
python src/run_comparison.py
```

## Environment Variables

### Core Required Variables

```env
# Azure AI Foundry
AI_FOUNDRY_PROJECT_ENDPOINT="your_ai_foundry_project_endpoint"
AI_FOUNDRY_PROJECT_NAME="your_project_name"
AZURE_SUBSCRIPTION_ID="your_subscription_id"
AZURE_RESOURCE_GROUP="your_resource_group"

# Azure OpenAI
AZURE_OPENAI_ENDPOINT="your_azure_openai_endpoint"
AZURE_OPENAI_API_KEY="your_api_key"
AZURE_OPENAI_API_VERSION="2024-12-01-preview"

# Model Deployments (Essential - use equivalent models for fair comparison)
AGENTS_MODEL_DEPLOYMENT="gpt-4o-mini"
ASSISTANTS_MODEL_DEPLOYMENT="gpt-4o-mini"
ANALYSIS_AGENT_MODEL_DEPLOYMENT="gpt-4"
```

### Essential Configuration Variables

```env
# Test Configuration
TEST_ITERATIONS="3"
TEST_PROMPT="What are the key licensing considerations for Power Platform?"

# Scenario Control (true = use built-in vector stores, false = use Azure AI Search)
AGENTS_VECTOR_STORE_BASELINE="true"
ASSISTANTS_VECTOR_STORE_BASELINE="true"

# Analysis Agent Configuration
ANALYSIS_AGENT_ENABLE="true"
ANALYSIS_AGENT_MAX_CHARTS="6"
```

### Optional Variables

```env
# Azure AI Search (for external RAG scenario)
AZURE_SEARCH_ENDPOINT="your_azure_search_endpoint"
AZURE_SEARCH_KEY="your_search_key"
AZURE_SEARCH_INDEX_NAME="power-platform-docs"
AZURE_EMBEDDING_DEPLOYMENT="text-embedding-3-small"

# Telemetry
APPLICATIONINSIGHTS_CONNECTION_STRING="your_app_insights_connection_string"
OTEL_SERVICE_NAME="ai-api-performance-comparison"
OPENAI_EXPERIMENTAL_ENABLE_OPEN_TELEMETRY="true"
```

## Results & Analysis

The framework generates comprehensive results in timestamped directories under `results/`:

- **JSON reports**: Raw performance metrics and comparison data
- **Visualizations**: Charts and graphs showing performance comparison
- **Analysis transcripts**: AI-generated insights and recommendations

## Test Scenarios in Detail

### FILE_SEARCH_BASELINE

- **Azure Foundry**: Uses FileSearchTool() with AgentsNamedToolChoice(type="file_search")
- **Azure OpenAI**: Uses tools=[{"type": "file_search"}] in assistant configuration
- **Purpose**: Compare built-in file search capabilities with identical document sets

### AZURE_AI_SEARCH_RAG

- **Both APIs**: External Azure AI Search retrieval → context injection → API call
- **Purpose**: Compare how each API handles externally retrieved context

## Performance Metrics

The framework measures:

- **API Time**: Core API interaction timing
- **Total Time**: End-to-end experience including overhead
- **Citation Count**: Number of document references in responses
- **Success Rate**: Percentage of successful completions
- **Winner Determination**: Based on success rate and latency comparison

## Code Simplification Patterns

Recent updates follow modern Python patterns:

- **Direct Property Access**: Use `msg.file_citation_annotations` instead of intermediate variables
- **SDK Helper Properties**: Leverage built-in SDK helpers like `msg.text_messages`
- **Simple Configuration**: Boolean environment variable parsing without defensive coding
- **Unified Patterns**: Both test harnesses follow identical implementation patterns

## Security

- All credentials stored in `.env` (excluded from git)
- Content capture disabled by default (PII protection)
- Azure AD authentication supported as fallback

