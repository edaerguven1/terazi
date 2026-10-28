import pytest
from pydantic import ValidationError

from main import (
    BenchmarkCreate,
    BenchmarkUpdate,
    ModelCreate,
    ModelUpdate,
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
