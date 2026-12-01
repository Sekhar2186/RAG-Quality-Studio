
from datetime import datetime, timezone
from typing import TYPE_CHECKING

from sqlalchemy import (
    DateTime,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
    func,
    select,
)

from sqlalchemy.orm import (
    Mapped,
    mapped_column,
    relationship,
    column_property,
)

from app.db.database import Base

if TYPE_CHECKING:
    from app.models.evaluation import (
        EvaluationRun,
        EvaluationResult,
    )


def utc_now():
    return datetime.now(timezone.utc)


class EvaluationDataset(Base):
    __tablename__ = "evaluation_datasets"

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
    )

    project_id: Mapped[int] = mapped_column(
        ForeignKey("projects.id"),
        nullable=False,
        index=True,
    )

    name: Mapped[str] = mapped_column(
        String(150),
        nullable=False,
    )

    description: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        nullable=False,
    )

    examples: Mapped[list["EvaluationExample"]] = relationship(
        back_populates="dataset",
        cascade="all, delete-orphan",
    )

    evaluation_runs: Mapped[list["EvaluationRun"]] = relationship(
        "EvaluationRun",
        cascade="all, delete-orphan",
    )


class EvaluationExample(Base):
    __tablename__ = "evaluation_examples"

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
    )

    dataset_id: Mapped[int] = mapped_column(
        ForeignKey("evaluation_datasets.id"),
        nullable=False,
        index=True,
    )

    question: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )

    reference_answer: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )

    generated_answer: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )

    retrieved_contexts: Mapped[list] = mapped_column(
        JSON,
        nullable=False,
    )

    relevant_context_ids: Mapped[list] = mapped_column(
        JSON,
        nullable=False,
    )

    citation_ids: Mapped[list] = mapped_column(
        JSON,
        nullable=False,
    )

    dataset: Mapped["EvaluationDataset"] = relationship(
        back_populates="examples",
    )

    evaluation_results: Mapped[list["EvaluationResult"]] = relationship(
        "EvaluationResult",
        cascade="all, delete-orphan",
    )


EvaluationDataset.example_count = column_property(
    select(func.count(EvaluationExample.id))
    .where(
        EvaluationExample.dataset_id
        == EvaluationDataset.id
    )
    .correlate_except(EvaluationExample)
    .scalar_subquery()
)
