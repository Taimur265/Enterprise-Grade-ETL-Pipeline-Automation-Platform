"""
Monitoring and dashboard endpoints.
"""
from typing import Any, Optional
from datetime import datetime, timedelta
from uuid import UUID
from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, and_

from app.db.session import get_db
from app.db.models.execution import PipelineExecution, ExecutionMetric
from app.db.models.pipeline import Pipeline
from app.api.deps import get_current_user
from app.db.models.user import User

router = APIRouter()


@router.get("/dashboard/summary")
async def get_dashboard_summary(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
) -> Any:
    """Get dashboard summary metrics."""
    now = datetime.utcnow()
    last_24h = now - timedelta(hours=24)
    last_7d = now - timedelta(days=7)

    # Total pipelines
    total_pipelines = await db.scalar(
        select(func.count()).select_from(Pipeline).where(
            Pipeline.owner_id == current_user.id
        )
    )

    # Active pipelines
    active_pipelines = await db.scalar(
        select(func.count()).select_from(Pipeline).where(
            and_(
                Pipeline.owner_id == current_user.id,
                Pipeline.status == "active"
            )
        )
    )

    # Executions in last 24h
    executions_24h = await db.scalar(
        select(func.count()).select_from(PipelineExecution).where(
            PipelineExecution.created_at >= last_24h
        )
    )

    # Success rate in last 24h
    successful_24h = await db.scalar(
        select(func.count()).select_from(PipelineExecution).where(
            and_(
                PipelineExecution.created_at >= last_24h,
                PipelineExecution.status == "completed"
            )
        )
    )

    success_rate = (successful_24h / executions_24h * 100) if executions_24h > 0 else 0

    # Currently running
    running_count = await db.scalar(
        select(func.count()).select_from(PipelineExecution).where(
            PipelineExecution.status == "running"
        )
    )

    # Failed in last 24h
    failed_24h = await db.scalar(
        select(func.count()).select_from(PipelineExecution).where(
            and_(
                PipelineExecution.created_at >= last_24h,
                PipelineExecution.status == "failed"
            )
        )
    )

    return {
        "total_pipelines": total_pipelines,
        "active_pipelines": active_pipelines,
        "executions_24h": executions_24h,
        "success_rate": round(success_rate, 2),
        "running_count": running_count,
        "failed_24h": failed_24h,
        "timestamp": now.isoformat()
    }


@router.get("/dashboard/execution-history")
async def get_execution_history(
    days: int = Query(7, ge=1, le=30),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
) -> Any:
    """Get execution history for chart."""
    start_date = datetime.utcnow() - timedelta(days=days)

    # Get daily execution counts grouped by status
    result = await db.execute(
        select(
            func.date(PipelineExecution.created_at).label("date"),
            PipelineExecution.status,
            func.count().label("count")
        )
        .where(PipelineExecution.created_at >= start_date)
        .group_by(func.date(PipelineExecution.created_at), PipelineExecution.status)
        .order_by(func.date(PipelineExecution.created_at))
    )

    history = {}
    for row in result:
        date_str = row.date.isoformat() if hasattr(row.date, 'isoformat') else str(row.date)
        if date_str not in history:
            history[date_str] = {"completed": 0, "failed": 0, "cancelled": 0, "total": 0}
        history[date_str][row.status] = row.count
        history[date_str]["total"] += row.count

    return list(history.items())


@router.get("/dashboard/pipeline-performance")
async def get_pipeline_performance(
    limit: int = Query(10, ge=1, le=50),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
) -> Any:
    """Get top pipeline performance metrics."""
    result = await db.execute(
        select(
            Pipeline.id,
            Pipeline.name,
            func.count(PipelineExecution.id).label("execution_count"),
            func.avg(PipelineExecution.duration_seconds).label("avg_duration"),
            func.sum(PipelineExecution.records_processed).label("total_records")
        )
        .join(PipelineExecution, Pipeline.id == PipelineExecution.pipeline_id)
        .where(Pipeline.owner_id == current_user.id)
        .group_by(Pipeline.id, Pipeline.name)
        .order_by(func.count(PipelineExecution.id).desc())
        .limit(limit)
    )

    performance = []
    for row in result:
        performance.append({
            "id": str(row.id),
            "name": row.name,
            "execution_count": row.execution_count,
            "avg_duration": round(row.avg_duration, 2) if row.avg_duration else 0,
            "total_records": row.total_records or 0
        })

    return performance


@router.get("/dashboard/recent-executions")
async def get_recent_executions(
    limit: int = Query(10, ge=1, le=50),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
) -> Any:
    """Get recent pipeline executions."""
    result = await db.execute(
        select(PipelineExecution)
        .order_by(PipelineExecution.created_at.desc())
        .limit(limit)
    )

    executions = result.scalars().all()

    return [
        {
            "id": str(e.id),
            "pipeline_id": str(e.pipeline_id),
            "status": e.status,
            "trigger_type": e.trigger_type,
            "started_at": e.started_at.isoformat() if e.started_at else None,
            "duration_seconds": e.duration_seconds,
            "records_processed": e.records_processed,
            "progress_percent": e.progress_percent
        }
        for e in executions
    ]


@router.get("/metrics/{pipeline_id}")
async def get_pipeline_metrics(
    pipeline_id: UUID,
    metric_name: Optional[str] = None,
    hours: int = Query(24, ge=1, le=168),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
) -> Any:
    """Get time-series metrics for a pipeline."""
    start_time = datetime.utcnow() - timedelta(hours=hours)

    query = select(ExecutionMetric).join(
        PipelineExecution,
        ExecutionMetric.execution_id == PipelineExecution.id
    ).where(
        and_(
            PipelineExecution.pipeline_id == pipeline_id,
            ExecutionMetric.timestamp >= start_time
        )
    )

    if metric_name:
        query = query.where(ExecutionMetric.metric_name == metric_name)

    query = query.order_by(ExecutionMetric.timestamp)
    result = await db.execute(query)

    metrics = result.scalars().all()

    return [
        {
            "timestamp": m.timestamp.isoformat(),
            "metric_name": m.metric_name,
            "value": m.metric_value,
            "unit": m.metric_unit
        }
        for m in metrics
    ]


@router.get("/system/health")
async def get_system_health(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
) -> Any:
    """Get system health status."""
    from app.core.config import settings

    # Check database
    db_healthy = True
    try:
        await db.execute(select(1))
    except Exception:
        db_healthy = False

    # Check Redis (placeholder)
    redis_healthy = True

    return {
        "status": "healthy" if db_healthy and redis_healthy else "degraded",
        "components": {
            "database": "healthy" if db_healthy else "unhealthy",
            "redis": "healthy" if redis_healthy else "unhealthy",
            "workers": "healthy"  # Placeholder
        },
        "version": settings.APP_VERSION,
        "environment": settings.ENVIRONMENT,
        "timestamp": datetime.utcnow().isoformat()
    }
