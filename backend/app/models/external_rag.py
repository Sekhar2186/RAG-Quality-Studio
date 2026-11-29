
from datetime import datetime, timezone

from sqlalchemy import (
    DateTime,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.database import Base


def utc_now():
    return datetime.now(timezone.utc)


class ExternalRAGRun(Base):
    __tablename__ = "external_rag_runs"

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
    )

    project_id: Mapped[int] = mapped_column(
        ForeignKey("projects.id"),
        nullable=False,
        index=True,
    )

    source_name: Mapped[str] = mapped_column(
        String(150),
        nullable=False,
    )

    source_type: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
    )

    trace_count: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    source_metadata: Mapped[dict] = mapped_column(
        JSON,
        nullable=False,
        default=dict,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        nullable=False,
    )

    traces: Mapped[list["ExternalRAGTraceRecord"]] = relationship(
        "ExternalRAGTraceRecord",
        back_populates="run",
        cascade="all, delete-orphan",
        order_by="ExternalRAGTraceRecord.id",
    )


class ExternalRAGTraceRecord(Base):
    __tablename__ = "external_rag_traces"

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
    )

    run_id: Mapped[int] = mapped_column(
        ForeignKey("external_rag_runs.id"),
        nullable=False,
        index=True,
    )

    question: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )

    generated_answer: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )

    reference_answer: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    retrieved_contexts: Mapped[list | None] = mapped_column(
        JSON,
        nullable=True,
    )

    citation_ids: Mapped[list | None] = mapped_column(
        JSON,
        nullable=True,
    )

    relevant_context_ids: Mapped[list | None] = mapped_column(
        JSON,
        nullable=True,
    )

    generation_time_seconds: Mapped[float | None] = mapped_column(
        nullable=True,
    )

    trace_metadata: Mapped[dict] = mapped_column(
        JSON,
        nullable=False,
        default=dict,
    )

    run: Mapped["ExternalRAGRun"] = relationship(
        "ExternalRAGRun",
        back_populates="traces",
    )
