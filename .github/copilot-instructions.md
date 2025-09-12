# Copilot / AI agent instructions — python-ai-testing

## Purpose
Production-grade performance comparison framework for Azure AI Foundry Agents API vs Azure OpenAI Assistants API with comprehensive RAG (Retrieval-Augmented Generation) support, unified OpenTelemetry instrumentation, and Azure Monitor integration. Supports both basic API scenarios and advanced document-based workflows matching customer implementation patterns.

## Architecture & Data Flow

### Main Orchestrators
- `run_comparison.py` - Basic API comparison with original test scenarios
- `run_enhanced_comparison.py` - Advanced RAG comparison matching customer patterns

### Test Harnesses (Four Implementations)
- `tests/agents_api_test.py` - Basic AI Foundry Agents API testing
- `tests/assistants_api_test.py` - Basic Azure OpenAI Assistants API testing  
- `tests/enhanced_agents_api_test.py` - Advanced Agents API with RAG/vector store support
- `tests/enhanced_assistants_api_test.py` - Advanced Assistants API with RAG/vector store support

### Execution Flow (Per API)
1. **Initialize**: Create clients, assistants/agents, vector stores (if RAG enabled)
2. **Per Iteration**: Create thread → attach vector store → post message → create run → poll status ['queued','in_progress','cancelling'] → retrieve messages → extract citations → record telemetry
3. **Aggregation**: Compute success rates, performance statistics (mean/min/max/90th percentile), generate visualizations
4. **Output**: JSON/CSV results, PNG charts, detailed logs, Azure Monitor traces

Key files
- Orchestration: `run_comparison.py`
- Harnesses: `tests/agents_api_test.py`, `tests/assistants_api_test.py` (mirror structure for parity)
- Scenarios & configs: `config/test_config.py` (`TEST_SCENARIOS`, `AGENTS_CONFIG`, `ASSISTANTS_CONFIG`)
- Telemetry core: `telemetry/otel_config.py` (metric instruments + OTLP + Azure Monitor), `config/azure_foundry_config.py` (Foundry project + content tracing)

Essential commands (PowerShell)
```pwsh
python -m venv .venv; .\.venv\Scripts\activate
pip install -r requirements.txt
python test_integration.py          # Validates Foundry + tracing
python run_comparison.py            # Full dual-run
python tests/agents_api_test.py     # Single API harness
python tests/assistants_api_test.py
```

Environment variables (must exist or harness will short‑circuit)
- Core Foundry: AI_FOUNDRY_PROJECT_ENDPOINT, AI_FOUNDRY_PROJECT_NAME, AZURE_SUBSCRIPTION_ID, AZURE_RESOURCE_GROUP
- Azure OpenAI: AZURE_OPENAI_ENDPOINT, AZURE_OPENAI_API_KEY
- OpenAI Assistants: OPENAI_API_KEY, OPENAI_API_BASE, OPENAI_API_VERSION
- Scenario fallback: PROJECT_ENDPOINT, MODEL_DEPLOYMENT_NAME (used in `AGENTS_CONFIG`)
- Telemetry optional: APPLICATIONINSIGHTS_CONNECTION_STRING, OTLP_ENDPOINT, OPENAI_EXPERIMENTAL_ENABLE_OPEN_TELEMETRY, AZURE_TRACING_GEN_AI_CONTENT_RECORDING_ENABLED (leave false unless debugging & PII cleared)

Instrumentation conventions (do not rename)
- Spans: `agents_initialize`, `agents_single_test`, `agents_iteration_{n}`, `assistants_initialize`, `assistants_single_test`
- Metrics (from `create_performance_metrics`): `api_latency`, `time_to_first_token`, `token_generation_rate`, `requests_total`, `tokens_processed`, `errors_total`, `active_requests`
- Polling status set EXACT list: ['queued','in_progress','cancelling'] (changing breaks apples‑to‑apples timing).

Extending scenarios
- Add/edit in `config/test_config.py` (`TestScenario` fields: name, description, prompt, max_tokens, temperature, iterations, concurrent_requests); orchestrator & harnesses iterate automatically.
- Keep new span names parallel across both harnesses for comparative dashboards.

Cleanup & resource hygiene
- Each harness `cleanup()` deletes created assistant/agent; ensure any new resources (threads, assistants) are deleted to avoid quota leaks.

Privacy & PII
- `enable_ai_foundry_content_tracing()` forces content recording; disable in production by unsetting `AZURE_TRACING_GEN_AI_CONTENT_RECORDING_ENABLED`.

When modifying telemetry
- Reuse `from telemetry import telemetry, create_performance_metrics`; add new instruments in `telemetry/otel_config.py` only if strictly needed; retain existing names to keep historic dashboards valid.

Troubleshooting tips
- Missing env vars → early console warning (see `main()` in `run_comparison.py`).
- Unexpected empty metrics → verify polling loop reached terminal status other than queued/in_progress.
- Large variance → check network; optionally increase iterations via `TEST_ITERATIONS` env.

PR checklist (AI agents)
- Async style preserved; polling logic unchanged.
- No silent changes to metric/span names.
- Results artifacts still generated (JSON, CSV, PNGs, log).
- Added scenarios documented in commit message.

Need clarifications (e.g., Azure role requirements or CI setup)? List the section heading to expand.
