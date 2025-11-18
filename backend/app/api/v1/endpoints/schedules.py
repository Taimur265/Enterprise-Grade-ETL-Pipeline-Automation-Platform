"""
Schedule management endpoints.
"""
from typing import Any, List, Optional
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.db.session import get_db
from app.db.models.schedule import Schedule, ScheduleHistory
from app.api.deps import get_current_user
from app.db.models.user import User
from pydantic import BaseModel
from datetime import datetime

router = APIRouter()


class ScheduleCreate(BaseModel):
    pipeline_id: UUID
    name: str
    trigger_type: str
    trigger_config: Optional[dict] = None
    cron_expression: Optional[str] = None
    timezone: str = "UTC"
    is_active: bool = True
    max_concurrent_runs: int = 1
    priority: int = 5


class ScheduleResponse(BaseModel):
    id: UUID
    pipeline_id: UUID
    name: str
    trigger_type: str
    cron_expression: Optional[str]
    timezone: str
    is_active: bool
    next_run_at: Optional[datetime]
    last_run_at: Optional[datetime]
    created_at: datetime

    class Config:
        from_attributes = True


@router.get("", response_model=List[ScheduleResponse])
async def list_schedules(
    pipeline_id: Optional[UUID] = None,
    is_active: Optional[bool] = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
) -> Any:
    """List all schedules."""
    query = select(Schedule)
    if pipeline_id:
        query = query.where(Schedule.pipeline_id == pipeline_id)
    if is_active is not None:
        query = query.where(Schedule.is_active == is_active)
    result = await db.execute(query)
    return result.scalars().all()


@router.post("", response_model=ScheduleResponse, status_code=status.HTTP_201_CREATED)
async def create_schedule(
    schedule_in: ScheduleCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
) -> Any:
    """Create a new schedule."""
    # Calculate next run time for cron schedules
    next_run_at = None
    if schedule_in.cron_expression:
        from croniter import croniter
        cron = croniter(schedule_in.cron_expression, datetime.utcnow())
        next_run_at = cron.get_next(datetime)

    schedule = Schedule(
        pipeline_id=schedule_in.pipeline_id,
        name=schedule_in.name,
        trigger_type=schedule_in.trigger_type,
        trigger_config=schedule_in.trigger_config or {},
        cron_expression=schedule_in.cron_expression,
        timezone=schedule_in.timezone,
        is_active=schedule_in.is_active,
        max_concurrent_runs=schedule_in.max_concurrent_runs,
        priority=schedule_in.priority,
        next_run_at=next_run_at
    )
    db.add(schedule)
    await db.commit()
    await db.refresh(schedule)
    return schedule


@router.get("/{schedule_id}", response_model=ScheduleResponse)
async def get_schedule(
    schedule_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
) -> Any:
    """Get schedule by ID."""
    result = await db.execute(select(Schedule).where(Schedule.id == schedule_id))
    schedule = result.scalar_one_or_none()
    if not schedule:
        raise HTTPException(status_code=404, detail="Schedule not found")
    return schedule


@router.put("/{schedule_id}/toggle")
async def toggle_schedule(
    schedule_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
) -> Any:
    """Toggle schedule active status."""
    result = await db.execute(select(Schedule).where(Schedule.id == schedule_id))
    schedule = result.scalar_one_or_none()
    if not schedule:
        raise HTTPException(status_code=404, detail="Schedule not found")

    schedule.is_active = not schedule.is_active
    await db.commit()

    return {"id": str(schedule.id), "is_active": schedule.is_active}


@router.delete("/{schedule_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_schedule(
    schedule_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
) -> None:
    """Delete schedule."""
    result = await db.execute(select(Schedule).where(Schedule.id == schedule_id))
    schedule = result.scalar_one_or_none()
    if not schedule:
        raise HTTPException(status_code=404, detail="Schedule not found")
    await db.delete(schedule)
    await db.commit()


@router.get("/{schedule_id}/history")
async def get_schedule_history(
    schedule_id: UUID,
    limit: int = Query(50, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
) -> Any:
    """Get schedule execution history."""
    result = await db.execute(
        select(ScheduleHistory)
        .where(ScheduleHistory.schedule_id == schedule_id)
        .order_by(ScheduleHistory.scheduled_time.desc())
        .limit(limit)
    )
    return result.scalars().all()
