
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session
from sqlalchemy import delete


from app.db.database import get_db
from app.models.project import Project
from app.schemas.project import (
    ProjectCreate,
    ProjectResponse,
    ProjectUpdate,
)
from app.models.assessment_report import AssessmentReport

from app.models.external_connection import (
    ExternalConnection,
)

from app.models.external_execution import (
    ExternalExecution,
    ExternalExecutionResult,
)

from app.models.external_rag import (
    ExternalRAGRun,
    ExternalRAGTraceRecord,
)


router = APIRouter(
    prefix="/api/projects",
    tags=["Projects"],
)


@router.post(
    "/",
    response_model=ProjectResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_project(
    project_data: ProjectCreate,
    db: Session = Depends(get_db),
):
    project = Project(**project_data.model_dump())

    db.add(project)
    db.commit()
    db.refresh(project)

    return project


@router.get("/", response_model=list[ProjectResponse])
def list_projects(db: Session = Depends(get_db)):
    statement = select(Project).order_by(Project.id.desc())
    return db.scalars(statement).all()


@router.get("/{project_id}", response_model=ProjectResponse)
def get_project(
    project_id: int,
    db: Session = Depends(get_db),
):
    project = db.get(Project, project_id)

    if project is None:
        raise HTTPException(
            status_code=404,
            detail="Project not found",
        )

    return project


@router.patch("/{project_id}", response_model=ProjectResponse)
def update_project(
    project_id: int,
    project_data: ProjectUpdate,
    db: Session = Depends(get_db),
):
    project = db.get(Project, project_id)

    if project is None:
        raise HTTPException(
            status_code=404,
            detail="Project not found",
        )

    updates = project_data.model_dump(exclude_unset=True)

    if "name" in updates and updates["name"] is None:
        raise HTTPException(
            status_code=422,
            detail="Project name cannot be null",
        )

    for field, value in updates.items():
        setattr(project, field, value)

    db.commit()
    db.refresh(project)

    return project


@router.delete(
    "/{project_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_project(
    project_id: int,
    db: Session = Depends(get_db),
):

    project = db.get(Project, project_id)

    if project is None:
        raise HTTPException(
            status_code=404,
            detail="Project not found",
        )

    active_execution = db.scalar(
        select(ExternalExecution.id)
        .where(
            ExternalExecution.project_id == project_id,
            ExternalExecution.status.in_(
                ["pending", "running"]
            ),
        )
        .limit(1)
    )

    if active_execution is not None:
        raise HTTPException(
            status_code=409,
            detail="Project has an active external execution",
        )

    execution_ids = select(
        ExternalExecution.id
    ).where(
        ExternalExecution.project_id == project_id
    )

    external_run_ids = select(
        ExternalRAGRun.id
    ).where(
        ExternalRAGRun.project_id == project_id
    )

    try:
        db.execute(
            delete(AssessmentReport).where(
                AssessmentReport.project_id == project_id
            )
        )

        db.execute(
            delete(ExternalExecutionResult).where(
                ExternalExecutionResult.execution_id.in_(
                    execution_ids
                )
            )
        )

        db.execute(
            delete(ExternalExecution).where(
                ExternalExecution.project_id == project_id
            )
        )

        db.execute(
            delete(ExternalConnection).where(
                ExternalConnection.project_id == project_id
            )
        )

        db.execute(
            delete(ExternalRAGTraceRecord).where(
                ExternalRAGTraceRecord.run_id.in_(
                    external_run_ids
                )
            )
        )

        db.execute(
            delete(ExternalRAGRun).where(
                ExternalRAGRun.project_id == project_id
            )
        )

        db.delete(project)
        db.commit()

    except Exception:
        db.rollback()
        raise

    return None