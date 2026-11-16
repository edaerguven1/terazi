import pytest
from pydantic import ValidationError

from main import (
    BenchmarkCreate,
    BenchmarkUpdate,
    ModelCreate,
    ModelUpdate,
    RunCreate,
)


def test_model_create_rejects_empty_name():
    with pytest.raises(ValidationError):
        ModelCreate(name="")


def test_benchmark_create_rejects_empty_name():
    with pytest.raises(ValidationError):
        BenchmarkCreate(name="")


@pytest.mark.parametrize(
    "schema",
    [ModelCreate, BenchmarkCreate],
)
def test_create_rejects_name_longer_than_200_characters(schema):
    with pytest.raises(ValidationError):
        schema(name="a" * 201)


@pytest.mark.parametrize(
    "schema",
    [ModelUpdate, BenchmarkUpdate],
)
def test_update_rejects_name_longer_than_200_characters(schema):
    with pytest.raises(ValidationError):
        schema(name="a" * 201)


@pytest.mark.parametrize(
    "schema",
    [ModelCreate, BenchmarkCreate, ModelUpdate, BenchmarkUpdate],
)
def test_name_rejects_whitespace_only(schema):
    with pytest.raises(ValidationError):
        schema(name="   ")


@pytest.mark.parametrize(
    "schema",
    [ModelCreate, BenchmarkCreate, ModelUpdate, BenchmarkUpdate],
)
def test_name_trims_surrounding_whitespace(schema):
    data = schema(name="  Deneme adı  ")

    assert data.name == "Deneme adı"


@pytest.mark.parametrize("schema", [ModelCreate, ModelUpdate])
@pytest.mark.parametrize("assistant_id", [0, -1, "16", True])
def test_model_rejects_invalid_assistant_id(schema, assistant_id):
    with pytest.raises(ValidationError):
        schema(
            name="Test modeli",
            provider="aigency",
            assistant_id=assistant_id,
        )


@pytest.mark.parametrize(
    ("model_id", "benchmark_id"),
    [
        (0, 9),
        (4, -1),
        ("4", 9),
        (4, True),
    ],
)
def test_run_create_rejects_invalid_ids(model_id, benchmark_id):
    with pytest.raises(ValidationError):
        RunCreate(
            model_id=model_id,
            benchmark_id=benchmark_id,
        )
