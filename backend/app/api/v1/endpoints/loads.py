"""
Data loading endpoints.
"""
from typing import Any, List, Optional
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.db.session import get_db
from app.db.models.connection import Connection
from app.api.deps import get_current_user
from app.db.models.user import User
from pydantic import BaseModel

router = APIRouter()


class LoadConfig(BaseModel):
    connection_id: UUID
    target_table: str
    mode: str = "append"  # append, replace, upsert
    batch_size: int = 1000
    upsert_keys: Optional[List[str]] = None


class LoadRequest(BaseModel):
    config: LoadConfig
    data: List[dict]


@router.post("/database")
async def load_to_database(
    request: LoadRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
) -> Any:
    """Load data to database table."""
    from app.services.loading.database_loader import DatabaseLoader

    # Get connection
    result = await db.execute(
        select(Connection).where(Connection.id == request.config.connection_id)
    )
    connection = result.scalar_one_or_none()

    if not connection:
        raise HTTPException(status_code=404, detail="Connection not found")

    if connection.owner_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized")

    loader = DatabaseLoader(connection)
    result = await loader.load(
        data=request.data,
        target_table=request.config.target_table,
        mode=request.config.mode,
        batch_size=request.config.batch_size,
        upsert_keys=request.config.upsert_keys
    )

    return {
        "status": "success",
        "records_loaded": result.get("records_loaded", 0),
        "records_failed": result.get("records_failed", 0),
        "duration_seconds": result.get("duration_seconds", 0)
    }


@router.post("/file")
async def load_to_file(
    data: List[dict],
    format: str,  # csv, json, parquet
    filename: str,
    compression: Optional[str] = None,
    current_user: User = Depends(get_current_user)
) -> Any:
    """Export data to file format."""
    from app.services.loading.file_loader import FileLoader

    loader = FileLoader()
    result = await loader.load(
        data=data,
        format=format,
        filename=filename,
        compression=compression
    )

    return {
        "status": "success",
        "file_path": result.get("file_path"),
        "file_size": result.get("file_size"),
        "records": len(data)
    }


@router.post("/cloud-storage")
async def load_to_cloud_storage(
    data: List[dict],
    storage_type: str,  # s3, azure, gcs
    bucket: str,
    path: str,
    format: str = "json",
    current_user: User = Depends(get_current_user)
) -> Any:
    """Load data to cloud storage."""
    from app.services.loading.cloud_loader import CloudLoader

    loader = CloudLoader(storage_type)
    result = await loader.load(
        data=data,
        bucket=bucket,
        path=path,
        format=format
    )

    return {
        "status": "success",
        "location": result.get("location"),
        "records": len(data)
    }


@router.post("/message-queue")
async def load_to_message_queue(
    data: List[dict],
    queue_type: str,  # kafka, rabbitmq, sqs
    topic: str,
    config: Optional[dict] = None,
    current_user: User = Depends(get_current_user)
) -> Any:
    """Publish data to message queue."""
    from app.services.loading.queue_loader import QueueLoader

    loader = QueueLoader(queue_type, config or {})
    result = await loader.load(data=data, topic=topic)

    return {
        "status": "success",
        "messages_sent": result.get("messages_sent", 0),
        "topic": topic
    }


@router.post("/api")
async def load_to_api(
    data: List[dict],
    endpoint: str,
    method: str = "POST",
    headers: Optional[dict] = None,
    batch_size: int = 100,
    current_user: User = Depends(get_current_user)
) -> Any:
    """Load data to external API."""
    from app.services.loading.api_loader import APILoader

    loader = APILoader()
    result = await loader.load(
        data=data,
        endpoint=endpoint,
        method=method,
        headers=headers,
        batch_size=batch_size
    )

    return {
        "status": "success",
        "records_sent": result.get("records_sent", 0),
        "failed": result.get("failed", 0)
    }
