from __future__ import annotations

from contextlib import contextmanager
import os
from time import perf_counter
from typing import Iterator

from opentelemetry import metrics, trace
from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk.metrics.export import InMemoryMetricReader
from opentelemetry.sdk.metrics.export import PeriodicExportingMetricReader
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from opentelemetry.exporter.otlp.proto.grpc.metric_exporter import OTLPMetricExporter
from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter


class PipelineTelemetry:
    """Low-cardinality stage telemetry with explicit flushing for finite commands."""

    def __init__(self) -> None:
        endpoint = os.getenv("ARSENAL_OTLP_ENDPOINT")
        self.metric_reader = InMemoryMetricReader() if endpoint is None else PeriodicExportingMetricReader(
            OTLPMetricExporter(endpoint=endpoint)
        )
        self.tracer_provider = TracerProvider()
        self.meter_provider = MeterProvider(metric_readers=[self.metric_reader])
        if endpoint is not None:
            self.tracer_provider.add_span_processor(BatchSpanProcessor(OTLPSpanExporter(endpoint=endpoint)))
        self.tracer = self.tracer_provider.get_tracer("arsenal.task_pipeline")
        meter = self.meter_provider.get_meter("arsenal.task_pipeline")
        self.stage_count = meter.create_counter("arsenal_stage_total", unit="1")
        self.stage_duration = meter.create_histogram("arsenal_stage_duration_seconds", unit="s")
        self.worker_active = meter.create_up_down_counter("arsenal_workers_active", unit="1")
        self.retries = meter.create_counter("arsenal_stage_retries_total", unit="1")

    @contextmanager
    def stage(self, stage: str, *, status: str = "completed", retry: bool = False) -> Iterator[None]:
        started = perf_counter()
        self.worker_active.add(1, {"stage": stage})
        with self.tracer.start_as_current_span("arsenal.stage", attributes={"stage": stage}):
            try:
                yield
            except Exception:
                status = "failed"
                raise
            finally:
                self.stage_count.add(1, {"stage": stage, "status": status})
                self.stage_duration.record(perf_counter() - started, {"stage": stage})
                self.worker_active.add(-1, {"stage": stage})
                if retry:
                    self.retries.add(1, {"stage": stage})

    def force_flush(self) -> bool:
        return self.meter_provider.force_flush() and self.tracer_provider.force_flush()


__all__ = ["PipelineTelemetry"]
