"""
OpenTelemetry Configuration for AI Performance Testing
Provides unified telemetry setup for both AI Foundry Agents and Assistants APIs
Now with proper Azure AI Foundry tracing and Entra ID authentication
"""

import logging

# Import Azure AI Foundry tracing configuration
try:
    from config.azure_ai_foundry_tracing import configure_azure_ai_foundry_tracing, get_tracer
    AI_FOUNDRY_TRACING_AVAILABLE = True
except ImportError:
    AI_FOUNDRY_TRACING_AVAILABLE = False
    print("Azure AI Foundry tracing configuration not available")


# Performance metrics creation utilities for test harnesses

def create_performance_metrics(meter):
    """Create standardized performance metric instruments for test harnesses"""
    return {
        'api_latency': meter.create_histogram("api_latency", description="API call latency in seconds"),
        'time_to_first_token': meter.create_histogram("time_to_first_token", description="Time to first token in seconds"),
        'token_generation_rate': meter.create_histogram("token_generation_rate", description="Tokens per second"),
        'requests_total': meter.create_counter("requests_total", description="Total API requests"),
        'tokens_processed': meter.create_counter("tokens_processed", description="Total tokens processed"),
        'errors_total': meter.create_counter("errors_total", description="Total API errors"),
        'active_requests': meter.create_up_down_counter("active_requests", description="Currently active requests")
    }
