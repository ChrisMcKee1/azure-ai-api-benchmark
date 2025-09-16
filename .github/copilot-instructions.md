# Copilot / AI agent instructions — python-ai-testing

## Purpose

Production-grade performance comparison framework for Azure AI Foundry Agents API vs Azure OpenAI Assistants API with comprehensive telemetry, metrics collection, timing analysis, and AI-powered visualization capabilities. Supports dual API testing with unified OpenTelemetry instrumentation and Azure Monitor integration.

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
3. **Timing Measurement**: Capture API Time (core API interaction) vs Total Time (end-to-end including overhead)
4. **Aggregation**: Compute success rates, performance statistics (mean/min/max/90th percentile)
5. **Analysis**: AI-powered chart generation with clear API labeling
6. **Output**: JSON results, detailed logs, visualizations, Azure Monitor traces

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
- **Performance Metrics Utility**: Replaces deprecated TelemetryConfig class (removed in cleanup)
- **Timing Precision**: API Time vs Total Time measurements for granular performance analysis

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
- **Scenario Control**: `AGENTS_VECTOR_STORE_BASELINE`, `ASSISTANTS_VECTOR_STORE_BASELINE` (default: false)
- **Test Configuration**: `TEST_ITERATIONS`, `TEST_ITERATION_DELAY_SECONDS`, `TEST_PROMPT`
- **Azure AI Search**: `AZURE_SEARCH_ENDPOINT`, `AZURE_SEARCH_KEY`, `AZURE_SEARCH_INDEX_NAME`
- **Analysis Agent**: `ANALYSIS_AGENT_ENABLE`, `ANALYSIS_AGENT_MAX_CHARTS`, `ANALYSIS_AGENT_REQUIRE_PLAN`, `ANALYSIS_AGENT_MODEL_DEPLOYMENT`

## Timing Measurements & Performance Analysis

### Core Timing Metrics
The framework captures distinct timing measurements for granular performance analysis:

#### **API Time** (`api_time`)
- **Measures**: Core API interaction only
- **Starts**: Just before making the API call (`api_start = time.time()`)
- **Ends**: When the API polling loop completes (`api_time = time.time() - api_start`)
- **Includes**: Creating thread → sending message → polling run status until completion
- **Purpose**: Pure API performance measurement

#### **Total Time** (`total_time`)
- **Measures**: End-to-end test execution time
- **Starts**: At the very beginning of each test iteration (`start_time = time.time()`)
- **Ends**: At the very end of processing (`total_time = time.time() - start_time`)
- **Includes**: Context retrieval + API Time + message retrieval + response processing + telemetry recording
- **Purpose**: Complete user experience measurement

#### **Additional Metrics**
- **Response Time**: Message retrieval after API completion
- **Context Time**: External search and retrieval operations (Azure AI Search)
- **Round Trip Time**: Alias for total_time (customer compatibility)

### Code Implementation Pattern
```python
start_time = time.time()                    # Total time starts
# ... context retrieval if needed ...
api_start = time.time()                     # API time starts
# ... create thread, send message, poll status ...
api_time = time.time() - api_start          # API time ends
response_start = time.time()
# ... retrieve messages ...
total_time = time.time() - start_time       # Total time ends
```

### Performance Insights
- **Minimal Overhead**: When API Time ≈ Total Time, indicates efficient infrastructure
- **High Overhead**: When Total Time >> API Time, indicates processing bottlenecks
- **Comparison Value**: Helps identify whether performance differences are in the core API or surrounding infrastructure

## Instrumentation Conventions (DO NOT RENAME)

### Spans
- `agents_initialize`, `agents_single_test`, `agents_iteration_{n}`
- `assistants_initialize`, `assistants_single_test`, `assistants_iteration_{n}`

### Metrics (from `create_performance_metrics`)
- `api_latency`, `time_to_first_token`, `token_generation_rate`
- `requests_total`, `tokens_processed`, `errors_total`, `active_requests`

### Polling Status Values
- Exact list: `['queued','in_progress','cancelling']` - changing breaks timing comparisons

## Test Scenarios & Execution

### Scenario Implementation
Both test harnesses implement identical scenarios for fair comparison:

#### 1. FILE_SEARCH_BASELINE Scenario
- **Azure Foundry Agents**: Uses `FileSearchTool()` with `AgentsNamedToolChoice(type="file_search")`
- **Azure OpenAI Assistants**: Uses `tools=[{"type": "file_search"}]` in assistant configuration
- **Purpose**: Compare built-in file_search capabilities with pre-uploaded documents
- **Environment Flags**: `AGENTS_VECTOR_STORE_BASELINE=true` / `ASSISTANTS_VECTOR_STORE_BASELINE=true`
- **Expected Behavior**: Both APIs use their native file_search tools for document retrieval

#### 2. AZURE_AI_SEARCH_RAG Scenario
- **Both APIs**: External Azure AI Search retrieval → context injection → API call
- **Purpose**: Compare external RAG pattern integration
- **Environment Flags**: `AGENTS_VECTOR_STORE_BASELINE=false` / `ASSISTANTS_VECTOR_STORE_BASELINE=false`
- **Expected Behavior**: Retrieve context from Azure AI Search, inject into prompt, send to API

### Test Execution Flow
```
Main Entry Point: src/run_comparison.py
├── Initialize both test harnesses
├── Run Azure Foundry Agents tests (sequential iterations)
│   ├── Print scenario configuration and description
│   ├── Execute configured scenario (FILE_SEARCH_BASELINE or AZURE_AI_SEARCH_RAG)
│   └── Collect performance metrics and citations
├── Run Azure OpenAI Assistants tests (sequential iterations)
│   ├── Print scenario configuration and description
│   ├── Execute configured scenario (vector_store_baseline or azure_ai_search_rag)
│   └── Collect performance metrics and citations
├── Generate comparison analysis via analysis_agent.py
├── Save results to timestamped directory (results/run_YYYYMMDD_HHMMSS/)
└── Display winner determination based on success rate and latency
```

### Expected Console Output
```
🎯 AZURE RAG API PERFORMANCE COMPARISON
🚀 AZURE AI FOUNDRY AGENTS API - Starting 10 iterations
📋 Active Scenario: FILE_SEARCH_BASELINE
📝 Description: Built-in file_search tool with vector store attachment...
⚙️  Configuration: manual_polling=false, vector_store_mode=true

🚀 AZURE OPENAI ASSISTANTS API - Starting 10 iterations  
📋 Active Scenario: vector_store_baseline
📝 Description: Assistants API with file_search tool (vector store baseline)
⚙️  Configuration: manual_polling=true, vector_store_mode=true

🏆 WINNER: Azure AI Foundry Agents API
   Reason: Faster response time (4.44s vs 6.86s)
```

### Telemetry Best Practices
- Import: `from telemetry import telemetry, create_performance_metrics`
- Add new instruments in `telemetry/otel_config.py` only if strictly needed
- Retain existing metric names to preserve historical dashboards
- TelemetryConfig class has been removed - use performance metrics utilities instead

### Resource Cleanup
- Each harness `cleanup()` method deletes created assistants/agents
- Ensure all new resources (threads, assistants) are properly disposed to avoid quota leaks
- Analysis agent automatically cleans up uploaded files and temporary agents

### Privacy & Security
- Content tracing disabled by default - only enable `AZURE_TRACING_GEN_AI_CONTENT_RECORDING_ENABLED` for debugging in non-production
- `.env` excluded from git via `.gitignore`
- Use `.env.example` as template for required environment variables
- Analysis agent respects content recording settings and uses secure file upload patterns

## Analysis Agent & Visualization

### AI-Powered Chart Generation
- **`src/analysis_agent.py`**: Uses Azure AI Foundry Code Interpreter for dynamic visualization generation
- **Key Environment Variables**:
  - `ANALYSIS_AGENT_ENABLE` (default: true) - Toggle analysis agent on/off
  - `ANALYSIS_AGENT_MAX_CHARTS` (default: 6) - Limit chart generation count
  - `ANALYSIS_AGENT_REQUIRE_PLAN` (default: true) - Agent prints planning section
  - `ANALYSIS_AGENT_MODEL_DEPLOYMENT` - Override model for analysis

### Chart Generation Process
1. **Upload** comparison JSON to Azure AI Foundry
2. **Agent Analysis**: AI Foundry Agent with Code Interpreter tool examines data structure
3. **Dynamic Generation**: Agent creates matplotlib/seaborn charts based on detected patterns
4. **Download**: Charts saved to `results/run_YYYYMMDD_HHMMSS/` with descriptive filenames
5. **Critical**: Enhanced prompts ensure clear API labeling ("Azure AI Foundry Agents API" vs "Azure OpenAI Assistants API")

### Visualization Best Practices
- **API Identification**: Charts must clearly distinguish which metrics belong to which API
- **File Naming**: Use scenario-specific prefixes (e.g., `agents_vs_assistants_file_search_performance.png`)
- **Statistical Annotations**: Include means, medians, 95th percentiles on charts
- **Readability**: Minimum (12,8) figure size, appropriate font sizes, avoid text overlap

## Troubleshooting

### Common Issues
- **Missing env vars**: Check console warnings in `main()` function of `run_comparison.py`
- **Empty metrics**: Verify polling loop reached terminal status (not stuck in queued/in_progress)
- **High variance**: Check network conditions; increase iterations if needed
- **Analysis agent failures**: Check `AI_FOUNDRY_PROJECT_ENDPOINT` is set and agent has Code Interpreter permissions
- **Unlabeled charts**: Analysis agent prompt has been enhanced for clear API identification in visualizations
- **Data structure issues**: Both APIs must use "results" key for consistency in JSON output
- **Missing charts**: Ensure both APIs appear in data structure for analysis agent processing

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
- ✅ When modifying analysis_agent.py, preserve environment variable controls and clear API labeling requirements
- ✅ Test analysis agent chart generation with sample data before deploying prompt changes

## Architecture Notes

This is a **dual API comparison framework** - not a RAG/vector store testing system. The current implementation focuses on basic API performance comparison between Azure AI Foundry Agents and Azure OpenAI Assistants APIs with comprehensive telemetry collection.

### Key Design Decisions
- **Mirror Architecture**: Both test harnesses implement identical interfaces for fair comparison
- **Polling Parity**: Status polling loops use exact same ['queued','in_progress','cancelling'] states
- **Telemetry Consistency**: OpenTelemetry spans/metrics use standardized naming for cross-API comparison
- **AI-Generated Analysis**: Uses Azure AI Foundry Code Interpreter for flexible, non-deterministic visualization
- **Environment-Driven Configuration**: All behaviors controlled via environment variables for reproducible testing
- **Timing Precision**: Separate API Time vs Total Time measurements provide granular performance insights
- **Data Structure Standardization**: Both APIs use "results" key format for reliable analysis agent processing
- **Dead Code Maintenance**: Regular Vulture analysis ensures clean, maintainable codebase

For questions about Azure permissions, CI/CD setup, or extending functionality, reference the specific section above or check the README.md in the docs/ directory.
