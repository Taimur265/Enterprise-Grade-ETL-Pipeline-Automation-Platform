"""
Connection schemas.
"""
from typing import Optional, List, Any
from pydantic import BaseModel, Field
from datetime import datetime
from uuid import UUID


class ConnectionCreate(BaseModel):
    """Connection creation schema."""
    name: str = Field(..., min_length=1, max_length=255)
    description: Optional[str] = None
    connection_type: str
    config: Optional[dict] = None
    credentials: Optional[dict] = None
    pool_size: int = 5
    timeout_seconds: int = 30
    use_ssl: bool = True
    tags: Optional[List[str]] = None


class ConnectionUpdate(BaseModel):
    """Connection update schema."""
    name: Optional[str] = Field(None, min_length=1, max_length=255)
    description: Optional[str] = None
    config: Optional[dict] = None
    credentials: Optional[dict] = None
    pool_size: Optional[int] = None
    timeout_seconds: Optional[int] = None
    use_ssl: Optional[bool] = None
    is_active: Optional[bool] = None
    tags: Optional[List[str]] = None


class ConnectionResponse(BaseModel):
    """Connection response schema."""
    id: UUID
    name: str
    description: Optional[str]
    owner_id: UUID
    connection_type: str
    config: dict
    pool_size: int
    timeout_seconds: int
    use_ssl: bool
    is_active: bool
    last_tested_at: Optional[datetime]
    last_test_status: Optional[str]
    tags: List[str]
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class ConnectionListResponse(BaseModel):
    """Paginated connection list response."""
    items: List[ConnectionResponse]
    total: int
    skip: int
    limit: int


class ConnectionTestResult(BaseModel):
    """Connection test result schema."""
    success: bool
    message: str
    tested_at: datetime
