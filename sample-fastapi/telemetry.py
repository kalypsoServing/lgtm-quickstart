import os
import logging
import asyncio
from functools import wraps

# Pyroscope
import pyroscope
from pyroscope.otel import PyroscopeSpanProcessor

# OpenTelemetry
from opentelemetry import trace
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
from opentelemetry.sdk.resources import Resource

# Configure logger
logger = logging.getLogger(__name__)

def setup_telemetry(app_name: str = "sample-fastapi"):
    """
    Initialize OpenTelemetry and Pyroscope profiling manually.
    """
    # 1. Setup OpenTelemetry
    otel_endpoint = os.getenv("OTEL_EXPORTER_OTLP_ENDPOINT", "http://otel-collector.observability.svc.cluster.local:4318/v1/traces")
    logger.info(f"Configuring OpenTelemetry with endpoint: {otel_endpoint}")

    resource = Resource.create(attributes={
        "service.name": app_name,
        "service.version": "0.1.0",
        "deployment.environment": os.getenv("ENV", "production")
    })

    provider = TracerProvider(resource=resource)
    
    # OTLP Exporter (HTTP)
    otlp_exporter = OTLPSpanExporter(endpoint=otel_endpoint)
    span_processor = BatchSpanProcessor(otlp_exporter)
    provider.add_span_processor(span_processor)

    # Set global tracer provider
    trace.set_tracer_provider(provider)
    logger.info("OpenTelemetry TracerProvider configured")

    # 2. Setup Pyroscope
    # Microservices 모드에서는 distributor 서비스를 사용
    pyroscope_server = os.getenv("PYROSCOPE_SERVER_ADDRESS", "http://pyroscope-distributor.pyroscope.svc.cluster.local:4040")
    logger.info(f"Configuring Pyroscope: {pyroscope_server}")

    pyroscope.configure(
        application_name=app_name,
        server_address=pyroscope_server,
        detect_subprocesses=True,
        enable_logging=True,  # Pyroscope SDK 로깅 활성화
        tags={
            "env": os.getenv("ENV", "production"),
            "region": os.getenv("REGION", "local"),
            "service_name": app_name,
        }
    )
    logger.info("Pyroscope profiling configured")

    # 3. Add Pyroscope Span Processor to OTel Provider
    # 이것은 traces와 profiles를 연결하기 위한 것입니다
    provider = trace.get_tracer_provider()
    provider.add_span_processor(PyroscopeSpanProcessor())
    logger.info("PyroscopeSpanProcessor added to TracerProvider")


def trace_span(span_name: str = None):
    """
    Decorator for tracing function calls with OpenTelemetry spans.

    Note: Pyroscope 프로파일링은 py-spy를 통해 스택 트레이스를 자동 수집하므로
    함수별 tag_wrapper는 불필요합니다. 스택 트레이스에 이미 함수 정보가 포함됩니다.

    Args:
        span_name: Optional custom span name. If not provided, uses the function name.
    """
    def decorator(func):
        # span_name이 제공되지 않으면 함수 이름 사용
        effective_span_name = span_name or func.__name__

        @wraps(func)
        async def async_wrapper(*args, **kwargs):
            tracer = trace.get_tracer(__name__)
            with tracer.start_as_current_span(effective_span_name):
                try:
                    result = await func(*args, **kwargs)
                    return result
                except Exception as e:
                    span = trace.get_current_span()
                    span.set_attribute("error", True)
                    span.add_event("Exception occurred", {"message": str(e)})
                    raise

        @wraps(func)
        def sync_wrapper(*args, **kwargs):
            tracer = trace.get_tracer(__name__)
            with tracer.start_as_current_span(effective_span_name):
                try:
                    result = func(*args, **kwargs)
                    return result
                except Exception as e:
                    span = trace.get_current_span()
                    span.set_attribute("error", True)
                    span.add_event("Exception occurred", {"message": str(e)})
                    raise

        if asyncio.iscoroutinefunction(func):
            return async_wrapper
        else:
            return sync_wrapper
    return decorator
