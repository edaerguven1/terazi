from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

class ModelCreate(BaseModel):
    name: str = Field(min_length=1)
    description: str | None = None

class ModelUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1)
    description: str | None = None

class BenchmarkCreate(BaseModel):
    name: str = Field(min_length=1)
    description: str | None = None


class BenchmarkUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1)
    description: str | None = None

class ModelResponse(BaseModel):
    id: int
    name: str
    description: str | None = None


class BenchmarkResponse(BaseModel):
    id: int
    name: str
    description: str | None = None

app = FastAPI(title="Terazi API")


@app.get("/health")
def health_check():
    return {"status": "ok"}

models = []
next_model_id = 1
benchmarks = []
next_benchmark_id = 1

@app.get("/models", response_model=list[ModelResponse])
def list_models():
    return models

@app.post("/models", status_code=201, response_model=ModelResponse)
def create_model(model: ModelCreate):
    global next_model_id

    new_model = {
        "id": next_model_id,
        "name": model.name,
        "description": model.description,
    }

    models.append(new_model)
    next_model_id += 1

    return new_model

@app.get("/models/{model_id}", response_model=ModelResponse)
def get_model(model_id: int):
    for model in models:
        if model["id"] == model_id:
            return model

    raise HTTPException(status_code=404, detail="Model bulunamadı")

@app.patch("/models/{model_id}", response_model=ModelResponse)
def update_model(model_id: int, update: ModelUpdate):
    changes = update.model_dump(exclude_unset=True)

    if "name" in changes and changes["name"] is None:
        raise HTTPException(
            status_code=422,
            detail="Model adı null olamaz",
        )

    for model in models:
        if model["id"] == model_id:
            model.update(changes)
            return model

    raise HTTPException(status_code=404, detail="Model bulunamadı")

@app.delete("/models/{model_id}", status_code=204)
def delete_model(model_id: int):
    for index, model in enumerate(models):
        if model["id"] == model_id:
            models.pop(index)
            return

    raise HTTPException(status_code=404, detail="Model bulunamadı")

@app.post("/benchmarks", status_code=201, response_model=BenchmarkResponse)
def create_benchmark(benchmark: BenchmarkCreate):
    global next_benchmark_id

    new_benchmark = {
        "id": next_benchmark_id,
        "name": benchmark.name,
        "description": benchmark.description,
    }

    benchmarks.append(new_benchmark)
    next_benchmark_id += 1

    return new_benchmark

@app.get("/benchmarks", response_model=list[BenchmarkResponse])
def list_benchmarks():
    return benchmarks

@app.get("/benchmarks/{benchmark_id}", response_model=BenchmarkResponse)
def get_benchmark(benchmark_id: int):
    for benchmark in benchmarks:
        if benchmark["id"] == benchmark_id:
            return benchmark

    raise HTTPException(
        status_code=404,
        detail="Kıyaslama seti bulunamadı",
    )

@app.patch("/benchmarks/{benchmark_id}", response_model=BenchmarkResponse)
def update_benchmark(benchmark_id: int, update: BenchmarkUpdate):
    changes = update.model_dump(exclude_unset=True)

    if "name" in changes and changes["name"] is None:
        raise HTTPException(
            status_code=422,
            detail="Kıyaslama seti adı null olamaz",
        )

    for benchmark in benchmarks:
        if benchmark["id"] == benchmark_id:
            benchmark.update(changes)
            return benchmark

    raise HTTPException(
        status_code=404,
        detail="Kıyaslama seti bulunamadı",
    )

@app.delete("/benchmarks/{benchmark_id}", status_code=204)
def delete_benchmark(benchmark_id: int):
    for index, benchmark in enumerate(benchmarks):
        if benchmark["id"] == benchmark_id:
            benchmarks.pop(index)
            return

    raise HTTPException(
        status_code=404,
        detail="Kıyaslama seti bulunamadı",
    )