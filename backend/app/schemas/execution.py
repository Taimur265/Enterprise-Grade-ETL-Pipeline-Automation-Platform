"""
Execution schemas.
"""
from typing import Optional, List, Any
from pydantic import BaseModel
from datetime import datetime
from uuid import UUID


class ExecutionResponse(BaseModel):
    """Pipeline execution response schema."""
    id: UUID
    pipeline_id: UUID
    execution_number: Optional[int]
    status: str
    trigger_type: Optional[str]
    queued_at: Optional[datetime]
    started_at: Optional[datetime]
    completed_at: Optional[datetime]
    duration_seconds: Optional[float]
    parameters: dict
    error_message: Optional[str]
    records_processed: int
    records_succeeded: int
    records_failed: int
    progress_percent: float
    current_step: Optional[str]
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class ExecutionDetailResponse(ExecutionResponse):
    """Detailed execution response with step info."""
    step_executions: List["StepExecutionResponse"] = []
    result: dict
    error_details: dict


class StepExecutionResponse(BaseModel):
    """Step execution response schema."""
    id: UUID
    step_id: UUID
    step_name: Optional[str]
    status: str
    started_at: Optional[datetime]
    completed_at: Optional[datetime]
    duration_seconds: Optional[float]
    input_records: int
    output_records: int
    rejected_records: int
    error_message: Optional[str]
    created_at: datetime

    class Config:
        from_attributes = True


class ExecutionLogResponse(BaseModel):
    """Execution log response schema."""
    id: UUID
    execution_id: UUID
    timestamp: datetime
    level: str
    message: str
    context: dict
    source: Optional[str]

    class Config:
        from_attributes = True


class ExecutionListResponse(BaseModel):
    """Paginated execution list response."""
    items: List[ExecutionResponse]
    total: int
    skip: int
    limit: int


class ExecutionMetricsResponse(BaseModel):
    """Execution metrics response schema."""
    execution_id: UUID
    total_records: int
    success_rate: float
    avg_throughput: float
    peak_memory_mb: Optional[float]
    avg_cpu_percent: Optional[float]
    duration_seconds: Optional[float]


class ExecutionArtifactResponse(BaseModel):
    """Execution artifact response schema."""
    id: UUID
    name: str
    artifact_type: Optional[str]
    storage_type: Optional[str]
    size_bytes: Optional[int]
    mime_type: Optional[str]
    created_at: datetime

    class Config:
        from_attributes = True
