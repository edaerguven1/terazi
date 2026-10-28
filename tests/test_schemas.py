import pytest
from pydantic import ValidationError

from main import BenchmarkCreate, ModelCreate


def test_model_create_rejects_empty_name():
    with pytest.raises(ValidationError):
        ModelCreate(name="")


def test_benchmark_create_rejects_empty_name():
    with pytest.raises(ValidationError):
        BenchmarkCreate(name="")
