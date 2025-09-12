# Copilot / AI agent instructions — python-ai-testing

## Purpose
Production-grade performance comparison framework for Azure AI Foundry Agents API vs Azure OpenAI Assistants API with comprehensive telemetry, metrics collection, and analysis capabilities. Supports dual API testing with unified OpenTelemetry instrumentation and Azure Monitor integration.

## Project Structure

### Current Architecture
```
python-ai-testing/
├── src/                          # Main orchestrators and test implementations
│   ├── run_comparison.py         # Primary orchestrator for API comparison
│   ├── azure_foundry_agents_test.py   # AI Foundry Agents API test harness
│   ├── azure_openai_assistants_test.py # Azure OpenAI Assistants API test harness
│   └── analysis_agent.py         # Result analysis and report generation
├── telemetry/                    # Observability and metrics
│   └── otel_config.py           # OpenTelemetry setup, metric instruments, Azure Monitor
├── docs/                         # Documentation
│   └── README.md                # Project documentation
├── results/                      # Test outputs (auto-generated)
│   └── run_YYYYMMDD_HHMMSS/     # Timestamped result directories
├── .env.example                  # Environment variable template
└── requirements.txt              # Python dependencies
```

### Data Flow (Per API)
1. **Initialize**: Create clients, assistants/agents
2. **Per Iteration**: Create thread → post message → create run → poll status ['queued','in_progress','cancelling'] → retrieve messages → record telemetry
3. **Aggregation**: Compute success rates, performance statistics (mean/min/max/90th percentile)
4. **Output**: JSON results, detailed logs, Azure Monitor traces

## Key Files & Responsibilities

### Orchestration
- **`src/run_comparison.py`**: Main entry point for dual API comparison
- **`src/analysis_agent.py`**: Result processing and analysis generation

### Test Harnesses
- **`src/azure_foundry_agents_test.py`**: AI Foundry Agents API testing implementation
- **`src/azure_openai_assistants_test.py`**: Azure OpenAI Assistants API testing implementation
- Mirror structure for comparison parity - both implement same test interface

### Telemetry & Observability
- **`telemetry/otel_config.py`**: Metric instruments, OTLP configuration, Azure Monitor integration

## Quick Start Commands (PowerShell)

```pwsh
# Setup
python -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt

# Run comparison (from project root)
python src/run_comparison.py
```

## Environment Variables

### Required Variables (tests will fail without these)
- **Core Foundry**: `AI_FOUNDRY_PROJECT_ENDPOINT`, `AI_FOUNDRY_PROJECT_NAME`, `AZURE_SUBSCRIPTION_ID`, `AZURE_RESOURCE_GROUP`
- **Azure OpenAI**: `AZURE_OPENAI_ENDPOINT`, `AZURE_OPENAI_API_KEY`
- **OpenAI Assistants**: `OPENAI_API_KEY`, `OPENAI_API_BASE`, `OPENAI_API_VERSION`

### Optional Variables
- **Telemetry**: `APPLICATIONINSIGHTS_CONNECTION_STRING`, `OTLP_ENDPOINT`
- **Debug/Tracing**: `OPENAI_EXPERIMENTAL_ENABLE_OPEN_TELEMETRY`, `AZURE_TRACING_GEN_AI_CONTENT_RECORDING_ENABLED` (keep false in production)

## Instrumentation Conventions (DO NOT RENAME)

### Spans
- `agents_initialize`, `agents_single_test`, `agents_iteration_{n}`
- `assistants_initialize`, `assistants_single_test`, `assistants_iteration_{n}`

### Metrics (from `create_performance_metrics`)
- `api_latency`, `time_to_first_token`, `token_generation_rate`
- `requests_total`, `tokens_processed`, `errors_total`, `active_requests`

### Polling Status Values
- Exact list: `['queued','in_progress','cancelling']` - changing breaks timing comparisons

## Development Guidelines

### Adding New Test Scenarios
- Modify test harnesses directly in `src/azure_foundry_agents_test.py` and `src/azure_openai_assistants_test.py`
- Keep span names parallel across both implementations for dashboard compatibility
- Test scenarios currently hardcoded in test harnesses (no external config file)

### Telemetry Best Practices
- Import: `from telemetry import telemetry, create_performance_metrics`
- Add new instruments in `telemetry/otel_config.py` only if strictly needed
- Retain existing metric names to preserve historical dashboards

### Resource Cleanup
- Each harness `cleanup()` method deletes created assistants/agents
- Ensure all new resources (threads, assistants) are properly disposed to avoid quota leaks

### Privacy & Security
- Content tracing disabled by default - only enable `AZURE_TRACING_GEN_AI_CONTENT_RECORDING_ENABLED` for debugging in non-production
- `.env` excluded from git via `.gitignore`
- Use `.env.example` as template for required environment variables

## Troubleshooting

### Common Issues
- **Missing env vars**: Check console warnings in `main()` function of `run_comparison.py`
- **Empty metrics**: Verify polling loop reached terminal status (not stuck in queued/in_progress)
- **High variance**: Check network conditions; increase iterations if needed

### Test Execution
- Tests run from project root directory
- Results auto-generated in `results/run_YYYYMMDD_HHMMSS/` directories
- JSON outputs include detailed performance metrics and timing data

## PR Guidelines for AI Agents

- ✅ Preserve async/await patterns in test harnesses
- ✅ Maintain polling logic for status transitions
- ✅ Keep metric/span naming conventions unchanged
- ✅ Ensure results artifacts still generate (JSON, logs)
- ✅ Document any new scenarios in commit messages
- ✅ Test both API harnesses for parity

## Architecture Notes

This is a **dual API comparison framework** - not a RAG/vector store testing system. The current implementation focuses on basic API performance comparison between Azure AI Foundry Agents and Azure OpenAI Assistants APIs with comprehensive telemetry collection.

For questions about Azure permissions, CI/CD setup, or extending functionality, reference the specific section above or check the README.md in the docs/ directory.
