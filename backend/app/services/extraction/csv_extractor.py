"""
CSV extraction service with automatic type inference and encoding detection.
"""
import io
from typing import Any, Dict, List, Optional
import structlog

logger = structlog.get_logger()


class CSVExtractor:
    """Service for extracting data from CSV files."""

    def __init__(self):
        self.supported_formats = ['.csv', '.tsv', '.txt']

    async def extract(
        self,
        content: bytes,
        delimiter: str = ",",
        encoding: Optional[str] = None,
        has_header: bool = True,
        skip_rows: int = 0,
        use_columns: Optional[List[str]] = None,
        dtype: Optional[Dict[str, str]] = None,
        chunk_size: Optional[int] = None,
        quote_char: str = '"',
        escape_char: Optional[str] = None,
        na_values: Optional[List[str]] = None
    ) -> Dict[str, Any]:
        """
        Extract data from CSV file.

        Args:
            content: CSV file content as bytes
            delimiter: Column delimiter
            encoding: File encoding (auto-detect if None)
            has_header: First row contains headers
            skip_rows: Number of rows to skip
            use_columns: Specific columns to extract
            dtype: Column data types
            chunk_size: Process in chunks for large files
            quote_char: Character used for quoting
            escape_char: Escape character
            na_values: Additional NA values

        Returns:
            Dictionary containing extracted data
        """
        import pandas as pd
        import numpy as np

        # Auto-detect encoding if not specified
        if encoding is None:
            encoding = self._detect_encoding(content)

        result = {
            "data": [],
            "columns": [],
            "dtypes": {},
            "row_count": 0,
            "null_counts": {},
            "encoding": encoding,
            "delimiter": delimiter
        }

        try:
            # Decode content
            text_content = content.decode(encoding)
            csv_file = io.StringIO(text_content)

            # Read CSV with pandas
            if chunk_size:
                df = self._read_in_chunks(
                    csv_file, delimiter, has_header, skip_rows,
                    chunk_size, quote_char, escape_char, na_values
                )
            else:
                df = pd.read_csv(
                    csv_file,
                    delimiter=delimiter,
                    header=0 if has_header else None,
                    skiprows=skip_rows,
                    usecols=use_columns,
                    dtype=dtype,
                    quotechar=quote_char,
                    escapechar=escape_char,
                    na_values=na_values,
                    low_memory=False
                )

            # Generate column names if no header
            if not has_header:
                df.columns = [f"Column_{i}" for i in range(len(df.columns))]

            # Infer and convert data types
            df = self._infer_types(df)

            # Convert to records
            records = df.to_dict('records')

            # Clean NaN values
            cleaned_records = []
            for record in records:
                cleaned = {}
                for k, v in record.items():
                    if pd.isna(v):
                        cleaned[str(k)] = None
                    elif isinstance(v, (np.integer, np.floating)):
                        cleaned[str(k)] = float(v) if isinstance(v, np.floating) else int(v)
                    elif isinstance(v, pd.Timestamp):
                        cleaned[str(k)] = v.isoformat()
                    else:
                        cleaned[str(k)] = v
                cleaned_records.append(cleaned)

            result["data"] = cleaned_records
            result["columns"] = [str(col) for col in df.columns.tolist()]
            result["dtypes"] = {str(k): str(v) for k, v in df.dtypes.to_dict().items()}
            result["row_count"] = len(df)
            result["null_counts"] = {str(k): int(v) for k, v in df.isnull().sum().to_dict().items()}

            logger.info(
                "CSV extraction completed",
                rows=result["row_count"],
                columns=len(result["columns"]),
                encoding=encoding
            )

        except Exception as e:
            logger.error("CSV extraction failed", error=str(e))
            raise

        return result

    def _detect_encoding(self, content: bytes) -> str:
        """
        Detect file encoding.

        Args:
            content: File content as bytes

        Returns:
            Detected encoding name
        """
        try:
            import chardet
            detected = chardet.detect(content)
            encoding = detected.get('encoding', 'utf-8')
            confidence = detected.get('confidence', 0)

            logger.info(f"Detected encoding: {encoding} (confidence: {confidence})")

            return encoding or 'utf-8'
        except Exception:
            return 'utf-8'

    def _detect_delimiter(self, content: str) -> str:
        """
        Auto-detect CSV delimiter.

        Args:
            content: File content as string

        Returns:
            Detected delimiter
        """
        import csv

        try:
            sample = content[:8192]  # First 8KB
            dialect = csv.Sniffer().sniff(sample)
            return dialect.delimiter
        except Exception:
            return ','

    def _read_in_chunks(
        self,
        file: io.StringIO,
        delimiter: str,
        has_header: bool,
        skip_rows: int,
        chunk_size: int,
        quote_char: str,
        escape_char: Optional[str],
        na_values: Optional[List[str]]
    ):
        """Read CSV file in chunks for memory efficiency."""
        import pandas as pd

        chunks = []
        for chunk in pd.read_csv(
            file,
            delimiter=delimiter,
            header=0 if has_header else None,
            skiprows=skip_rows,
            chunksize=chunk_size,
            quotechar=quote_char,
            escapechar=escape_char,
            na_values=na_values
        ):
            chunks.append(chunk)

        return pd.concat(chunks, ignore_index=True)

    def _infer_types(self, df):
        """
        Infer and convert column data types.

        Args:
            df: pandas DataFrame

        Returns:
            DataFrame with inferred types
        """
        import pandas as pd

        for col in df.columns:
            # Try to infer better types
            col_data = df[col]

            # Skip if already numeric or datetime
            if pd.api.types.is_numeric_dtype(col_data) or pd.api.types.is_datetime64_any_dtype(col_data):
                continue

            # Try numeric
            try:
                numeric_col = pd.to_numeric(col_data, errors='coerce')
                if numeric_col.notna().sum() / len(numeric_col) > 0.8:
                    df[col] = numeric_col
                    continue
            except Exception:
                pass

            # Try datetime
            try:
                datetime_col = pd.to_datetime(col_data, errors='coerce', infer_datetime_format=True)
                if datetime_col.notna().sum() / len(datetime_col) > 0.8:
                    df[col] = datetime_col
                    continue
            except Exception:
                pass

            # Try boolean
            if col_data.dropna().isin(['true', 'false', 'True', 'False', '0', '1', 'yes', 'no']).all():
                bool_map = {
                    'true': True, 'false': False,
                    'True': True, 'False': False,
                    '1': True, '0': False,
                    'yes': True, 'no': False
                }
                df[col] = col_data.map(bool_map)

        return df

    async def detect_schema(
        self,
        content: bytes,
        sample_size: int = 1000
    ) -> Dict[str, Any]:
        """
        Detect CSV schema by sampling data.

        Args:
            content: CSV file content
            sample_size: Number of rows to sample

        Returns:
            Schema information
        """
        result = await self.extract(content)

        schema = {
            "columns": [],
            "delimiter": result.get("delimiter"),
            "encoding": result.get("encoding"),
            "row_count": result.get("row_count")
        }

        for col, dtype in result.get("dtypes", {}).items():
            col_data = [row.get(col) for row in result.get("data", [])[:sample_size]]
            non_null = [v for v in col_data if v is not None]

            col_schema = {
                "name": col,
                "type": dtype,
                "nullable": result.get("null_counts", {}).get(col, 0) > 0,
                "unique_count": len(set(non_null)),
                "sample_values": list(set(non_null))[:5]
            }
            schema["columns"].append(col_schema)

        return schema
