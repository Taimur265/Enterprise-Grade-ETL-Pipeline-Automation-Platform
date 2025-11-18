"""
API v1 router aggregating all endpoints.
"""
from fastapi import APIRouter

from app.api.v1.endpoints import (
    auth, users, pipelines, connections,
    transformations, schedules, executions,
    monitoring, extractions, loads
)

api_router = APIRouter()

# Authentication
api_router.include_router(
    auth.router,
    prefix="/auth",
    tags=["Authentication"]
)

# Users
api_router.include_router(
    users.router,
    prefix="/users",
    tags=["Users"]
)

# Pipelines
api_router.include_router(
    pipelines.router,
    prefix="/pipelines",
    tags=["Pipelines"]
)

# Connections
api_router.include_router(
    connections.router,
    prefix="/connections",
    tags=["Connections"]
)

# Transformations
api_router.include_router(
    transformations.router,
    prefix="/transformations",
    tags=["Transformations"]
)

# Schedules
api_router.include_router(
    schedules.router,
    prefix="/schedules",
    tags=["Schedules"]
)

# Executions
api_router.include_router(
    executions.router,
    prefix="/executions",
    tags=["Executions"]
)

# Monitoring
api_router.include_router(
    monitoring.router,
    prefix="/monitoring",
    tags=["Monitoring"]
)

# Extractions
api_router.include_router(
    extractions.router,
    prefix="/extractions",
    tags=["Extractions"]
)

# Loads
api_router.include_router(
    loads.router,
    prefix="/loads",
    tags=["Loads"]
)
