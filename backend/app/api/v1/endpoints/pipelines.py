"""
Pipeline management endpoints.
"""
from typing import Any, List, Optional
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from sqlalchemy.orm import selectinload

from app.db.session import get_db
from app.db.models.pipeline import Pipeline, PipelineStep, PipelineVersion
from app.schemas.pipeline import (
    PipelineCreate, PipelineUpdate, PipelineResponse,
    PipelineStepCreate, PipelineStepResponse,
    PipelineListResponse, PipelineDetailResponse
)
from app.api.deps import get_current_user
from app.db.models.user import User

router = APIRouter()


@router.get("", response_model=PipelineListResponse)
async def list_pipelines(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    status: Optional[str] = None,
    search: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
) -> Any:
    """
    List all pipelines with pagination and filtering.
    """
    query = select(Pipeline).where(Pipeline.owner_id == current_user.id)

    if status:
        query = query.where(Pipeline.status == status)

    if search:
        query = query.where(
            Pipeline.name.ilike(f"%{search}%") |
            Pipeline.description.ilike(f"%{search}%")
        )

    # Get total count
    count_query = select(func.count()).select_from(query.subquery())
    total = await db.scalar(count_query)

    # Get paginated results
    query = query.offset(skip).limit(limit).order_by(Pipeline.updated_at.desc())
    result = await db.execute(query)
    pipelines = result.scalars().all()

    return {
        "items": pipelines,
        "total": total,
        "skip": skip,
        "limit": limit
    }


@router.post("", response_model=PipelineResponse, status_code=status.HTTP_201_CREATED)
async def create_pipeline(
    pipeline_in: PipelineCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
) -> Any:
    """
    Create a new pipeline.
    """
    pipeline = Pipeline(
        name=pipeline_in.name,
        description=pipeline_in.description,
        owner_id=current_user.id,
        config=pipeline_in.config or {},
        dag_definition=pipeline_in.dag_definition or {},
        timeout_seconds=pipeline_in.timeout_seconds,
        max_retries=pipeline_in.max_retries,
        tags=pipeline_in.tags or []
    )

    db.add(pipeline)
    await db.commit()
    await db.refresh(pipeline)

    return pipeline


@router.get("/{pipeline_id}", response_model=PipelineDetailResponse)
async def get_pipeline(
    pipeline_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
) -> Any:
    """
    Get pipeline by ID with full details.
    """
    result = await db.execute(
        select(Pipeline)
        .where(Pipeline.id == pipeline_id)
        .options(selectinload(Pipeline.steps))
    )
    pipeline = result.scalar_one_or_none()

    if not pipeline:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Pipeline not found"
        )

    if pipeline.owner_id != current_user.id and not current_user.is_superuser:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to access this pipeline"
        )

    return pipeline


@router.put("/{pipeline_id}", response_model=PipelineResponse)
async def update_pipeline(
    pipeline_id: UUID,
    pipeline_in: PipelineUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
) -> Any:
    """
    Update pipeline.
    """
    result = await db.execute(
        select(Pipeline).where(Pipeline.id == pipeline_id)
    )
    pipeline = result.scalar_one_or_none()

    if not pipeline:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Pipeline not found"
        )

    if pipeline.owner_id != current_user.id and not current_user.is_superuser:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to update this pipeline"
        )

    # Update fields
    update_data = pipeline_in.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(pipeline, field, value)

    # Increment version
    pipeline.version += 1

    await db.commit()
    await db.refresh(pipeline)

    return pipeline


@router.delete("/{pipeline_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_pipeline(
    pipeline_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
) -> None:
    """
    Delete pipeline.
    """
    result = await db.execute(
        select(Pipeline).where(Pipeline.id == pipeline_id)
    )
    pipeline = result.scalar_one_or_none()

    if not pipeline:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Pipeline not found"
        )

    if pipeline.owner_id != current_user.id and not current_user.is_superuser:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to delete this pipeline"
        )

    await db.delete(pipeline)
    await db.commit()


@router.post("/{pipeline_id}/steps", response_model=PipelineStepResponse)
async def add_pipeline_step(
    pipeline_id: UUID,
    step_in: PipelineStepCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
) -> Any:
    """
    Add a step to a pipeline.
    """
    result = await db.execute(
        select(Pipeline).where(Pipeline.id == pipeline_id)
    )
    pipeline = result.scalar_one_or_none()

    if not pipeline:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Pipeline not found"
        )

    if pipeline.owner_id != current_user.id and not current_user.is_superuser:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to modify this pipeline"
        )

    step = PipelineStep(
        pipeline_id=pipeline_id,
        name=step_in.name,
        description=step_in.description,
        step_type=step_in.step_type,
        step_order=step_in.step_order,
        config=step_in.config or {},
        timeout_seconds=step_in.timeout_seconds,
        depends_on=step_in.depends_on or []
    )

    db.add(step)
    await db.commit()
    await db.refresh(step)

    return step


@router.post("/{pipeline_id}/clone", response_model=PipelineResponse)
async def clone_pipeline(
    pipeline_id: UUID,
    new_name: str = Query(..., min_length=1),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
) -> Any:
    """
    Clone an existing pipeline.
    """
    result = await db.execute(
        select(Pipeline)
        .where(Pipeline.id == pipeline_id)
        .options(selectinload(Pipeline.steps))
    )
    pipeline = result.scalar_one_or_none()

    if not pipeline:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Pipeline not found"
        )

    # Create clone
    cloned = Pipeline(
        name=new_name,
        description=f"Cloned from: {pipeline.name}",
        owner_id=current_user.id,
        config=pipeline.config,
        dag_definition=pipeline.dag_definition,
        timeout_seconds=pipeline.timeout_seconds,
        max_retries=pipeline.max_retries,
        tags=pipeline.tags,
        parent_id=pipeline.id
    )

    db.add(cloned)
    await db.flush()

    # Clone steps
    for step in pipeline.steps:
        cloned_step = PipelineStep(
            pipeline_id=cloned.id,
            name=step.name,
            description=step.description,
            step_type=step.step_type,
            step_order=step.step_order,
            config=step.config,
            timeout_seconds=step.timeout_seconds,
            depends_on=step.depends_on
        )
        db.add(cloned_step)

    await db.commit()
    await db.refresh(cloned)

    return cloned


@router.post("/{pipeline_id}/run")
async def run_pipeline(
    pipeline_id: UUID,
    parameters: Optional[dict] = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
) -> Any:
    """
    Trigger a pipeline execution.
    """
    result = await db.execute(
        select(Pipeline).where(Pipeline.id == pipeline_id)
    )
    pipeline = result.scalar_one_or_none()

    if not pipeline:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Pipeline not found"
        )

    if pipeline.status != "active":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Pipeline is not active"
        )

    # Create execution record
    from app.db.models.execution import PipelineExecution
    from datetime import datetime

    execution = PipelineExecution(
        pipeline_id=pipeline_id,
        triggered_by=current_user.id,
        trigger_type="manual",
        parameters=parameters or {},
        status="pending",
        queued_at=datetime.utcnow()
    )

    db.add(execution)
    await db.commit()
    await db.refresh(execution)

    # In production, this would trigger the actual pipeline execution
    # via Celery or similar task queue

    return {
        "execution_id": str(execution.id),
        "status": execution.status,
        "message": "Pipeline execution queued"
    }
