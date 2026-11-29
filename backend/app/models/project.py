
from datetime import datetime, timezone

from sqlalchemy import DateTime, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.database import Base
from sqlalchemy.orm import Mapped, mapped_column, relationship

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from app.models.dataset import EvaluationDataset

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from app.models.document import Document

def utc_now():
    return datetime.now(timezone.utc)


class Project(Base):
    __tablename__ = "projects"

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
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

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        onupdate=utc_now,
        nullable=False,
    )

    datasets: Mapped[list["EvaluationDataset"]] = relationship(
    "EvaluationDataset",
    cascade="all, delete-orphan",
    passive_deletes=False,
    )
    
    documents: Mapped[list["Document"]] = relationship(
    "Document",
    back_populates="project",
    cascade="all, delete-orphan",
    )

