from benchmarks.warm_path import run_warm_benchmark


def test_warm_benchmark_reports_required_measurements(tmp_path):
    for index in range(3):
        task = tmp_path / f"task-{index}"
        task.mkdir()
        (task / "instruction.md").write_text("warm")
    result = run_warm_benchmark(tmp_path, workers=4)
    assert result["tasks"] == 3
    assert result["workers"] == 4
    assert result["warm_cache"] is True
    assert result["throughput_tasks_per_second"] > 0
    assert result["mode"] == "warm-catalog-only"
