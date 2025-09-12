"""
OpenTelemetry Configuration for AI Performance Testing
Provides unified telemetry setup for both AI Foundry Agents and Assistants APIs
Now with proper Azure AI Foundry tracing and Entra ID authentication
"""

import os
import logging
from typing import Optional
from opentelemetry import trace, metrics
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor, ConsoleSpanExporter
from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk.metrics.export import ConsoleMetricExporter, PeriodicExportingMetricReader
from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
from opentelemetry.exporter.otlp.proto.grpc.metric_exporter import OTLPMetricExporter
from opentelemetry.sdk.resources import Resource
from azure.monitor.opentelemetry import configure_azure_monitor
from azure.core.settings import settings

# Import Azure AI Foundry tracing configuration
try:
    from config.azure_ai_foundry_tracing import configure_azure_ai_foundry_tracing, get_tracer
    AI_FOUNDRY_TRACING_AVAILABLE = True
except ImportError:
    AI_FOUNDRY_TRACING_AVAILABLE = False
    print("Azure AI Foundry tracing configuration not available")


class TelemetryConfig:
    """Centralized OpenTelemetry configuration for AI performance testing"""

    def __init__(self, service_name: str = "ai-performance-testing"):
        self.service_name = service_name
        self.tracer = None
        self.meter = None
        self.logger = logging.getLogger(__name__)

    def setup_azure_monitor(self) -> bool:
        """Configure Azure Monitor integration with AI Foundry tracing"""

        # First try to use AI Foundry tracing configuration
        if AI_FOUNDRY_TRACING_AVAILABLE:
            try:
                self.logger.info("Configuring Azure AI Foundry tracing with Entra ID authentication...")
                # Check for Microsoft docs environment variable for content capture
                enable_content = os.environ.get('OTEL_INSTRUMENTATION_GENAI_CAPTURE_MESSAGE_CONTENT', 'true').lower() == 'true'
                success = configure_azure_ai_foundry_tracing(enable_content_recording=enable_content)
                if success:
                    self.logger.info("✅ Azure AI Foundry tracing configured successfully - traces will appear in AI Foundry Portal")
                    return True
                else:
                    self.logger.warning("AI Foundry tracing failed, falling back to direct Application Insights")
            except Exception as e:
                self.logger.error(f"AI Foundry tracing error: {e}")

        # Fallback to direct Application Insights connection string
        connection_string = os.getenv("APPLICATIONINSIGHTS_CONNECTION_STRING")
        if not connection_string:
            self.logger.warning("No Application Insights connection string found - telemetry disabled")
            return False

        try:
            configure_azure_monitor(
                connection_string=connection_string,
                enable_live_metrics=True
            )
            self.logger.info("Azure Monitor telemetry configured successfully (direct connection)")
            return True
        except Exception as e:
            self.logger.error(f"Failed to configure Azure Monitor: {e}")
            return False

    def setup_otlp_exporters(self, endpoint: str = "http://localhost:4317") -> bool:
        """Configure OTLP exporters for local development"""
        try:
            # Resource configuration
            resource = Resource.create({
                "service.name": self.service_name,
                "service.version": "1.0.0",
                "environment": os.getenv("ENVIRONMENT", "development")
            })

            # Trace configuration
            tracer_provider = TracerProvider(resource=resource)

            # Add OTLP span exporter
            otlp_span_exporter = OTLPSpanExporter(endpoint=endpoint, insecure=True)
            span_processor = BatchSpanProcessor(otlp_span_exporter)
            tracer_provider.add_span_processor(span_processor)

            # Add console exporter for debugging
            console_span_exporter = ConsoleSpanExporter()
            console_processor = BatchSpanProcessor(console_span_exporter)
            tracer_provider.add_span_processor(console_processor)

            trace.set_tracer_provider(tracer_provider)

            # Metrics configuration
            otlp_metric_exporter = OTLPMetricExporter(endpoint=endpoint, insecure=True)
            console_metric_exporter = ConsoleMetricExporter()

            metric_readers = [
                PeriodicExportingMetricReader(otlp_metric_exporter, export_interval_millis=10000),
                PeriodicExportingMetricReader(console_metric_exporter, export_interval_millis=30000)
            ]

            meter_provider = MeterProvider(resource=resource, metric_readers=metric_readers)
            metrics.set_meter_provider(meter_provider)

            self.logger.info(f"OTLP exporters configured for endpoint: {endpoint}")
            return True

        except Exception as e:
            self.logger.error(f"Failed to configure OTLP exporters: {e}")
            return False

    def setup_azure_ai_tracing(self):
        """Configure Azure AI specific tracing settings"""
        # Enable Azure Core tracing
        settings.tracing_implementation = "opentelemetry"

        # Check for Microsoft docs environment variable for content capture
        content_recording = os.getenv("OTEL_INSTRUMENTATION_GENAI_CAPTURE_MESSAGE_CONTENT", "true").lower()
        if content_recording == "true":
            self.logger.info("✅ GenAI content capture enabled (OTEL_INSTRUMENTATION_GENAI_CAPTURE_MESSAGE_CONTENT=true)")
        else:
            self.logger.warning("⚠️ GenAI content capture disabled - set OTEL_INSTRUMENTATION_GENAI_CAPTURE_MESSAGE_CONTENT=true for AI Foundry UI")

        self.logger.info("Azure AI tracing configured")

    def setup_openai_tracing(self):
        """Configure OpenAI experimental tracing"""
        # Enable OpenAI experimental OpenTelemetry support
        os.environ["OPENAI_EXPERIMENTAL_ENABLE_OPEN_TELEMETRY"] = "true"
        self.logger.info("OpenAI experimental tracing enabled")

    def get_tracer(self, name: Optional[str] = None) -> trace.Tracer:
        """Get a configured tracer instance"""
        tracer_name = name or self.service_name
        return trace.get_tracer(tracer_name)

    def get_meter(self, name: Optional[str] = None) -> metrics.Meter:
        """Get a configured meter instance"""
        meter_name = name or self.service_name
        return metrics.get_meter(meter_name)

    def initialize_full_stack(self) -> dict:
        """Initialize complete telemetry stack with all configurations"""
        results = {}

        # Setup Azure Monitor (production)
        results['azure_monitor'] = self.setup_azure_monitor()

        # Setup OTLP exporters (development) - only if OTLP_ENDPOINT is set
        if os.getenv("OTLP_ENDPOINT"):
            results['otlp'] = self.setup_otlp_exporters()
        else:
            results['otlp'] = False

        # Setup AI-specific tracing
        self.setup_azure_ai_tracing()
        self.setup_openai_tracing()

        # Create tracer and meter instances
        self.tracer = self.get_tracer()
        self.meter = self.get_meter()

        self.logger.info("Full telemetry stack initialized")
        return results


def create_performance_metrics(meter: metrics.Meter):
    """Create performance-specific metrics instruments"""

    metrics_instruments = {
        # Latency metrics
        'api_latency': meter.create_histogram(
            name="api_latency_seconds",
            description="API request latency in seconds",
            unit="s"
        ),
        'time_to_first_token': meter.create_histogram(
            name="time_to_first_token_seconds",
            description="Time to first token in seconds",
            unit="s"
        ),
        'token_generation_rate': meter.create_histogram(
            name="token_generation_rate",
            description="Tokens generated per second",
            unit="tokens/s"
        ),

        # Throughput metrics
        'requests_total': meter.create_counter(
            name="requests_total",
            description="Total number of requests made"
        ),
        'tokens_processed': meter.create_counter(
            name="tokens_processed_total",
            description="Total tokens processed"
        ),

        # Error metrics
        'errors_total': meter.create_counter(
            name="errors_total",
            description="Total number of errors"
        ),

        # Resource metrics
        'active_requests': meter.create_up_down_counter(
            name="active_requests",
            description="Number of active requests"
        )
    }

    return metrics_instruments


# Global telemetry instance
telemetry = TelemetryConfig()

# Initialize on module import
telemetry.initialize_full_stack()
