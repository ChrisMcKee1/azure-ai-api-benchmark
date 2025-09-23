# Copilot / AI agent instructions — python-ai-testing

## Purpose

Production-grade performance comparison framework for Azure AI Foundry Agents API vs Azure OpenAI Assistants API with comprehensive telemetry, metrics collection, timing analysis, and AI-powered visualization capabilities. Supports dual API testing with unified OpenTelemetry instrumentation and Azure Monitor integration.

**Recent Major Updates (September 2025):**
- Simplified test harnesses: removed over-engineered delays, polling configurations, and redundant flags
- Enhanced analysis agent with explicit comparative visualization requirements  
- Fixed citation extraction using SDK-native annotation patterns
- Unified configuration using only essential environment variables
- Modernized code patterns: direct property access, SDK helper usage, simplified configuration

### Code Modernization Guidelines (Post-Cleanup)
- **Avoid Intermediate Variables**: Use direct property access instead of creating temporary variables
- **Leverage SDK Helpers**: Use built-in properties like `msg.text_messages` and `msg.file_citation_annotations`
- **Simple Configuration**: Boolean environment variable parsing should be direct, not defensive
- **Remove Debug Code**: Eliminate print statements and debug logging that adds noise
- **Unified Patterns**: Both test harnesses should follow identical implementation patterns

## Project Structure

### Current Architecture
```
python-ai-testing/
├── src/                          # Main orchestrators and test implementations
│   ├── run_comparison.py         # Primary orchestrator for API comparison
│   ├── azure_foundry_agents_test.py   # AI Foundry Agents API test harness (simplified)
│   ├── azure_openai_assistants_test.py # Azure OpenAI Assistants API test harness (simplified)
│   └── analysis_agent.py         # Result analysis and report generation (enhanced prompts)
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
- **Azure OpenAI**: `AZURE_OPENAI_ENDPOINT`, `AZURE_OPENAI_API_KEY`, `AZURE_OPENAI_API_VERSION`

### Essential Configuration Variables  
- **Test Configuration**: `TEST_ITERATIONS` (default: 10), `TEST_PROMPT` (default: Power Platform licensing question)
- **Scenario Control**: `AGENTS_VECTOR_STORE_BASELINE`, `ASSISTANTS_VECTOR_STORE_BASELINE` (true=FILE_SEARCH_BASELINE, false=AZURE_AI_SEARCH_RAG)
- **Model Deployments**: `AGENTS_MODEL_DEPLOYMENT`, `ASSISTANTS_MODEL_DEPLOYMENT`, `ANALYSIS_AGENT_MODEL_DEPLOYMENT`

### Optional Variables
- **Telemetry**: `APPLICATIONINSIGHTS_CONNECTION_STRING`, `OTLP_ENDPOINT`
- **Content Capture**: `OTEL_INSTRUMENTATION_GENAI_CAPTURE_MESSAGE_CONTENT` (enabled for Azure AI Foundry tracing UI)
- **Azure AI Search**: `AZURE_SEARCH_ENDPOINT`, `AZURE_SEARCH_KEY`, `AZURE_SEARCH_INDEX_NAME`, `AZURE_EMBEDDING_DEPLOYMENT`
- **Analysis Agent**: `ANALYSIS_AGENT_ENABLE` (default: true), `ANALYSIS_AGENT_MAX_CHARTS` (default: 6)

### Recently Removed/Deprecated Variables
- **Polling Configuration**: `*_MANUAL_POLLING`, `*_POLL_INTERVAL_SECONDS` - now unified to simple 1-second polling
- **Rate Limiting**: `*_RATE_LIMIT_RETRIES` - simplified error handling
- **Iteration Delays**: `TEST_ITERATION_DELAY_SECONDS` - removed for faster execution
- **Force Flags**: `FORCE_FILE_SEARCH` - scenario determination now based on vector store baseline flags only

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

### Simplified Polling Implementation (Recent Update)
```python
# Both APIs now use unified simple polling (no more complex configuration)
while run.status in ["queued", "in_progress"]:
    time.sleep(1)  # Simple 1-second polling
    run = client.get_run(thread_id=thread_id, run_id=run.id)
```

### Code Simplification Patterns (Recent Cleanup)
- **Direct Property Access**: Use `msg.file_citation_annotations` instead of creating intermediate variables
- **Eliminate Unnecessary Variables**: Access object properties directly rather than storing in temporary variables
- **SDK Helper Properties**: Leverage built-in SDK helpers like `msg.text_messages` and `msg.file_citation_annotations`
- **Streamlined Configuration**: Remove defensive variable parsing, use simple boolean checks
- **Example**: `citation_count += len(msg.file_citation_annotations)` instead of creating citation lists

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
⚙️  Configuration: vector_store_mode=true

🚀 AZURE OPENAI ASSISTANTS API - Starting 10 iterations  
📋 Active Scenario: vector_store_baseline
📝 Description: Assistants API with file_search tool (vector store baseline)
⚙️  Configuration: vector_store_mode=true

🏆 WINNER: Azure AI Foundry Agents API
   Reason: Faster response time (4.44s vs 6.86s)
```

### Citation Extraction Patterns (Critical for Accuracy)
```python
# Azure Foundry Agents - Use SDK helper properties
citation_count += len(msg.file_citation_annotations)

# Azure OpenAI Assistants - Use annotation pattern from Microsoft docs
if hasattr(message_content, 'annotations'):
    for annotation in message_content.annotations:
        if hasattr(annotation, 'file_citation') and annotation.file_citation:
            citation_count += 1
```

### Telemetry & Performance Metrics
- **Import Pattern**: `from telemetry import create_performance_metrics` OR use `SimpleTelemetry` class in each harness
- **Standard Metrics**: `api_latency`, `requests_total`, `errors_total` (exact names preserve historical dashboards)
- **Metric Recording**: Always include API labels: `{"api": "foundry_agents"}` or `{"api": "openai_assistants"}`
- **TelemetryConfig**: Deprecated class removed in cleanup - use performance metrics utilities instead

### Resource Cleanup Standards
- Each harness `cleanup()` method deletes created assistants/agents
- Ensure all new resources (threads, assistants) are properly disposed to avoid quota leaks  
- Analysis agent automatically cleans up uploaded files and temporary agents
- Always call cleanup in finally blocks for robust resource management

### Privacy & Security
- Content tracing disabled by default - only enable `OTEL_INSTRUMENTATION_GENAI_CAPTURE_MESSAGE_CONTENT` for debugging in non-production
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

## Troubleshooting & Debugging

### Common Issues & Solutions
- **Missing env vars**: Check console warnings in `main()` function of `run_comparison.py`
- **Empty metrics**: Verify polling loop reached terminal status (not stuck in queued/in_progress)
- **High variance**: Check network conditions; increase iterations if needed
- **Analysis agent failures**: Check `AI_FOUNDRY_PROJECT_ENDPOINT` is set and agent has Code Interpreter permissions
- **Unlabeled charts**: Analysis agent prompt has been enhanced for clear API identification in visualizations
- **Data structure issues**: Both APIs must use "results" key for consistency in JSON output
- **Missing charts**: Ensure both APIs appear in data structure for analysis agent processing

### Test Execution Debugging
- Tests run from project root directory
- Results auto-generated in `results/run_YYYYMMDD_HHMMSS/` directories
- JSON outputs include detailed performance metrics and timing data
- Check individual harness logs for initialization or authentication failures
- Verify proper file paths and Azure resource accessibility

## PR Guidelines for AI Agents

When making changes to the codebase, follow these guidelines to maintain consistency and reliability:

### Code Quality Standards
- ✅ Preserve async/await patterns in test harnesses
- ✅ Maintain polling logic for status transitions (`['queued','in_progress','cancelling']`)
- ✅ Keep metric/span naming conventions unchanged (preserves historical dashboards)
- ✅ Ensure results artifacts still generate (JSON, logs)
- ✅ Document any new scenarios in commit messages
- ✅ Test both API harnesses for parity

### Analysis Agent Changes
- ✅ When modifying `analysis_agent.py`, preserve environment variable controls and clear API labeling requirements
- ✅ Test analysis agent chart generation with sample data before deploying prompt changes
- ✅ Ensure charts clearly distinguish between "Azure AI Foundry Agents API" vs "Azure OpenAI Assistants API"

### Modern Code Patterns
- ✅ Follow simplified code patterns: direct property access, no unnecessary variables, leverage SDK helpers
- ✅ Remove configuration complexity: use simple boolean flags, eliminate defensive parsing
- ✅ Use standard citation extraction patterns documented above
- ✅ Maintain unified timing implementation across both harnesses

### Testing & Validation
- ✅ Run both harnesses independently to verify scenario parity
- ✅ Check that telemetry spans and metrics are properly recorded
- ✅ Validate that analysis agent can process output from both APIs
- ✅ Ensure resource cleanup works correctly to avoid quota leaks

## Architecture Notes

This is a **dual API comparison framework** - not a RAG/vector store testing system. The current implementation focuses on basic API performance comparison between Azure AI Foundry Agents and Azure OpenAI Assistants APIs with comprehensive telemetry collection.

### Key Design Decisions
- **Mirror Architecture**: Both test harnesses implement identical interfaces for fair comparison
- **Polling Parity**: Status polling loops use exact same `['queued','in_progress','cancelling']` states
- **Telemetry Consistency**: OpenTelemetry spans/metrics use standardized naming for cross-API comparison
- **AI-Generated Analysis**: Uses Azure AI Foundry Code Interpreter for flexible, non-deterministic visualization
- **Environment-Driven Configuration**: All behaviors controlled via environment variables for reproducible testing
- **Timing Precision**: Separate API Time vs Total Time measurements provide granular performance insights
- **Data Structure Standardization**: Both APIs use "results" key format for reliable analysis agent processing
- **Code Simplification**: Direct property access, no intermediate variables, leverage SDK built-in helpers
- **Dead Code Maintenance**: Regular Vulture analysis ensures clean, maintainable codebase

### Telemetry & Instrumentation
- **OpenTelemetry**: Unified tracing and metrics across both APIs with Azure Monitor integration
- **SimpleTelemetry**: Inlined telemetry setup in each test harness for customer sharing
- **Metric Naming**: Standardized instrument names (`api_latency`, `requests_total`, `errors_total`)
- **Content Capture**: Disabled by default for PII protection, configurable via `OTEL_INSTRUMENTATION_GENAI_CAPTURE_MESSAGE_CONTENT`

### Citation Extraction Patterns (Critical Implementation)
```python
# Azure Foundry Agents - Use SDK helper properties
citation_count += len(msg.file_citation_annotations)

# Azure OpenAI Assistants - Use annotation pattern from Microsoft docs
if hasattr(message_content, 'annotations'):
    for annotation in message_content.annotations:
        if hasattr(annotation, 'file_citation') and annotation.file_citation:
            citation_count += 1
```

### Timing Implementation Standards
```python
# Standard timing pattern used in both harnesses
start_time = time.time()                    # Total time starts
# ... context retrieval if needed ...
api_start = time.time()                     # API time starts
# ... create thread, send message, poll status ...
api_time = time.time() - api_start          # API time ends
response_start = time.time()
# ... retrieve messages ...
total_time = time.time() - start_time       # Total time ends
```

### Polling Implementation (Unified)
```python
# Both APIs use identical simple polling
while run.status in ["queued", "in_progress"]:
    time.sleep(1)  # Simple 1-second polling
    run = client.get_run(thread_id=thread_id, run_id=run.id)
```

For questions about Azure permissions, CI/CD setup, or extending functionality, reference the specific section above or check the README.md in the docs/ directory.
