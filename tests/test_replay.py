import runpy
from pathlib import Path

import pytest

ingest = runpy.run_path(str(Path(__file__).parents[1] / "examples/replay.py"))["ingest"]


def test_replay_and_increment():
    first = "The inlet pressure stayed constant. " * 8
    second = "The outlet flow fell rapidly. " * 8
    manifest, points = set(), {}
    with pytest.raises(InterruptedError):
        ingest([first, second], manifest, points, fail_after=1)
    assert not manifest and len(points) == 1
    assert ingest([first, second, first], manifest, points) == 2
    assert len(points) == 2
    assert ingest([second, first], manifest, points) == 0
    assert ingest([first, second + " Revised."], manifest, points) == 1
    assert len(points) == 3


def test_job_orders_manifest_after_publication():
    source = (Path(__file__).parents[1] / "spark_jobs/parse_and_chunk.py").read_text()
    assert source.index("if n_good + n_bad != n_new") < source.index('s3("silver/chunks")')
    assert source.index('.write.format("kafka")') < source.rindex('s3("silver/documents")')
