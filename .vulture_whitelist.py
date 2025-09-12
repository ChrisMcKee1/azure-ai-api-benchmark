# Vulture whitelist for AI Performance Testing Suite
# These are legitimate utility functions and API fields that appear unused but should be kept

# Utility functions for future configuration management
get_required_env_var
get_optional_env_var

# API result fields used for debugging and logging (set in return objects)
thread_id
run_id

# Configuration fields for future load testing features
concurrent_requests
timeout

# Debugging and utility methods
get_connection_string
create_test_session_span

# OpenTelemetry settings attributes
tracing_implementation
