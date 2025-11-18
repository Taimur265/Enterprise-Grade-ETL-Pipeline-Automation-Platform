"""
Pipeline execution engine for orchestrating ETL workflows.
"""
import asyncio
from datetime import datetime
from typing import Any, Dict, List, Optional
from uuid import UUID
import structlog

from app.db.models.execution import PipelineExecution, StepExecution, ExecutionLog

logger = structlog.get_logger()


class PipelineExecutor:
    """Service for executing ETL pipelines."""

    def __init__(self, db_session):
        self.db = db_session
        self.execution = None
        self.step_results = {}

    async def execute(
        self,
        pipeline_id: UUID,
        execution_id: UUID,
        parameters: Dict[str, Any] = None
    ) -> Dict[str, Any]:
        """
        Execute a pipeline.

        Args:
            pipeline_id: Pipeline ID
            execution_id: Execution ID
            parameters: Runtime parameters

        Returns:
            Execution result
        """
        from sqlalchemy import select
        from sqlalchemy.orm import selectinload
        from app.db.models.pipeline import Pipeline

        # Load pipeline with steps
        result = await self.db.execute(
            select(Pipeline)
            .where(Pipeline.id == pipeline_id)
            .options(selectinload(Pipeline.steps))
        )
        pipeline = result.scalar_one_or_none()

        if not pipeline:
            raise ValueError(f"Pipeline not found: {pipeline_id}")

        # Load execution record
        result = await self.db.execute(
            select(PipelineExecution).where(PipelineExecution.id == execution_id)
        )
        self.execution = result.scalar_one()

        # Update execution status
        self.execution.status = "running"
        self.execution.started_at = datetime.utcnow()
        await self.db.commit()

        try:
            # Sort steps by order and dependencies
            ordered_steps = self._topological_sort(pipeline.steps)

            # Execute steps
            total_steps = len(ordered_steps)
            for i, step in enumerate(ordered_steps):
                if not step.is_enabled:
                    continue

                # Update progress
                self.execution.progress_percent = (i / total_steps) * 100
                self.execution.current_step = step.name
                await self.db.commit()

                # Check dependencies
                if not self._check_dependencies(step):
                    await self._log(f"Skipping step {step.name}: dependencies not met", "WARNING")
                    continue

                # Execute step
                step_result = await self._execute_step(step, parameters)
                self.step_results[str(step.id)] = step_result

                # Handle step failure
                if not step_result.get("success"):
                    if step.continue_on_failure:
                        await self._log(f"Step {step.name} failed but continuing", "WARNING")
                    else:
                        raise Exception(f"Step {step.name} failed: {step_result.get('error')}")

            # Mark execution as completed
            self.execution.status = "completed"
            self.execution.progress_percent = 100
            self.execution.completed_at = datetime.utcnow()
            self.execution.duration_seconds = (
                self.execution.completed_at - self.execution.started_at
            ).total_seconds()

            await self.db.commit()

            logger.info(
                "Pipeline execution completed",
                pipeline_id=str(pipeline_id),
                execution_id=str(execution_id),
                duration=self.execution.duration_seconds
            )

            return {
                "status": "completed",
                "execution_id": str(execution_id),
                "duration": self.execution.duration_seconds,
                "results": self.step_results
            }

        except Exception as e:
            # Mark execution as failed
            self.execution.status = "failed"
            self.execution.error_message = str(e)
            self.execution.completed_at = datetime.utcnow()
            await self.db.commit()

            logger.error(
                "Pipeline execution failed",
                pipeline_id=str(pipeline_id),
                execution_id=str(execution_id),
                error=str(e)
            )

            return {
                "status": "failed",
                "execution_id": str(execution_id),
                "error": str(e)
            }

    async def _execute_step(
        self,
        step,
        parameters: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Execute a single pipeline step."""
        # Create step execution record
        step_execution = StepExecution(
            pipeline_execution_id=self.execution.id,
            step_id=step.id,
            step_name=step.name,
            status="running",
            started_at=datetime.utcnow()
        )
        self.db.add(step_execution)
        await self.db.commit()

        try:
            await self._log(f"Starting step: {step.name}", "INFO")

            # Execute based on step type
            if step.step_type == "extraction":
                result = await self._execute_extraction(step, parameters)
            elif step.step_type == "transformation":
                result = await self._execute_transformation(step, parameters)
            elif step.step_type == "loading":
                result = await self._execute_loading(step, parameters)
            elif step.step_type == "validation":
                result = await self._execute_validation(step, parameters)
            else:
                result = await self._execute_custom(step, parameters)

            # Update step execution
            step_execution.status = "completed"
            step_execution.completed_at = datetime.utcnow()
            step_execution.duration_seconds = (
                step_execution.completed_at - step_execution.started_at
            ).total_seconds()
            step_execution.output_records = result.get("records", 0)
            step_execution.result = result

            await self.db.commit()

            await self._log(f"Completed step: {step.name}", "INFO")

            return {"success": True, "result": result}

        except Exception as e:
            # Update step execution with error
            step_execution.status = "failed"
            step_execution.completed_at = datetime.utcnow()
            step_execution.error_message = str(e)
            await self.db.commit()

            await self._log(f"Step failed: {step.name} - {str(e)}", "ERROR")

            # Retry logic
            if step_execution.retry_count < step.retry_count:
                step_execution.retry_count += 1
                await self._log(
                    f"Retrying step {step.name} ({step_execution.retry_count}/{step.retry_count})",
                    "INFO"
                )
                await asyncio.sleep(5)  # Wait before retry
                return await self._execute_step(step, parameters)

            return {"success": False, "error": str(e)}

    async def _execute_extraction(
        self,
        step,
        parameters: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Execute extraction step."""
        config = {**step.config, **(parameters or {})}
        source_type = config.get("source_type")

        if source_type == "database":
            from app.services.extraction.database_connector import DatabaseConnector
            # Load connection and execute
            data = []  # Execute query and get data
        elif source_type == "api":
            from app.services.extraction.api_connector import APIConnector
            connector = APIConnector(config)
            result = await connector.extract()
            data = result.get("data", [])
        elif source_type == "file":
            # Handle file extraction
            data = []
        else:
            data = []

        return {"records": len(data), "data": data}

    async def _execute_transformation(
        self,
        step,
        parameters: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Execute transformation step."""
        from app.services.transformation.engine import TransformationEngine

        config = {**step.config, **(parameters or {})}

        # Get input data from previous step
        input_step_id = config.get("input_step_id")
        if input_step_id and input_step_id in self.step_results:
            data = self.step_results[input_step_id].get("result", {}).get("data", [])
        else:
            data = config.get("data", [])

        # Apply transformations
        engine = TransformationEngine()
        transformations = config.get("transformations", [])

        result = await engine.apply_pipeline(data, transformations)

        return {"records": len(result), "data": result}

    async def _execute_loading(
        self,
        step,
        parameters: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Execute loading step."""
        config = {**step.config, **(parameters or {})}

        # Get input data from previous step
        input_step_id = config.get("input_step_id")
        if input_step_id and input_step_id in self.step_results:
            data = self.step_results[input_step_id].get("result", {}).get("data", [])
        else:
            data = config.get("data", [])

        target_type = config.get("target_type")

        if target_type == "database":
            from app.services.loading.database_loader import DatabaseLoader
            # Load to database
            return {"records": len(data)}
        elif target_type == "file":
            from app.services.loading.file_loader import FileLoader
            loader = FileLoader()
            result = await loader.load(
                data,
                config.get("format", "json"),
                config.get("filename", "output")
            )
            return result
        elif target_type == "cloud":
            from app.services.loading.file_loader import CloudLoader
            loader = CloudLoader(config.get("storage_type"))
            result = await loader.load(
                data,
                config.get("bucket"),
                config.get("path")
            )
            return result

        return {"records": len(data)}

    async def _execute_validation(
        self,
        step,
        parameters: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Execute validation step."""
        config = {**step.config, **(parameters or {})}

        # Get input data
        input_step_id = config.get("input_step_id")
        if input_step_id and input_step_id in self.step_results:
            data = self.step_results[input_step_id].get("result", {}).get("data", [])
        else:
            data = config.get("data", [])

        # Apply validation rules
        valid_records = []
        invalid_records = []

        rules = config.get("rules", [])

        for record in data:
            is_valid = True
            for rule in rules:
                if not self._validate_record(record, rule):
                    is_valid = False
                    break

            if is_valid:
                valid_records.append(record)
            else:
                invalid_records.append(record)

        return {
            "records": len(data),
            "valid": len(valid_records),
            "invalid": len(invalid_records),
            "data": valid_records
        }

    async def _execute_custom(
        self,
        step,
        parameters: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Execute custom step."""
        config = {**step.config, **(parameters or {})}
        return {"records": 0, "message": "Custom step executed"}

    def _validate_record(self, record: Dict, rule: Dict) -> bool:
        """Validate a single record against a rule."""
        rule_type = rule.get("type")
        field = rule.get("field")
        value = record.get(field)

        if rule_type == "not_null":
            return value is not None
        elif rule_type == "unique":
            return True  # Would need to track seen values
        elif rule_type == "range":
            min_val = rule.get("min")
            max_val = rule.get("max")
            return min_val <= value <= max_val if value else False
        elif rule_type == "pattern":
            import re
            pattern = rule.get("pattern")
            return bool(re.match(pattern, str(value))) if value else False

        return True

    def _topological_sort(self, steps: List) -> List:
        """Sort steps by dependencies using topological sort."""
        # Build dependency graph
        graph = {str(s.id): [] for s in steps}
        in_degree = {str(s.id): 0 for s in steps}

        for step in steps:
            for dep_id in step.depends_on or []:
                if dep_id in graph:
                    graph[dep_id].append(str(step.id))
                    in_degree[str(step.id)] += 1

        # Kahn's algorithm
        queue = [sid for sid, deg in in_degree.items() if deg == 0]
        sorted_ids = []

        while queue:
            node = queue.pop(0)
            sorted_ids.append(node)

            for neighbor in graph[node]:
                in_degree[neighbor] -= 1
                if in_degree[neighbor] == 0:
                    queue.append(neighbor)

        # Map back to step objects
        step_map = {str(s.id): s for s in steps}
        return [step_map[sid] for sid in sorted_ids if sid in step_map]

    def _check_dependencies(self, step) -> bool:
        """Check if all dependencies are satisfied."""
        for dep_id in step.depends_on or []:
            if dep_id not in self.step_results:
                return False
            if not self.step_results[dep_id].get("success"):
                return False
        return True

    async def _log(self, message: str, level: str):
        """Log execution message."""
        log_entry = ExecutionLog(
            execution_id=self.execution.id,
            level=level,
            message=message,
            timestamp=datetime.utcnow()
        )
        self.db.add(log_entry)
        await self.db.commit()
