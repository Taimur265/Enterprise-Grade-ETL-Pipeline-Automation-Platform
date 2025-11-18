"""
Transformation schemas.
"""
from typing import Optional, List, Any
from pydantic import BaseModel, Field
from datetime import datetime
from uuid import UUID


class TransformationRuleCreate(BaseModel):
    """Transformation rule creation schema."""
    name: str = Field(..., min_length=1, max_length=255)
    description: Optional[str] = None
    transformation_type: str
    config: dict
    input_schema: Optional[dict] = None
    output_schema: Optional[dict] = None
    is_public: bool = False
    tags: Optional[List[str]] = None


class TransformationRuleResponse(BaseModel):
    """Transformation rule response schema."""
    id: UUID
    name: str
    description: Optional[str]
    owner_id: UUID
    transformation_type: str
    config: dict
    input_schema: dict
    output_schema: dict
    is_public: bool
    is_template: bool
    usage_count: int
    tags: List[str]
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class ValidationRuleCreate(BaseModel):
    """Validation rule creation schema."""
    name: str = Field(..., min_length=1, max_length=255)
    description: Optional[str] = None
    rule_type: str
    config: dict
    severity: str = "error"
    on_failure: str = "reject"
    error_message_template: Optional[str] = None


class ValidationRuleResponse(BaseModel):
    """Validation rule response schema."""
    id: UUID
    name: str
    description: Optional[str]
    owner_id: UUID
    rule_type: str
    config: dict
    severity: str
    on_failure: str
    total_checks: int
    total_failures: int
    created_at: datetime

    class Config:
        from_attributes = True


class DataQualityProfileResponse(BaseModel):
    """Data quality profile response schema."""
    id: UUID
    execution_id: UUID
    dataset_name: Optional[str]
    column_name: Optional[str]
    row_count: Optional[int]
    null_count: Optional[int]
    null_percentage: Optional[float]
    distinct_count: Optional[int]
    data_type: Optional[str]
    completeness_score: Optional[float]
    uniqueness_score: Optional[float]
    validity_score: Optional[float]
    overall_score: Optional[float]
    created_at: datetime

    class Config:
        from_attributes = True
