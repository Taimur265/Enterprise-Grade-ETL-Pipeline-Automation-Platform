"""
Transformation rule management endpoints.
"""
from typing import Any, List, Optional
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func

from app.db.session import get_db
from app.db.models.transformation import TransformationRule, ValidationRule
from app.schemas.transformation import (
    TransformationRuleCreate, TransformationRuleResponse,
    ValidationRuleCreate, ValidationRuleResponse
)
from app.api.deps import get_current_user
from app.db.models.user import User

router = APIRouter()


@router.get("/rules", response_model=List[TransformationRuleResponse])
async def list_transformation_rules(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    transformation_type: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
) -> Any:
    """List transformation rules."""
    query = select(TransformationRule).where(
        (TransformationRule.owner_id == current_user.id) |
        (TransformationRule.is_public == True)
    )
    if transformation_type:
        query = query.where(TransformationRule.transformation_type == transformation_type)
    query = query.offset(skip).limit(limit)
    result = await db.execute(query)
    return result.scalars().all()


@router.post("/rules", response_model=TransformationRuleResponse, status_code=status.HTTP_201_CREATED)
async def create_transformation_rule(
    rule_in: TransformationRuleCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
) -> Any:
    """Create a new transformation rule."""
    rule = TransformationRule(
        name=rule_in.name,
        description=rule_in.description,
        owner_id=current_user.id,
        transformation_type=rule_in.transformation_type,
        config=rule_in.config,
        input_schema=rule_in.input_schema or {},
        output_schema=rule_in.output_schema or {},
        is_public=rule_in.is_public,
        tags=rule_in.tags or []
    )
    db.add(rule)
    await db.commit()
    await db.refresh(rule)
    return rule


@router.get("/rules/{rule_id}", response_model=TransformationRuleResponse)
async def get_transformation_rule(
    rule_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
) -> Any:
    """Get transformation rule by ID."""
    result = await db.execute(
        select(TransformationRule).where(TransformationRule.id == rule_id)
    )
    rule = result.scalar_one_or_none()
    if not rule:
        raise HTTPException(status_code=404, detail="Transformation rule not found")
    if rule.owner_id != current_user.id and not rule.is_public:
        raise HTTPException(status_code=403, detail="Not authorized")
    return rule


@router.delete("/rules/{rule_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_transformation_rule(
    rule_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
) -> None:
    """Delete transformation rule."""
    result = await db.execute(
        select(TransformationRule).where(TransformationRule.id == rule_id)
    )
    rule = result.scalar_one_or_none()
    if not rule:
        raise HTTPException(status_code=404, detail="Rule not found")
    if rule.owner_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized")
    await db.delete(rule)
    await db.commit()


@router.get("/validation-rules", response_model=List[ValidationRuleResponse])
async def list_validation_rules(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
) -> Any:
    """List validation rules."""
    result = await db.execute(
        select(ValidationRule)
        .where(ValidationRule.owner_id == current_user.id)
        .offset(skip).limit(limit)
    )
    return result.scalars().all()


@router.post("/validation-rules", response_model=ValidationRuleResponse, status_code=status.HTTP_201_CREATED)
async def create_validation_rule(
    rule_in: ValidationRuleCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
) -> Any:
    """Create a new validation rule."""
    rule = ValidationRule(
        name=rule_in.name,
        description=rule_in.description,
        owner_id=current_user.id,
        rule_type=rule_in.rule_type,
        config=rule_in.config,
        severity=rule_in.severity,
        on_failure=rule_in.on_failure,
        error_message_template=rule_in.error_message_template
    )
    db.add(rule)
    await db.commit()
    await db.refresh(rule)
    return rule


@router.post("/preview")
async def preview_transformation(
    transformation_config: dict,
    sample_data: List[dict],
    current_user: User = Depends(get_current_user)
) -> Any:
    """Preview transformation on sample data."""
    from app.services.transformation.engine import TransformationEngine

    engine = TransformationEngine()
    result = await engine.transform(sample_data, transformation_config)

    return {
        "input_count": len(sample_data),
        "output_count": len(result),
        "preview": result[:10]
    }
