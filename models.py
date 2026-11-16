from datetime import datetime

from sqlalchemy import (
    JSON,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from database import Base


class Model(Base):
    __tablename__ = "models"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    provider: Mapped[str | None] = mapped_column(
        String(50),
        nullable=True,
    )
    assistant_id: Mapped[int | None] = mapped_column(
        nullable=True,
    )
    model_identifier: Mapped[str | None] = mapped_column(
        String(200),
        nullable=True,
    )


class Benchmark(Base):
    __tablename__ = "benchmarks"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)


class Question(Base):
    __tablename__ = "questions"

    __table_args__ = (
        UniqueConstraint(
            "benchmark_id",
            "source_id",
            name="uq_questions_benchmark_source",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)

    benchmark_id: Mapped[int] = mapped_column(
        ForeignKey("benchmarks.id"),
        nullable=False,
        index=True,
    )

    question_text: Mapped[str] = mapped_column(Text, nullable=False)
    expected_answer: Mapped[str] = mapped_column(Text, nullable=False)

    passage: Mapped[str | None] = mapped_column(Text, nullable=True)

    choices: Mapped[list[str] | None] = mapped_column(
        JSON,
        nullable=True,
    )

    source_id: Mapped[str | None] = mapped_column(
        String(200),
        nullable=True,
    )

    task_type: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="reading",
        server_default="reading",
    )
    source_data: Mapped[dict[str, object] | None] = mapped_column(
        JSON,
        nullable=True,
    )


class Run(Base):
    __tablename__ = "runs"

    id: Mapped[int] = mapped_column(primary_key=True)

    model_id: Mapped[int] = mapped_column(
        ForeignKey("models.id"),
        nullable=False,
        index=True,
    )
    benchmark_id: Mapped[int] = mapped_column(
        ForeignKey("benchmarks.id"),
        nullable=False,
        index=True,
    )
    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="pending",
    )
    error_message: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )
    settings: Mapped[dict[str, str | int] | None] = mapped_column(
        JSON,
        nullable=True,
    )

    started_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    finished_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    @property
    def generation_method(self) -> str:
        return (self.settings or {}).get("generation_method", "free-text-v1")


class Answer(Base):
    __tablename__ = "answers"

    __table_args__ = (
        UniqueConstraint(
            "run_id",
            "question_id",
            name="uq_answers_run_question",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)

    run_id: Mapped[int] = mapped_column(
        ForeignKey("runs.id"),
        nullable=False,
        index=True,
    )
    question_id: Mapped[int] = mapped_column(
        ForeignKey("questions.id"),
        nullable=False,
        index=True,
    )
    response_text: Mapped[str] = mapped_column(Text, nullable=False)
    latency_seconds: Mapped[float | None] = mapped_column(Float, nullable=True)
    usage: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    finish_reason: Mapped[str | None] = mapped_column(String(32), nullable=True)


class Score(Base):
    __tablename__ = "scores"

    __table_args__ = (
        UniqueConstraint(
            "answer_id",
            "metric_name",
            name="uq_scores_answer_metric",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)

    answer_id: Mapped[int] = mapped_column(
        ForeignKey("answers.id"),
        nullable=False,
        index=True,
    )
    metric_name: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )
    value: Mapped[float] = mapped_column(Float, nullable=False)


class QuestionExecution(Base):
    __tablename__ = "question_executions"

    __table_args__ = (
        UniqueConstraint(
            "run_id",
            "question_id",
            name="uq_question_executions_run_question",
        ),
        CheckConstraint(
            "status IN ('processing', 'completed', 'uncertain')",
            name="ck_question_executions_status",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)

    run_id: Mapped[int] = mapped_column(
        ForeignKey("runs.id"),
        nullable=False,
    )
    question_id: Mapped[int] = mapped_column(
        ForeignKey("questions.id"),
        nullable=False,
    )
    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
    )
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
    finished_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
