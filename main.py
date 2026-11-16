import logging
from collections.abc import Sequence
from datetime import datetime
from pathlib import Path
from typing import Annotated, Literal

from fastapi import Depends, FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from comparison_service import compare_runs
from database import get_db
from evaluation_report import (
    get_run_confidence_interval,
    get_run_resource_usage,
    summarize_run,
)
from final_report import build_final_report
from logging_config import configure_logging
from models import Answer, Benchmark, Model, Question, QuestionExecution, Run
from run_validation import (
    bind_run_snapshot,
    get_default_run_settings,
    validate_run_configuration,
)

Name = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        min_length=1,
        max_length=200,
    ),
]

configure_logging()

logger = logging.getLogger(__name__)


class ModelCreate(BaseModel):
    name: Name
    description: str | None = None
    provider: (
        Annotated[
            str,
            StringConstraints(
                strip_whitespace=True,
                min_length=1,
                max_length=50,
            ),
        ]
        | None
    ) = None
    assistant_id: int | None = Field(default=None, strict=True, gt=0)
    model_identifier: (
        Annotated[
            str,
            StringConstraints(
                strip_whitespace=True,
                min_length=1,
                max_length=200,
            ),
        ]
        | None
    ) = None


class ModelUpdate(BaseModel):
    name: Name | None = None
    description: str | None = None
    provider: (
        Annotated[
            str,
            StringConstraints(
                strip_whitespace=True,
                min_length=1,
                max_length=50,
            ),
        ]
        | None
    ) = None
    assistant_id: int | None = Field(default=None, strict=True, gt=0)
    model_identifier: (
        Annotated[
            str,
            StringConstraints(
                strip_whitespace=True,
                min_length=1,
                max_length=200,
            ),
        ]
        | None
    ) = None

    @field_validator("name")
    @classmethod
    def reject_null_name(cls, value: str | None) -> str:
        if value is None:
            raise ValueError("Ad null olamaz.")

        return value


class BenchmarkCreate(BaseModel):
    name: Name
    description: str | None = None


class BenchmarkUpdate(BaseModel):
    name: Name | None = None
    description: str | None = None

    @field_validator("name")
    @classmethod
    def reject_null_name(cls, value: str | None) -> str:
        if value is None:
            raise ValueError("Ad null olamaz.")

        return value


class ModelResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    description: str | None = None
    provider: str | None = None
    assistant_id: int | None = None
    model_identifier: str | None = None


class BenchmarkResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    description: str | None = None


class RunCreate(BaseModel):
    model_id: int = Field(gt=0, strict=True)
    benchmark_id: int = Field(gt=0, strict=True)
    generation_method: Literal["free-text-v1", "grammar-choice-v1"] | None = None


class RunResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    model_id: int
    benchmark_id: int
    status: str
    generation_method: str
    started_at: datetime | None = None
    finished_at: datetime | None = None


class RunProgressResponse(RunResponse):
    total_questions: int
    answered_questions: int


class RunResultsResponse(BaseModel):
    run_id: int
    total: int
    correct: int
    wrong: int
    invalid: int
    accuracy: float
    invalid_rate: float
    strict_format_valid: int
    strict_format_valid_rate: float
    confidence_interval: tuple[float, float] | None
    confidence_interval_note: str | None = None


class ComparedRunResponse(RunResultsResponse):
    model_id: int
    model_settings: dict[str, str | int | float | bool] = Field(default_factory=dict)


class RunResourceResponse(BaseModel):
    run_id: int
    recorded_answers: int
    latency_measured_answers: int
    token_reported_answers: int
    finish_reason_recorded_answers: int
    truncated_answers: int
    truncated_rate: float
    run_duration_seconds: float | None
    mean_latency_seconds: float | None
    prompt_tokens: int | None
    completion_tokens: int | None
    total_tokens: int | None


class RunComparisonResponse(BaseModel):
    first: ComparedRunResponse
    second: ComparedRunResponse
    settings: dict[str, str | int | float | bool]
    comparison_notes: list[str] = Field(default_factory=list)
    accuracy_difference: float
    difference_confidence_interval: tuple[float, float]
    paired_group_count: int
    difference_direction: Literal["second_minus_first"]
    difference_method: Literal["paired-grouped-bootstrap-v1"]


app = FastAPI(title="Terazi API")

BASE_DIR = Path(__file__).resolve().parent

app.mount(
    "/static",
    StaticFiles(directory=BASE_DIR / "static"),
    name="static",
)


@app.get("/", include_in_schema=False)
def show_panel():
    return FileResponse(BASE_DIR / "static" / "index.html")


@app.get("/health")
def health_check():
    return {"status": "ok"}


@app.get("/final-report")
def get_final_report(
    db: Annotated[Session, Depends(get_db)],
):
    return build_final_report(db, BASE_DIR)


@app.get("/models", response_model=list[ModelResponse])
def list_models(
    db: Annotated[Session, Depends(get_db)],
) -> Sequence[Model]:
    statement = select(Model).order_by(Model.id)
    return db.scalars(statement).all()


@app.post("/models", status_code=201, response_model=ModelResponse)
def create_model(
    model: ModelCreate,
    db: Annotated[Session, Depends(get_db)],
) -> Model:
    new_model = Model(
        name=model.name,
        description=model.description,
        provider=model.provider,
        assistant_id=model.assistant_id,
        model_identifier=model.model_identifier,
    )

    db.add(new_model)
    db.commit()
    db.refresh(new_model)
    logger.info("Model oluşturuldu: id=%s", new_model.id)

    return new_model


@app.get("/models/{model_id}", response_model=ModelResponse)
def get_model(
    model_id: int,
    db: Annotated[Session, Depends(get_db)],
) -> Model:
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
    db: Annotated[Session, Depends(get_db)],
) -> Model:
    model = db.get(Model, model_id)

    if model is None:
        raise HTTPException(status_code=404, detail="Model bulunamadı")

    changes = update.model_dump(exclude_unset=True)

    for field, value in changes.items():
        setattr(model, field, value)

    db.commit()
    db.refresh(model)

    return model


@app.delete("/models/{model_id}", status_code=204)
def delete_model(
    model_id: int,
    db: Annotated[Session, Depends(get_db)],
) -> None:
    model = db.get(Model, model_id)

    if model is None:
        raise HTTPException(
            status_code=404,
            detail="Model bulunamadı",
        )

    try:
        db.delete(model)
        db.commit()
    except IntegrityError as exc:
        db.rollback()

        if getattr(exc.orig, "sqlstate", None) == "23503":
            logger.warning(
                "İlişkili kayıtlar nedeniyle model silinemedi: id=%s",
                model_id,
            )
            raise HTTPException(
                status_code=409,
                detail="Model ilişkili kayıtları bulunduğu için silinemez",
            ) from exc

        raise


@app.post(
    "/benchmarks",
    status_code=201,
    response_model=BenchmarkResponse,
)
def create_benchmark(
    benchmark: BenchmarkCreate,
    db: Annotated[Session, Depends(get_db)],
) -> Benchmark:
    new_benchmark = Benchmark(
        name=benchmark.name,
        description=benchmark.description,
    )

    db.add(new_benchmark)
    db.commit()
    db.refresh(new_benchmark)

    return new_benchmark


@app.get("/benchmarks", response_model=list[BenchmarkResponse])
def list_benchmarks(
    db: Annotated[Session, Depends(get_db)],
) -> Sequence[Benchmark]:
    statement = select(Benchmark).order_by(Benchmark.id)
    return db.scalars(statement).all()


@app.get(
    "/benchmarks/{benchmark_id}",
    response_model=BenchmarkResponse,
)
def get_benchmark(
    benchmark_id: int,
    db: Annotated[Session, Depends(get_db)],
) -> Benchmark:
    benchmark = db.get(Benchmark, benchmark_id)

    if benchmark is None:
        raise HTTPException(
            status_code=404,
            detail="Kıyaslama seti bulunamadı",
        )

    return benchmark


@app.patch(
    "/benchmarks/{benchmark_id}",
    response_model=BenchmarkResponse,
)
def update_benchmark(
    benchmark_id: int,
    update: BenchmarkUpdate,
    db: Annotated[Session, Depends(get_db)],
) -> Benchmark:
    benchmark = db.get(Benchmark, benchmark_id)

    if benchmark is None:
        raise HTTPException(
            status_code=404,
            detail="Kıyaslama seti bulunamadı",
        )

    changes = update.model_dump(exclude_unset=True)

    for field, value in changes.items():
        setattr(benchmark, field, value)

    db.commit()
    db.refresh(benchmark)

    return benchmark


@app.delete("/benchmarks/{benchmark_id}", status_code=204)
def delete_benchmark(
    benchmark_id: int,
    db: Annotated[Session, Depends(get_db)],
) -> None:
    benchmark = db.get(Benchmark, benchmark_id)

    if benchmark is None:
        raise HTTPException(
            status_code=404,
            detail="Kıyaslama seti bulunamadı",
        )

    try:
        db.delete(benchmark)
        db.commit()
    except IntegrityError as exc:
        db.rollback()

        if getattr(exc.orig, "sqlstate", None) == "23503":
            logger.warning(
                "İlişkili kayıtlar nedeniyle kıyaslama seti silinemedi: id=%s",
                benchmark_id,
            )
            raise HTTPException(
                status_code=409,
                detail="Kıyaslama seti ilişkili kayıtları bulunduğu için silinemez",
            ) from exc

        raise


@app.post("/runs", status_code=201, response_model=RunResponse)
def create_run(
    request: RunCreate,
    db: Annotated[Session, Depends(get_db)],
):
    model = db.get(Model, request.model_id)

    if model is None:
        raise HTTPException(
            status_code=404,
            detail="Model bulunamadı.",
        )

    benchmark = db.get(Benchmark, request.benchmark_id)

    if benchmark is None:
        raise HTTPException(
            status_code=404,
            detail="Kıyaslama seti bulunamadı.",
        )

    run = Run(
        model_id=model.id,
        benchmark_id=benchmark.id,
    )

    if request.generation_method is not None:
        if (
            request.generation_method == "grammar-choice-v1"
            and model.provider != "llama_cpp"
        ):
            raise HTTPException(
                status_code=422,
                detail="Bu sağlayıcı gramerli üretimi desteklemiyor.",
            )

        try:
            settings = get_default_run_settings(db, run)
            settings["generation_method"] = request.generation_method
            run.settings = settings
            validate_run_configuration(db, run)
            bind_run_snapshot(db, run)
        except ValueError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc

    db.add(run)
    db.commit()
    db.refresh(run)

    return run


@app.post(
    "/runs/{run_id}/enqueue",
    status_code=202,
    response_model=RunResponse,
)
def enqueue_run(
    run_id: int,
    db: Annotated[Session, Depends(get_db)],
):
    run = db.get(Run, run_id, with_for_update=True)

    if run is None:
        raise HTTPException(
            status_code=404,
            detail="Koşu bulunamadı.",
        )

    if run.status != "pending":
        raise HTTPException(
            status_code=409,
            detail="Yalnızca bekleyen koşu kuyruğa alınabilir.",
        )
    try:
        validate_run_configuration(db, run)
    except ValueError as exc:
        raise HTTPException(
            status_code=409,
            detail=str(exc),
        ) from exc

    run.status = "queued"
    db.commit()
    db.refresh(run)

    return run


@app.get("/runs", response_model=list[RunResponse])
def list_runs(
    db: Annotated[Session, Depends(get_db)],
):
    statement = select(Run).order_by(Run.id.desc())
    return db.scalars(statement).all()


@app.get("/runs/{run_id}", response_model=RunResponse)
def get_run(
    run_id: int,
    db: Annotated[Session, Depends(get_db)],
):
    run = db.get(Run, run_id)

    if run is None:
        raise HTTPException(
            status_code=404,
            detail="Koşu bulunamadı.",
        )

    return run


@app.get(
    "/runs/{run_id}/progress",
    response_model=RunProgressResponse,
)
def get_run_progress(
    run_id: int,
    db: Annotated[Session, Depends(get_db)],
):
    run = db.get(Run, run_id)

    if run is None:
        raise HTTPException(
            status_code=404,
            detail="Koşu bulunamadı.",
        )

    total = db.scalar(
        select(func.count())
        .select_from(Question)
        .where(Question.benchmark_id == run.benchmark_id)
    )

    answered = db.scalar(
        select(func.count()).select_from(Answer).where(Answer.run_id == run.id)
    )

    return RunProgressResponse(
        id=run.id,
        model_id=run.model_id,
        benchmark_id=run.benchmark_id,
        status=run.status,
        generation_method=run.generation_method,
        total_questions=total,
        answered_questions=answered,
    )


@app.post(
    "/runs/{run_id}/retry",
    status_code=202,
    response_model=RunResponse,
)
def retry_run(
    run_id: int,
    db: Annotated[Session, Depends(get_db)],
):
    run = db.get(Run, run_id, with_for_update=True)

    if run is None:
        raise HTTPException(
            status_code=404,
            detail="Koşu bulunamadı.",
        )

    if run.status != "failed":
        raise HTTPException(
            status_code=409,
            detail="Yalnızca başarısız koşu yeniden kuyruğa alınabilir.",
        )

    blocked_execution = db.scalar(
        select(QuestionExecution.id)
        .where(
            QuestionExecution.run_id == run.id,
            QuestionExecution.status.in_(["processing", "uncertain"]),
        )
        .limit(1)
    )

    if blocked_execution is not None:
        raise HTTPException(
            status_code=409,
            detail="Koşuda incelenmesi gereken soru işlemleri var.",
        )
    try:
        validate_run_configuration(db, run)
    except ValueError as exc:
        raise HTTPException(
            status_code=409,
            detail=str(exc),
        ) from exc

    run.status = "queued"
    db.commit()
    db.refresh(run)

    return run


@app.get(
    "/runs/{run_id}/results",
    response_model=RunResultsResponse,
)
def get_run_results_endpoint(
    run_id: int,
    db: Annotated[Session, Depends(get_db)],
):
    run = db.get(Run, run_id)

    if run is None:
        raise HTTPException(
            status_code=404,
            detail="Koşu bulunamadı.",
        )

    try:
        summary = summarize_run(db, run_id)

        if run.settings is None:
            interval = None
            note = (
                "Koşunun yöntem ayarları kayıtlı olmadığı için "
                "güven aralığı hesaplanmadı."
            )
        else:
            interval = get_run_confidence_interval(db, run_id)
            note = None

    except ValueError as exc:
        raise HTTPException(
            status_code=409,
            detail=str(exc),
        ) from exc

    return {
        "run_id": run_id,
        **summary,
        "confidence_interval": interval,
        "confidence_interval_note": note,
    }


@app.get("/runs/{run_id}/resources", response_model=RunResourceResponse)
def get_run_resources_endpoint(
    run_id: int,
    db: Annotated[Session, Depends(get_db)],
):
    try:
        return get_run_resource_usage(db, run_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.get(
    "/runs/{first_run_id}/compare/{second_run_id}",
    response_model=RunComparisonResponse,
)
def compare_runs_endpoint(
    first_run_id: int,
    second_run_id: int,
    db: Annotated[Session, Depends(get_db)],
):
    if db.get(Run, first_run_id) is None or db.get(Run, second_run_id) is None:
        raise HTTPException(
            status_code=404,
            detail="Karşılaştırılacak koşulardan biri bulunamadı.",
        )

    try:
        return compare_runs(db, first_run_id, second_run_id)
    except ValueError as exc:
        raise HTTPException(
            status_code=409,
            detail=str(exc),
        ) from exc
