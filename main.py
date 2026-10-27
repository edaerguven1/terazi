from fastapi import Depends, FastAPI, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session
from sqlalchemy import select

from database import get_db
from models import Model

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
    model_config = ConfigDict(from_attributes=True)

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


benchmarks = []
next_benchmark_id = 1

@app.get("/models", response_model=list[ModelResponse])
def list_models(db: Session = Depends(get_db)):
    statement = select(Model).order_by(Model.id)
    return db.scalars(statement).all()

@app.post("/models", status_code=201, response_model=ModelResponse)
def create_model(model: ModelCreate, db: Session = Depends(get_db)):
    new_model = Model(
        name=model.name,
        description=model.description,
    )

    db.add(new_model)
    db.commit()
    db.refresh(new_model)

    return new_model

@app.get("/models/{model_id}", response_model=ModelResponse)
def get_model(model_id: int, db: Session = Depends(get_db)):
    model = db.get(Model, model_id)

    if model is None:
        raise HTTPException(
            status_code=404,
            detail="Model bulunamadı",
        )

    return model
    
@app.patch("/models/{model_id}", response_model=ModelResponse)
def update_model(
    model_id: int,
    update: ModelUpdate,
    db: Session = Depends(get_db),
):
    model = db.get(Model, model_id)

    if model is None:
        raise HTTPException(status_code=404, detail="Model bulunamadı")

    changes = update.model_dump(exclude_unset=True)

    if "name" in changes and changes["name"] is None:
        raise HTTPException(
            status_code=422,
            detail="Model adı null olamaz",
        )

    for field, value in changes.items():
        setattr(model, field, value)

    db.commit()
    db.refresh(model)

    return model
 
@app.delete("/models/{model_id}", status_code=204)
def delete_model(model_id: int, db: Session = Depends(get_db)):
    model = db.get(Model, model_id)

    if model is None:
        raise HTTPException(
            status_code=404,
            detail="Model bulunamadı",
        )

    db.delete(model)
    db.commit()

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