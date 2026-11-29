
from datetime import datetime, timezone

from sqlalchemy import (
    DateTime,
    Float,
    ForeignKey,
    Integer,
    JSON,
    String,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.database import Base


def utc_now():
    return datetime.now(timezone.utc)


class LiveEvaluationRun(Base):
    __tablename__ = "live_evaluation_runs"

    id: Mapped[int] = mapped_column(
        Integer, primary_key=True
    )

    dataset_id: Mapped[int] = mapped_column(
        ForeignKey("evaluation_datasets.id"),
        nullable=False,
        index=True,
    )

    project_id: Mapped[int] = mapped_column(
        Integer, nullable=False
    )

    k: Mapped[int] = mapped_column(
        Integer, nullable=False
    )

    model: Mapped[str] = mapped_column(
        String(100), nullable=False
    )

    example_count: Mapped[int] = mapped_column(
        Integer, nullable=False
    )

    summary: Mapped[dict] = mapped_column(
        JSON, nullable=False
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        nullable=False,
    )

    results: Mapped[list["LiveEvaluationResult"]] = relationship(
        "LiveEvaluationResult",
        cascade="all, delete-orphan",
        order_by="LiveEvaluationResult.id",
    )


class LiveEvaluationResult(Base):
    __tablename__ = "live_evaluation_results"

    id: Mapped[int] = mapped_column(
        Integer, primary_key=True
    )

    run_id: Mapped[int] = mapped_column(
        ForeignKey("live_evaluation_runs.id"),
        nullable=False,
        index=True,
    )

    example_id: Mapped[int] = mapped_column(
        ForeignKey("evaluation_examples.id"),
        nullable=False,
    )

    question: Mapped[str] = mapped_column(
        String(2000), nullable=False
    )

    reference_answer: Mapped[str] = mapped_column(
        String, nullable=False
    )

    generated_answer: Mapped[str] = mapped_column(
        String, nullable=False
    )

    retrieved_contexts: Mapped[list] = mapped_column(
        JSON, nullable=False
    )

    citation_ids: Mapped[list] = mapped_column(
        JSON, nullable=False
    )

    relevant_context_ids: Mapped[list] = mapped_column(
        JSON, nullable=False
    )

    precision_at_k: Mapped[float | None] = mapped_column(
        Float, nullable=True
    )

    recall_at_k: Mapped[float | None] = mapped_column(
        Float, nullable=True
    )

    reciprocal_rank: Mapped[float | None] = mapped_column(
        Float, nullable=True
    )

    exact_match: Mapped[float] = mapped_column(
        Float, nullable=False
    )

    citation_validity: Mapped[float | None] = mapped_column(
        Float, nullable=True
    )

    generation_time_seconds: Mapped[float] = mapped_column(
        Float, nullable=False
    )

    # New advanced evaluation fields.
    # Nullable to preserve historical runs.

    semantic_similarity: Mapped[float | None] = mapped_column(
        Float, nullable=True
    )

    faithfulness_score: Mapped[float | None] = mapped_column(
        Float, nullable=True
    )

    supported_claims: Mapped[int | None] = mapped_column(
        Integer, nullable=True
    )

    contradicted_claims: Mapped[int | None] = mapped_column(
        Integer, nullable=True
    )

    unverifiable_claims: Mapped[int | None] = mapped_column(
        Integer, nullable=True
    )

    faithfulness_claims: Mapped[list | None] = mapped_column(
        JSON, nullable=True
    )

    diagnosis: Mapped[dict | None] = mapped_column(
        JSON, nullable=True
    )
