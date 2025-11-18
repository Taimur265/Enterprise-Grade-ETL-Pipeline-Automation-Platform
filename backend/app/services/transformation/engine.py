"""
Core transformation engine for data processing.
"""
import re
from typing import Any, Dict, List, Optional, Callable
from datetime import datetime
import structlog

logger = structlog.get_logger()


class TransformationEngine:
    """Engine for applying transformations to data."""

    def __init__(self):
        self.transformations = self._register_transformations()

    def _register_transformations(self) -> Dict[str, Callable]:
        """Register available transformations."""
        return {
            # Data type conversions
            "cast": self._cast,
            "convert": self._convert,

            # String operations
            "trim": self._trim,
            "uppercase": self._uppercase,
            "lowercase": self._lowercase,
            "concat": self._concat,
            "split": self._split,
            "replace": self._replace,
            "regex_extract": self._regex_extract,
            "regex_replace": self._regex_replace,
            "substring": self._substring,

            # Numeric operations
            "round": self._round,
            "floor": self._floor,
            "ceil": self._ceil,
            "abs": self._abs,
            "calculate": self._calculate,

            # Date/time operations
            "date_format": self._date_format,
            "date_parse": self._date_parse,
            "date_add": self._date_add,
            "date_diff": self._date_diff,
            "extract_date_part": self._extract_date_part,

            # Conditional operations
            "if_then_else": self._if_then_else,
            "coalesce": self._coalesce,
            "nullif": self._nullif,
            "case": self._case,

            # Data quality
            "fill_null": self._fill_null,
            "remove_null": self._remove_null,
            "deduplicate": self._deduplicate,

            # Restructuring
            "rename": self._rename,
            "drop": self._drop,
            "select": self._select,
            "add_field": self._add_field,

            # Advanced
            "custom_python": self._custom_python,
            "lookup": self._lookup,
            "hash": self._hash,
            "mask": self._mask,
            "encrypt": self._encrypt,
        }

    async def transform(
        self,
        data: List[Dict[str, Any]],
        config: Dict[str, Any]
    ) -> List[Dict[str, Any]]:
        """
        Apply transformation to data.

        Args:
            data: Input data records
            config: Transformation configuration

        Returns:
            Transformed data records
        """
        transformation_type = config.get("type")
        params = config.get("params", {})

        if transformation_type not in self.transformations:
            raise ValueError(f"Unknown transformation type: {transformation_type}")

        transformer = self.transformations[transformation_type]

        try:
            result = await transformer(data, params)

            logger.info(
                "Transformation applied",
                type=transformation_type,
                input_records=len(data),
                output_records=len(result)
            )

            return result

        except Exception as e:
            logger.error(
                "Transformation failed",
                type=transformation_type,
                error=str(e)
            )
            raise

    async def apply_pipeline(
        self,
        data: List[Dict[str, Any]],
        transformations: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """
        Apply multiple transformations in sequence.

        Args:
            data: Input data records
            transformations: List of transformation configs

        Returns:
            Transformed data records
        """
        result = data

        for i, config in enumerate(transformations):
            try:
                result = await self.transform(result, config)
            except Exception as e:
                logger.error(
                    "Pipeline transformation failed",
                    step=i,
                    type=config.get("type"),
                    error=str(e)
                )
                raise

        return result

    # String Transformations

    async def _trim(self, data: List[Dict], params: Dict) -> List[Dict]:
        """Trim whitespace from string fields."""
        field = params.get("field")
        chars = params.get("chars")

        for record in data:
            if field in record and isinstance(record[field], str):
                if chars:
                    record[field] = record[field].strip(chars)
                else:
                    record[field] = record[field].strip()
        return data

    async def _uppercase(self, data: List[Dict], params: Dict) -> List[Dict]:
        """Convert field to uppercase."""
        field = params.get("field")
        for record in data:
            if field in record and isinstance(record[field], str):
                record[field] = record[field].upper()
        return data

    async def _lowercase(self, data: List[Dict], params: Dict) -> List[Dict]:
        """Convert field to lowercase."""
        field = params.get("field")
        for record in data:
            if field in record and isinstance(record[field], str):
                record[field] = record[field].lower()
        return data

    async def _concat(self, data: List[Dict], params: Dict) -> List[Dict]:
        """Concatenate fields into new field."""
        fields = params.get("fields", [])
        target = params.get("target")
        separator = params.get("separator", "")

        for record in data:
            values = [str(record.get(f, "")) for f in fields]
            record[target] = separator.join(values)
        return data

    async def _split(self, data: List[Dict], params: Dict) -> List[Dict]:
        """Split field into multiple fields."""
        field = params.get("field")
        delimiter = params.get("delimiter", ",")
        targets = params.get("targets", [])

        for record in data:
            if field in record and isinstance(record[field], str):
                parts = record[field].split(delimiter)
                for i, target in enumerate(targets):
                    record[target] = parts[i] if i < len(parts) else None
        return data

    async def _replace(self, data: List[Dict], params: Dict) -> List[Dict]:
        """Replace string in field."""
        field = params.get("field")
        old = params.get("old", "")
        new = params.get("new", "")

        for record in data:
            if field in record and isinstance(record[field], str):
                record[field] = record[field].replace(old, new)
        return data

    async def _regex_extract(self, data: List[Dict], params: Dict) -> List[Dict]:
        """Extract using regex pattern."""
        field = params.get("field")
        pattern = params.get("pattern")
        target = params.get("target", field)
        group = params.get("group", 0)

        regex = re.compile(pattern)
        for record in data:
            if field in record and isinstance(record[field], str):
                match = regex.search(record[field])
                record[target] = match.group(group) if match else None
        return data

    async def _regex_replace(self, data: List[Dict], params: Dict) -> List[Dict]:
        """Replace using regex pattern."""
        field = params.get("field")
        pattern = params.get("pattern")
        replacement = params.get("replacement", "")

        regex = re.compile(pattern)
        for record in data:
            if field in record and isinstance(record[field], str):
                record[field] = regex.sub(replacement, record[field])
        return data

    async def _substring(self, data: List[Dict], params: Dict) -> List[Dict]:
        """Extract substring from field."""
        field = params.get("field")
        start = params.get("start", 0)
        length = params.get("length")
        target = params.get("target", field)

        for record in data:
            if field in record and isinstance(record[field], str):
                end = start + length if length else None
                record[target] = record[field][start:end]
        return data

    # Numeric Transformations

    async def _round(self, data: List[Dict], params: Dict) -> List[Dict]:
        """Round numeric field."""
        field = params.get("field")
        decimals = params.get("decimals", 0)

        for record in data:
            if field in record and record[field] is not None:
                try:
                    record[field] = round(float(record[field]), decimals)
                except (ValueError, TypeError):
                    pass
        return data

    async def _floor(self, data: List[Dict], params: Dict) -> List[Dict]:
        """Floor numeric field."""
        import math
        field = params.get("field")

        for record in data:
            if field in record and record[field] is not None:
                try:
                    record[field] = math.floor(float(record[field]))
                except (ValueError, TypeError):
                    pass
        return data

    async def _ceil(self, data: List[Dict], params: Dict) -> List[Dict]:
        """Ceiling numeric field."""
        import math
        field = params.get("field")

        for record in data:
            if field in record and record[field] is not None:
                try:
                    record[field] = math.ceil(float(record[field]))
                except (ValueError, TypeError):
                    pass
        return data

    async def _abs(self, data: List[Dict], params: Dict) -> List[Dict]:
        """Absolute value of numeric field."""
        field = params.get("field")

        for record in data:
            if field in record and record[field] is not None:
                try:
                    record[field] = abs(float(record[field]))
                except (ValueError, TypeError):
                    pass
        return data

    async def _calculate(self, data: List[Dict], params: Dict) -> List[Dict]:
        """Calculate expression for new field."""
        expression = params.get("expression")
        target = params.get("target")

        for record in data:
            try:
                # Safe evaluation with limited scope
                result = eval(expression, {"__builtins__": {}}, record)
                record[target] = result
            except Exception:
                record[target] = None
        return data

    # Type Conversions

    async def _cast(self, data: List[Dict], params: Dict) -> List[Dict]:
        """Cast field to specified type."""
        field = params.get("field")
        to_type = params.get("to_type")

        type_map = {
            "string": str,
            "integer": int,
            "float": float,
            "boolean": bool
        }

        converter = type_map.get(to_type)
        if not converter:
            return data

        for record in data:
            if field in record and record[field] is not None:
                try:
                    record[field] = converter(record[field])
                except (ValueError, TypeError):
                    pass
        return data

    async def _convert(self, data: List[Dict], params: Dict) -> List[Dict]:
        """Convert field with custom mapping."""
        field = params.get("field")
        mapping = params.get("mapping", {})
        default = params.get("default")

        for record in data:
            if field in record:
                value = record[field]
                record[field] = mapping.get(value, default if default else value)
        return data

    # Date/Time Transformations

    async def _date_format(self, data: List[Dict], params: Dict) -> List[Dict]:
        """Format date field."""
        field = params.get("field")
        format_str = params.get("format", "%Y-%m-%d")

        for record in data:
            if field in record and record[field]:
                try:
                    if isinstance(record[field], str):
                        dt = datetime.fromisoformat(record[field])
                    else:
                        dt = record[field]
                    record[field] = dt.strftime(format_str)
                except Exception:
                    pass
        return data

    async def _date_parse(self, data: List[Dict], params: Dict) -> List[Dict]:
        """Parse string to date."""
        field = params.get("field")
        format_str = params.get("format", "%Y-%m-%d")

        for record in data:
            if field in record and isinstance(record[field], str):
                try:
                    record[field] = datetime.strptime(record[field], format_str)
                except Exception:
                    pass
        return data

    async def _date_add(self, data: List[Dict], params: Dict) -> List[Dict]:
        """Add time to date field."""
        from datetime import timedelta
        field = params.get("field")
        days = params.get("days", 0)
        hours = params.get("hours", 0)
        minutes = params.get("minutes", 0)

        delta = timedelta(days=days, hours=hours, minutes=minutes)

        for record in data:
            if field in record and record[field]:
                try:
                    if isinstance(record[field], str):
                        dt = datetime.fromisoformat(record[field])
                    else:
                        dt = record[field]
                    record[field] = dt + delta
                except Exception:
                    pass
        return data

    async def _date_diff(self, data: List[Dict], params: Dict) -> List[Dict]:
        """Calculate difference between dates."""
        field1 = params.get("field1")
        field2 = params.get("field2")
        target = params.get("target")
        unit = params.get("unit", "days")

        for record in data:
            try:
                dt1 = datetime.fromisoformat(record[field1]) if isinstance(record[field1], str) else record[field1]
                dt2 = datetime.fromisoformat(record[field2]) if isinstance(record[field2], str) else record[field2]
                diff = dt1 - dt2

                if unit == "days":
                    record[target] = diff.days
                elif unit == "hours":
                    record[target] = diff.total_seconds() / 3600
                elif unit == "minutes":
                    record[target] = diff.total_seconds() / 60
                else:
                    record[target] = diff.total_seconds()
            except Exception:
                record[target] = None
        return data

    async def _extract_date_part(self, data: List[Dict], params: Dict) -> List[Dict]:
        """Extract part from date."""
        field = params.get("field")
        part = params.get("part")  # year, month, day, hour, minute, second
        target = params.get("target", field)

        for record in data:
            if field in record and record[field]:
                try:
                    if isinstance(record[field], str):
                        dt = datetime.fromisoformat(record[field])
                    else:
                        dt = record[field]
                    record[target] = getattr(dt, part)
                except Exception:
                    pass
        return data

    # Conditional Transformations

    async def _if_then_else(self, data: List[Dict], params: Dict) -> List[Dict]:
        """Conditional field assignment."""
        condition = params.get("condition")
        then_value = params.get("then")
        else_value = params.get("else")
        target = params.get("target")

        for record in data:
            try:
                result = eval(condition, {"__builtins__": {}}, record)
                record[target] = then_value if result else else_value
            except Exception:
                record[target] = else_value
        return data

    async def _coalesce(self, data: List[Dict], params: Dict) -> List[Dict]:
        """Return first non-null value."""
        fields = params.get("fields", [])
        target = params.get("target")

        for record in data:
            value = None
            for field in fields:
                if record.get(field) is not None:
                    value = record[field]
                    break
            record[target] = value
        return data

    async def _nullif(self, data: List[Dict], params: Dict) -> List[Dict]:
        """Set to null if equals value."""
        field = params.get("field")
        value = params.get("value")

        for record in data:
            if record.get(field) == value:
                record[field] = None
        return data

    async def _case(self, data: List[Dict], params: Dict) -> List[Dict]:
        """Case/switch statement."""
        field = params.get("field")
        cases = params.get("cases", {})
        default = params.get("default")
        target = params.get("target", field)

        for record in data:
            value = record.get(field)
            record[target] = cases.get(value, default)
        return data

    # Data Quality

    async def _fill_null(self, data: List[Dict], params: Dict) -> List[Dict]:
        """Fill null values."""
        field = params.get("field")
        value = params.get("value")
        method = params.get("method", "value")  # value, forward, backward, mean

        if method == "value":
            for record in data:
                if record.get(field) is None:
                    record[field] = value
        elif method == "forward":
            last_value = None
            for record in data:
                if record.get(field) is not None:
                    last_value = record[field]
                else:
                    record[field] = last_value
        elif method == "backward":
            last_value = None
            for record in reversed(data):
                if record.get(field) is not None:
                    last_value = record[field]
                else:
                    record[field] = last_value
        elif method == "mean":
            values = [r[field] for r in data if r.get(field) is not None]
            if values:
                mean = sum(values) / len(values)
                for record in data:
                    if record.get(field) is None:
                        record[field] = mean

        return data

    async def _remove_null(self, data: List[Dict], params: Dict) -> List[Dict]:
        """Remove records with null values."""
        fields = params.get("fields", [])
        how = params.get("how", "any")  # any, all

        if how == "any":
            return [r for r in data if all(r.get(f) is not None for f in fields)]
        else:
            return [r for r in data if any(r.get(f) is not None for f in fields)]

    async def _deduplicate(self, data: List[Dict], params: Dict) -> List[Dict]:
        """Remove duplicate records."""
        fields = params.get("fields", [])
        keep = params.get("keep", "first")  # first, last

        seen = {}
        result = []

        for i, record in enumerate(data):
            if fields:
                key = tuple(record.get(f) for f in fields)
            else:
                key = tuple(sorted(record.items()))

            if keep == "first":
                if key not in seen:
                    seen[key] = i
                    result.append(record)
            else:  # last
                seen[key] = i

        if keep == "last":
            indices = sorted(seen.values())
            result = [data[i] for i in indices]

        return result

    # Restructuring

    async def _rename(self, data: List[Dict], params: Dict) -> List[Dict]:
        """Rename fields."""
        mapping = params.get("mapping", {})

        for record in data:
            for old_name, new_name in mapping.items():
                if old_name in record:
                    record[new_name] = record.pop(old_name)
        return data

    async def _drop(self, data: List[Dict], params: Dict) -> List[Dict]:
        """Drop fields from records."""
        fields = params.get("fields", [])

        for record in data:
            for field in fields:
                record.pop(field, None)
        return data

    async def _select(self, data: List[Dict], params: Dict) -> List[Dict]:
        """Select specific fields."""
        fields = params.get("fields", [])

        return [{f: r.get(f) for f in fields} for r in data]

    async def _add_field(self, data: List[Dict], params: Dict) -> List[Dict]:
        """Add new field with constant or computed value."""
        field = params.get("field")
        value = params.get("value")
        expression = params.get("expression")

        for record in data:
            if expression:
                try:
                    record[field] = eval(expression, {"__builtins__": {}}, record)
                except Exception:
                    record[field] = None
            else:
                record[field] = value
        return data

    # Advanced

    async def _custom_python(self, data: List[Dict], params: Dict) -> List[Dict]:
        """Execute custom Python function."""
        code = params.get("code")
        # Security: This should be sandboxed in production
        local_vars = {"data": data}
        exec(code, {"__builtins__": {}}, local_vars)
        return local_vars.get("result", data)

    async def _lookup(self, data: List[Dict], params: Dict) -> List[Dict]:
        """Lookup values from reference data."""
        lookup_data = params.get("lookup_data", [])
        key_field = params.get("key_field")
        lookup_key = params.get("lookup_key")
        value_field = params.get("value_field")
        target = params.get("target")

        # Build lookup dictionary
        lookup_dict = {r[lookup_key]: r[value_field] for r in lookup_data}

        for record in data:
            key = record.get(key_field)
            record[target] = lookup_dict.get(key)

        return data

    async def _hash(self, data: List[Dict], params: Dict) -> List[Dict]:
        """Hash field value."""
        import hashlib
        field = params.get("field")
        algorithm = params.get("algorithm", "sha256")
        target = params.get("target", field)

        for record in data:
            if field in record and record[field] is not None:
                value = str(record[field]).encode()
                hasher = hashlib.new(algorithm)
                hasher.update(value)
                record[target] = hasher.hexdigest()
        return data

    async def _mask(self, data: List[Dict], params: Dict) -> List[Dict]:
        """Mask sensitive data."""
        field = params.get("field")
        mask_char = params.get("mask_char", "*")
        visible_chars = params.get("visible_chars", 4)

        for record in data:
            if field in record and isinstance(record[field], str):
                value = record[field]
                if len(value) > visible_chars:
                    record[field] = mask_char * (len(value) - visible_chars) + value[-visible_chars:]
        return data

    async def _encrypt(self, data: List[Dict], params: Dict) -> List[Dict]:
        """Encrypt field value."""
        from app.core.security import encryption_service
        field = params.get("field")

        for record in data:
            if field in record and record[field] is not None:
                record[field] = encryption_service.encrypt(str(record[field]))
        return data
