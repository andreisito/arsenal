from arsenal.task_pipeline.telemetry import PipelineTelemetry


def test_stage_telemetry_has_no_task_identifier_labels():
    telemetry = PipelineTelemetry()
    with telemetry.stage("normalize"):
        pass
    metrics = telemetry.metric_reader.get_metrics_data()
    assert metrics is not None
    assert all(
        "task" not in str(metric.data)
        for resource in metrics.resource_metrics
        for scope in resource.scope_metrics
        for metric in scope.metrics
    )
