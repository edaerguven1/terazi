from fastapi import FastAPI

app = FastAPI(title="Terazi API")


@app.get("/health")
def health_check():
    return {"status": "ok"}