"""
Pipeline schemas.
"""
from typing import Optional, List, Any
from pydantic import BaseModel, Field
from datetime import datetime
from uuid import UUID


class PipelineStepCreate(BaseModel):
    """Pipeline step creation schema."""
    name: str = Field(..., min_length=1, max_length=255)
    description: Optional[str] = None
    step_type: str
    step_order: int = Field(..., ge=0)
    config: Optional[dict] = None
    timeout_seconds: int = 600
    depends_on: Optional[List[str]] = None


class PipelineStepResponse(BaseModel):
    """Pipeline step response schema."""
    id: UUID
    pipeline_id: UUID
    name: str
    description: Optional[str]
    step_type: str
    step_order: int
    config: dict
    timeout_seconds: int
    depends_on: List[str]
    is_enabled: bool
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class PipelineCreate(BaseModel):
    """Pipeline creation schema."""
    name: str = Field(..., min_length=1, max_length=255)
    description: Optional[str] = None
    config: Optional[dict] = None
    dag_definition: Optional[dict] = None
    timeout_seconds: int = 3600
    max_retries: int = 3
    tags: Optional[List[str]] = None


class PipelineUpdate(BaseModel):
    """Pipeline update schema."""
    name: Optional[str] = Field(None, min_length=1, max_length=255)
    description: Optional[str] = None
    status: Optional[str] = None
    config: Optional[dict] = None
    dag_definition: Optional[dict] = None
    timeout_seconds: Optional[int] = None
    max_retries: Optional[int] = None
    tags: Optional[List[str]] = None


class PipelineResponse(BaseModel):
    """Pipeline response schema."""
    id: UUID
    name: str
    description: Optional[str]
    owner_id: UUID
    status: str
    version: int
    config: dict
    timeout_seconds: int
    max_retries: int
    tags: List[str]
    created_at: datetime
    updated_at: datetime
    last_run_at: Optional[datetime]

    class Config:
        from_attributes = True


class PipelineDetailResponse(PipelineResponse):
    """Pipeline detailed response with steps."""
    steps: List[PipelineStepResponse] = []
    dag_definition: dict


class PipelineListResponse(BaseModel):
    """Paginated pipeline list response."""
    items: List[PipelineResponse]
    total: int
    skip: int
    limit: int
