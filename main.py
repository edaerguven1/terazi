from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field


class ModelCreate(BaseModel):
    name: str = Field(min_length=1)
    description: str | None = None

app = FastAPI(title="Terazi API")


@app.get("/health")
def health_check():
    return {"status": "ok"}

models = []

@app.get("/models")
def list_models():
    return models

@app.post("/models", status_code=201)
def create_model(model: ModelCreate):
    new_model = {
        "id": len(models) + 1,
        "name": model.name,
        "description": model.description,
    }

    models.append(new_model)
    return new_model

@app.get("/models/{model_id}")
def get_model(model_id: int):
    for model in models:
        if model["id"] == model_id:
            return model

    raise HTTPException(status_code=404, detail="Model bulunamadı")