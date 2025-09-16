# Azure RAG API Performance Comparison Framework

Production-grade performance comparison framework for **Azure AI Foundry Agents API** vs **Azure OpenAI Assistants API** with comprehensive telemetry, metrics collection, and analysis capabilities.

## Overview

This framework provides side-by-side performance testing of two Azure AI APIs for RAG (Retrieval-Augmented Generation) scenarios:

- **Azure AI Foundry Agents API**: Microsoft's new unified AI development platform
- **Azure OpenAI Assistants API**: Established OpenAI Assistants service on Azure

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

- src/: Contains the core Python scripts for the comparison.
  - un_comparison.py: The main script to execute the comparison tests.
  - zure_foundry_agents_test.py: Test harness for the Azure AI Foundry Agents API.
  - zure_openai_assistants_test.py: Test harness for the Azure OpenAI Assistants API.
  - nalysis_agent.py: Result analysis and report generation with visualization.
- 	elemetry/: OpenTelemetry setup, metric instruments, Azure Monitor integration.
- docs/: Contains this README file and project documentation.
- esults/: Auto-generated test outputs with timestamped directories.
- equirements.txt: The Python dependencies for this project.

## Quick Start

### Prerequisites
- Python 3.9+ with virtual environment support
- Azure subscription with AI Foundry and OpenAI services
- (Optional) Azure AI Search service for external RAG testing

### Setup & Run

`ash
# Clone and setup
git clone <repository-url>
cd python-ai-testing

# Create virtual environment
python -m venv .venv
.venv\Scripts\activate  # Windows
# source .venv/bin/activate  # Linux/Mac

# Install dependencies
pip install -r requirements.txt

# Configure environment (see .env.example)
cp .env.example .env
# Edit .env with your Azure credentials

# Run comparison
python src/run_comparison.py
`

## Environment Variables

### Core Required Variables
`nv
# Azure AI Foundry
AI_FOUNDRY_PROJECT_ENDPOINT="your_ai_foundry_project_endpoint"
AI_FOUNDRY_PROJECT_NAME="your_project_name"
AZURE_SUBSCRIPTION_ID="your_subscription_id"
AZURE_RESOURCE_GROUP="your_resource_group"

# Azure OpenAI
AZURE_OPENAI_ENDPOINT="your_azure_openai_endpoint"
AZURE_OPENAI_API_KEY="your_api_key"

# Model Deployments
AGENTS_MODEL_DEPLOYMENT="gpt-4o-mini"
ASSISTANTS_MODEL_DEPLOYMENT="gpt-4o-mini"
`

### Optional Variables
`nv
# Scenario Configuration
AGENTS_VECTOR_STORE_BASELINE="false"     # true=FILE_SEARCH_BASELINE, false=AZURE_AI_SEARCH_RAG
ASSISTANTS_VECTOR_STORE_BASELINE="false" # true=vector_store_baseline, false=azure_ai_search_rag

# Azure AI Search (for external RAG scenario)
AZURE_SEARCH_ENDPOINT="your_azure_search_endpoint"
AZURE_SEARCH_KEY="your_search_key"
AZURE_SEARCH_INDEX_NAME="power-platform-docs"

# Test Configuration
TEST_ITERATIONS="10"
TEST_ITERATION_DELAY_SECONDS="2"
TEST_PROMPT="What are the key licensing considerations for Power Platform?"

# Telemetry
APPLICATIONINSIGHTS_CONNECTION_STRING="your_app_insights_connection_string"
`

## Results & Analysis

The framework generates comprehensive results in timestamped directories under esults/:

- **JSON reports**: Raw performance metrics and comparison data
- **Visualizations**: Charts and graphs showing performance comparison
- **Analysis transcripts**: AI-generated insights and recommendations

## Test Scenarios in Detail

### FILE_SEARCH_BASELINE
- **Azure Foundry**: Uses FileSearchTool() with AgentsNamedToolChoice(type="file_search")
- **Azure OpenAI**: Uses 	ools=[{"type": "file_search"}] in assistant configuration
- **Purpose**: Compare built-in file search capabilities with identical document sets

### AZURE_AI_SEARCH_RAG
- **Both APIs**: External Azure AI Search retrieval → context injection → API call
- **Purpose**: Compare how each API handles externally retrieved context
