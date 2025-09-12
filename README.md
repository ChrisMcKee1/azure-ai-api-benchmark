# Azure AI Foundry vs OpenAI Assistants API Performance Comparison

Production-grade performance comparison framework for Azure AI Foundry Agents API vs Azure OpenAI Assistants API with comprehensive RAG (Retrieval-Augmented Generation) support, unified OpenTelemetry instrumentation, and Azure Monitor integration.

## Overview

This framework provides apples-to-apples performance comparisons between:

- **Azure AI Foundry Agents API** - Microsoft's latest conversational AI platform
- **Azure OpenAI Assistants API** - OpenAI's assistant framework on Azure

Both APIs support advanced RAG scenarios using either built-in vector stores or external Azure AI Search.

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
- **Unified Telemetry**: OpenTelemetry + Azure Monitor integration
- **Production Patterns**: Manual polling, rate limiting, error handling
- **Comprehensive Metrics**: Latency, throughput, citation quality
- **Scenario Parity**: Equivalent test scenarios across both APIs

## Configuration

See `.env.example` for all available environment variables. Key settings:

| Variable | Description | Default |
|----------|-------------|---------|
| `AGENTS_VECTOR_STORE_BASELINE` | Use built-in file_search tool | `true` |
| `ASSISTANTS_VECTOR_STORE_BASELINE` | Use built-in file_search tool | `true` |
| `TEST_ITERATIONS` | Number of test iterations | `5` |
| `AGENTS_MANUAL_POLLING` | Explicit polling vs shortcuts | `true` |

## Architecture

- **`src/`**: Core test harnesses and comparison framework
- **`docs/`**: Detailed documentation and examples  
- **`results/`**: Test outputs, metrics, and visualizations
- **`.env`**: Your credentials (never committed)
- **`.env.example`**: Template for configuration

## Documentation

- [Detailed Setup Guide](docs/README.md)
- [Environment Configuration](.env.example)
- [Vulture Whitelist](.vulture_whitelist.py)

## Security

- All credentials are stored in `.env` (excluded from git)
- Azure AD authentication supported as fallback
- Content capture disabled by default (PII protection)

## Requirements

- Python 3.8+
- Azure AI Foundry project
- Azure OpenAI resource
- Azure AI Search service (for RAG scenarios)
- Application Insights (optional, for telemetry)

## Contributing

This is a production comparison framework. Ensure:

- No credentials in code
- Dead code analysis with Vulture
- Environment variable validation
- Comprehensive error handling

---

**Note**: This framework is designed for customer demos and production evaluations. All sensitive data should be properly secured.
