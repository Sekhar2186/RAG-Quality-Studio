
from datetime import datetime, timezone

from sqlalchemy import (
    DateTime,
    ForeignKey,
    Integer,
    JSON,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.database import Base


def utc_now():
    return datetime.now(timezone.utc)


class RelevanceLabel(Base):
    __tablename__ = "relevance_labels"

    __table_args__ = (
        UniqueConstraint(
            "example_id",
            name="uq_relevance_example",
        ),
    )

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
    )

    example_id: Mapped[int] = mapped_column(
        ForeignKey("evaluation_examples.id"),
        nullable=False,
        index=True,
    )

    project_id: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    relevant_chunk_ids: Mapped[list] = mapped_column(
        JSON,
        nullable=False,
    )

    # The full set of chunks reviewed when labels
    # were saved. Used to detect corpus changes.
    reviewed_chunk_ids: Mapped[list] = mapped_column(
        JSON,
        nullable=False,
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        onupdate=utc_now,
        nullable=False,
    )
