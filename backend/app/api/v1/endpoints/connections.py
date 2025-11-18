"""
Connection management endpoints.
"""
from typing import Any, List, Optional
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func

from app.db.session import get_db
from app.db.models.connection import Connection, ConnectionSchema
from app.schemas.connection import (
    ConnectionCreate, ConnectionUpdate, ConnectionResponse,
    ConnectionTestResult, ConnectionListResponse
)
from app.api.deps import get_current_user
from app.db.models.user import User
from app.core.security import encryption_service

router = APIRouter()


@router.get("", response_model=ConnectionListResponse)
async def list_connections(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    connection_type: Optional[str] = None,
    search: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
) -> Any:
    """
    List all connections with pagination.
    """
    query = select(Connection).where(Connection.owner_id == current_user.id)

    if connection_type:
        query = query.where(Connection.connection_type == connection_type)

    if search:
        query = query.where(Connection.name.ilike(f"%{search}%"))

    # Get total count
    count_query = select(func.count()).select_from(query.subquery())
    total = await db.scalar(count_query)

    # Get paginated results
    query = query.offset(skip).limit(limit).order_by(Connection.updated_at.desc())
    result = await db.execute(query)
    connections = result.scalars().all()

    return {
        "items": connections,
        "total": total,
        "skip": skip,
        "limit": limit
    }


@router.post("", response_model=ConnectionResponse, status_code=status.HTTP_201_CREATED)
async def create_connection(
    connection_in: ConnectionCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
) -> Any:
    """
    Create a new connection.
    """
    # Encrypt credentials
    import json
    encrypted_credentials = encryption_service.encrypt(
        json.dumps(connection_in.credentials)
    ) if connection_in.credentials else None

    connection = Connection(
        name=connection_in.name,
        description=connection_in.description,
        owner_id=current_user.id,
        connection_type=connection_in.connection_type,
        config=connection_in.config or {},
        credentials_encrypted=encrypted_credentials,
        pool_size=connection_in.pool_size,
        timeout_seconds=connection_in.timeout_seconds,
        use_ssl=connection_in.use_ssl,
        tags=connection_in.tags or []
    )

    db.add(connection)
    await db.commit()
    await db.refresh(connection)

    return connection


@router.get("/{connection_id}", response_model=ConnectionResponse)
async def get_connection(
    connection_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
) -> Any:
    """
    Get connection by ID.
    """
    result = await db.execute(
        select(Connection).where(Connection.id == connection_id)
    )
    connection = result.scalar_one_or_none()

    if not connection:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Connection not found"
        )

    if connection.owner_id != current_user.id and not current_user.is_superuser:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to access this connection"
        )

    return connection


@router.put("/{connection_id}", response_model=ConnectionResponse)
async def update_connection(
    connection_id: UUID,
    connection_in: ConnectionUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
) -> Any:
    """
    Update connection.
    """
    result = await db.execute(
        select(Connection).where(Connection.id == connection_id)
    )
    connection = result.scalar_one_or_none()

    if not connection:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Connection not found"
        )

    if connection.owner_id != current_user.id and not current_user.is_superuser:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to update this connection"
        )

    # Update fields
    update_data = connection_in.model_dump(exclude_unset=True)

    # Handle credentials separately
    if "credentials" in update_data and update_data["credentials"]:
        import json
        connection.credentials_encrypted = encryption_service.encrypt(
            json.dumps(update_data.pop("credentials"))
        )

    for field, value in update_data.items():
        setattr(connection, field, value)

    await db.commit()
    await db.refresh(connection)

    return connection


@router.delete("/{connection_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_connection(
    connection_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
) -> None:
    """
    Delete connection.
    """
    result = await db.execute(
        select(Connection).where(Connection.id == connection_id)
    )
    connection = result.scalar_one_or_none()

    if not connection:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Connection not found"
        )

    if connection.owner_id != current_user.id and not current_user.is_superuser:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to delete this connection"
        )

    await db.delete(connection)
    await db.commit()


@router.post("/{connection_id}/test", response_model=ConnectionTestResult)
async def test_connection(
    connection_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
) -> Any:
    """
    Test connection connectivity.
    """
    result = await db.execute(
        select(Connection).where(Connection.id == connection_id)
    )
    connection = result.scalar_one_or_none()

    if not connection:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Connection not found"
        )

    if connection.owner_id != current_user.id and not current_user.is_superuser:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to test this connection"
        )

    # Test the connection
    from app.services.extraction.database_connector import DatabaseConnector
    from datetime import datetime

    try:
        connector = DatabaseConnector(connection)
        success, message = await connector.test_connection()

        # Update connection status
        connection.last_tested_at = datetime.utcnow()
        connection.last_test_status = "success" if success else "failure"
        connection.last_test_message = message
        await db.commit()

        return {
            "success": success,
            "message": message,
            "tested_at": connection.last_tested_at
        }
    except Exception as e:
        connection.last_tested_at = datetime.utcnow()
        connection.last_test_status = "failure"
        connection.last_test_message = str(e)
        await db.commit()

        return {
            "success": False,
            "message": str(e),
            "tested_at": connection.last_tested_at
        }


@router.get("/{connection_id}/schema")
async def get_connection_schema(
    connection_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
) -> Any:
    """
    Discover and return connection schema.
    """
    result = await db.execute(
        select(Connection).where(Connection.id == connection_id)
    )
    connection = result.scalar_one_or_none()

    if not connection:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Connection not found"
        )

    if connection.owner_id != current_user.id and not current_user.is_superuser:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to access this connection"
        )

    # Get cached schema or discover
    schema_result = await db.execute(
        select(ConnectionSchema).where(
            ConnectionSchema.connection_id == connection_id
        )
    )
    schemas = schema_result.scalars().all()

    if not schemas:
        # Discover schema
        from app.services.extraction.database_connector import DatabaseConnector
        connector = DatabaseConnector(connection)
        schemas = await connector.discover_schema()

    return {
        "connection_id": str(connection_id),
        "schemas": schemas
    }
