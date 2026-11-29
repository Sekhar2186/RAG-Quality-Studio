
from datetime import datetime, timezone

from sqlalchemy import (
    DateTime,
    Float,
    ForeignKey,
    Integer,
    JSON,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.database import Base
from sqlalchemy.orm import Mapped, mapped_column, relationship


def utc_now():
    return datetime.now(timezone.utc)


class EvaluationRun(Base):
    __tablename__ = "evaluation_runs"

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
    )

    dataset_id: Mapped[int] = mapped_column(
        ForeignKey("evaluation_datasets.id"),
        nullable=False,
        index=True,
    )

    k: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    example_count: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    summary: Mapped[dict] = mapped_column(
        JSON,
        nullable=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        nullable=False,
    )
    results: Mapped[list["EvaluationResult"]] = relationship(
        "EvaluationResult",
        cascade="all, delete-orphan",
    )



class EvaluationResult(Base):
    __tablename__ = "evaluation_results"

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
    )

    run_id: Mapped[int] = mapped_column(
        ForeignKey("evaluation_runs.id"),
        nullable=False,
        index=True,
    )

    example_id: Mapped[int] = mapped_column(
        ForeignKey("evaluation_examples.id"),
        nullable=False,
        index=True,
    )

    precision_at_k: Mapped[float | None] = mapped_column(
        Float,
        nullable=True,
    )

    recall_at_k: Mapped[float | None] = mapped_column(
        Float,
        nullable=True,
    )

    reciprocal_rank: Mapped[float | None] = mapped_column(
        Float,
        nullable=True,
    )

    exact_match: Mapped[float] = mapped_column(
        Float,
        nullable=False,
    )

    citation_validity: Mapped[float | None] = mapped_column(
        Float,
        nullable=True,
    )
