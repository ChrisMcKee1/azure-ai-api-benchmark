# Azure AI API Benchmark

[![Python 3.12+](https://img.shields.io/badge/python-3.12+-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Azure](https://img.shields.io/badge/Azure-AI%20Foundry-blue)](https://azure.microsoft.com/en-us/products/ai-foundry/)
[![OpenAI](https://img.shields.io/badge/Azure-OpenAI-green)](https://azure.microsoft.com/en-us/products/ai-services/openai-service/)

> **🚀 Production-Ready Azure AI API Benchmark Framework**  
> Compare **Azure AI Foundry Agents API** vs **Azure OpenAI Assistants API** performance for RAG scenarios with comprehensive timing analysis and AI-powered visualization.

A production-grade framework for comparing the performance of **Azure AI Foundry Agents API** vs **Azure OpenAI Assistants API** for Retrieval-Augmented Generation (RAG) scenarios with comprehensive timing analysis and AI-powered visualization.## Overview

This framework provides apples-to-apples performance comparisons between:

- **Azure AI Foundry Agents API** - Microsoft's latest conversational AI platform with built-in file_search capabilities
- **Azure OpenAI Assistants API** - OpenAI's assistant framework on Azure with native file_search tools

Both APIs support advanced RAG scenarios using either built-in vector stores or external Azure AI Search, with comprehensive timing metrics to understand performance differences.

## Quick Start

1. **Set up environment:**

   ```bash
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1  # Windows PowerShell
   pip install -r requirements.txt
   ```

2. **Configure credentials:**

   ```bash
   cp .env.example .env
   # Edit .env with your Azure credentials
   ```

3. **Run comparison:**

   ```bash
   python src/run_comparison.py
   ```

## Key Features

- **Multiple RAG Scenarios**: Built-in vector stores vs external Azure AI Search
- **Comprehensive Timing Metrics**: API Time vs Total Time measurements for precise performance analysis
- **AI-Powered Visualization**: Azure AI Foundry Code Interpreter generates dynamic performance charts
- **Unified Telemetry**: OpenTelemetry + Azure Monitor integration with standardized spans and metrics
- **Production Patterns**: Manual polling, rate limiting, error handling, and resource cleanup
- **Scenario Parity**: Equivalent test scenarios across both APIs with identical tool configurations
- **Simplified Configuration**: Only essential environment variables for production-ready deployments
- **Direct Property Access**: Modern Python patterns with SDK helper properties
- **Enhanced Analysis Agent**: AI-powered comparative visualizations with explicit API labeling
- **Data Structure Consistency**: Standardized "results" key format for reliable analysis

## Configuration

See `.env.example` for all available environment variables. Key settings:

| Variable | Description | Default |
|----------|-------------|---------|
| `AGENTS_VECTOR_STORE_BASELINE` | Use built-in file_search tool | `true` |
| `ASSISTANTS_VECTOR_STORE_BASELINE` | Use built-in file_search tool | `true` |
| `TEST_ITERATIONS` | Number of test iterations | `3` |
| `ANALYSIS_AGENT_ENABLE` | Enable AI-powered chart generation | `true` |
| `ANALYSIS_AGENT_MAX_CHARTS` | Limit chart generation count | `6` |

## Performance Metrics Explained

The framework measures two key timing metrics:

- **API Time**: Pure API interaction (create thread → send message → poll until complete)
- **Total Time**: End-to-end experience including context retrieval, message processing, and telemetry

This distinction helps identify where performance differences occur - in the core API or in the surrounding infrastructure.

## Architecture

- **`src/`**: Core test harnesses and comparison framework
  - `run_comparison.py`: Main orchestrator with winner determination logic
  - `azure_foundry_agents_test.py`: AI Foundry Agents API test harness
  - `azure_openai_assistants_test.py`: Azure OpenAI Assistants API test harness  
  - `analysis_agent.py`: AI-powered result analysis and chart generation
- **`telemetry/`**: OpenTelemetry setup with performance metrics utilities
- **`docs/`**: Detailed documentation and examples  
- **`results/`**: Test outputs, metrics, and AI-generated visualizations
- **`.env`**: Your credentials (never committed)
- **`.env.example`**: Template for configuration

## Test Scenarios

Both APIs support identical scenarios for fair comparison:

1. **FILE_SEARCH_BASELINE**: Built-in file_search tools with vector store attachments
2. **AZURE_AI_SEARCH_RAG**: External Azure AI Search retrieval with context injection

Charts clearly distinguish between "Azure AI Foundry Agents API" and "Azure OpenAI Assistants API" for accurate analysis.

## Documentation

- [Detailed Setup Guide](docs/README.md)
- [Environment Configuration](.env.example)
- [Vulture Whitelist](.vulture_whitelist.py)

## Security

- All credentials are stored in `.env` (excluded from git)
- Azure AD authentication supported as fallback
- Content capture disabled by default (PII protection)

## Requirements

- Python 3.12+
- Azure AI Foundry project
- Azure OpenAI resource
- Azure AI Search service (for RAG scenarios)
- Application Insights (optional, for telemetry)

## Contributing

This is a production comparison framework following modern code patterns. Ensure:

- No credentials in code
- Direct property access instead of unnecessary intermediate variables
- Use SDK helper properties like `msg.file_citation_annotations`
- Simple boolean environment variable parsing
- Environment variable validation
- Comprehensive error handling
- Both APIs use "results" key in data structures for consistency
- Timing measurements preserve API Time vs Total Time distinction

---

**Note**: This framework is designed for customer demos and production evaluations. All sensitive data should be properly secured.
