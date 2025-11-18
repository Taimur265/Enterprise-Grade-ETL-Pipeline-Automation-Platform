"""
Execution management endpoints.
"""
from typing import Any, List, Optional
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from sqlalchemy.orm import selectinload

from app.db.session import get_db
from app.db.models.execution import PipelineExecution, StepExecution, ExecutionLog, ExecutionArtifact
from app.schemas.execution import (
    ExecutionResponse, ExecutionDetailResponse, ExecutionListResponse,
    StepExecutionResponse, ExecutionLogResponse, ExecutionArtifactResponse
)
from app.api.deps import get_current_user
from app.db.models.user import User

router = APIRouter()


@router.get("", response_model=ExecutionListResponse)
async def list_executions(
    pipeline_id: Optional[UUID] = None,
    status: Optional[str] = None,
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
) -> Any:
    """List pipeline executions."""
    query = select(PipelineExecution)

    if pipeline_id:
        query = query.where(PipelineExecution.pipeline_id == pipeline_id)
    if status:
        query = query.where(PipelineExecution.status == status)

    # Get total
    count_query = select(func.count()).select_from(query.subquery())
    total = await db.scalar(count_query)

    # Get results
    query = query.offset(skip).limit(limit).order_by(PipelineExecution.created_at.desc())
    result = await db.execute(query)
    executions = result.scalars().all()

    return {
        "items": executions,
        "total": total,
        "skip": skip,
        "limit": limit
    }


@router.get("/{execution_id}", response_model=ExecutionDetailResponse)
async def get_execution(
    execution_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
) -> Any:
    """Get execution details."""
    result = await db.execute(
        select(PipelineExecution)
        .where(PipelineExecution.id == execution_id)
        .options(selectinload(PipelineExecution.step_executions))
    )
    execution = result.scalar_one_or_none()

    if not execution:
        raise HTTPException(status_code=404, detail="Execution not found")

    return execution


@router.post("/{execution_id}/cancel")
async def cancel_execution(
    execution_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
) -> Any:
    """Cancel a running execution."""
    result = await db.execute(
        select(PipelineExecution).where(PipelineExecution.id == execution_id)
    )
    execution = result.scalar_one_or_none()

    if not execution:
        raise HTTPException(status_code=404, detail="Execution not found")

    if execution.status not in ["pending", "queued", "running"]:
        raise HTTPException(
            status_code=400,
            detail=f"Cannot cancel execution in {execution.status} status"
        )

    execution.status = "cancelled"
    from datetime import datetime
    execution.completed_at = datetime.utcnow()
    await db.commit()

    return {"id": str(execution.id), "status": "cancelled"}


@router.post("/{execution_id}/retry")
async def retry_execution(
    execution_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
) -> Any:
    """Retry a failed execution."""
    result = await db.execute(
        select(PipelineExecution).where(PipelineExecution.id == execution_id)
    )
    execution = result.scalar_one_or_none()

    if not execution:
        raise HTTPException(status_code=404, detail="Execution not found")

    if execution.status not in ["failed", "cancelled", "timeout"]:
        raise HTTPException(
            status_code=400,
            detail=f"Cannot retry execution in {execution.status} status"
        )

    # Create new execution
    from datetime import datetime
    new_execution = PipelineExecution(
        pipeline_id=execution.pipeline_id,
        triggered_by=current_user.id,
        trigger_type="retry",
        parameters=execution.parameters,
        status="pending",
        queued_at=datetime.utcnow(),
        parent_execution_id=execution.id,
        retry_count=execution.retry_count + 1
    )

    db.add(new_execution)
    await db.commit()
    await db.refresh(new_execution)

    return {
        "id": str(new_execution.id),
        "status": "pending",
        "message": "Retry execution queued"
    }


@router.get("/{execution_id}/logs", response_model=List[ExecutionLogResponse])
async def get_execution_logs(
    execution_id: UUID,
    level: Optional[str] = None,
    step_id: Optional[UUID] = None,
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
) -> Any:
    """Get execution logs."""
    query = select(ExecutionLog).where(ExecutionLog.execution_id == execution_id)

    if level:
        query = query.where(ExecutionLog.level == level)
    if step_id:
        query = query.where(ExecutionLog.step_id == step_id)

    query = query.offset(skip).limit(limit).order_by(ExecutionLog.timestamp)
    result = await db.execute(query)

    return result.scalars().all()


@router.get("/{execution_id}/steps", response_model=List[StepExecutionResponse])
async def get_step_executions(
    execution_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
) -> Any:
    """Get step executions for a pipeline run."""
    result = await db.execute(
        select(StepExecution)
        .where(StepExecution.pipeline_execution_id == execution_id)
        .order_by(StepExecution.created_at)
    )
    return result.scalars().all()


@router.get("/{execution_id}/artifacts", response_model=List[ExecutionArtifactResponse])
async def get_execution_artifacts(
    execution_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
) -> Any:
    """Get execution artifacts."""
    result = await db.execute(
        select(ExecutionArtifact)
        .where(ExecutionArtifact.execution_id == execution_id)
        .order_by(ExecutionArtifact.created_at)
    )
    return result.scalars().all()
