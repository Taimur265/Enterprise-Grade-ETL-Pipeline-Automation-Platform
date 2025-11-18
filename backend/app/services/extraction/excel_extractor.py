"""
Excel/spreadsheet extraction service with comprehensive data handling.
"""
import io
from typing import Any, Dict, List, Optional, Union
import structlog

logger = structlog.get_logger()


class ExcelExtractor:
    """Service for extracting data from Excel files."""

    def __init__(self):
        self.supported_formats = ['.xlsx', '.xls', '.xlsm', '.xlsb']

    async def extract(
        self,
        content: bytes,
        sheet_names: Optional[List[str]] = None,
        header_row: int = 0,
        skip_rows: int = 0,
        use_columns: Optional[List[str]] = None,
        dtype: Optional[Dict[str, str]] = None,
        chunk_size: Optional[int] = None
    ) -> Dict[str, Dict[str, Any]]:
        """
        Extract data from Excel file.

        Args:
            content: Excel file content as bytes
            sheet_names: Specific sheets to extract (None for all)
            header_row: Row number containing headers (0-indexed)
            skip_rows: Number of rows to skip at start
            use_columns: Specific columns to extract
            dtype: Column data types
            chunk_size: Process in chunks for large files

        Returns:
            Dictionary with sheet names as keys
        """
        import pandas as pd
        import openpyxl

        excel_file = io.BytesIO(content)
        result = {}

        try:
            # Get sheet names
            workbook = openpyxl.load_workbook(excel_file, read_only=True, data_only=True)
            all_sheets = workbook.sheetnames
            workbook.close()

            # Determine which sheets to process
            sheets_to_process = sheet_names if sheet_names else all_sheets

            excel_file.seek(0)

            for sheet_name in sheets_to_process:
                if sheet_name not in all_sheets:
                    logger.warning(f"Sheet not found: {sheet_name}")
                    continue

                try:
                    # Read sheet with pandas
                    if chunk_size:
                        df = self._read_in_chunks(
                            excel_file, sheet_name, header_row,
                            skip_rows, chunk_size
                        )
                    else:
                        df = pd.read_excel(
                            excel_file,
                            sheet_name=sheet_name,
                            header=header_row,
                            skiprows=skip_rows,
                            usecols=use_columns,
                            dtype=dtype
                        )

                    excel_file.seek(0)

                    # Process the dataframe
                    sheet_data = self._process_dataframe(df)

                    # Get cell formatting info
                    formatting = await self._get_cell_formatting(content, sheet_name)

                    result[sheet_name] = {
                        "data": sheet_data["data"],
                        "columns": sheet_data["columns"],
                        "dtypes": sheet_data["dtypes"],
                        "row_count": sheet_data["row_count"],
                        "null_counts": sheet_data["null_counts"],
                        "formatting": formatting
                    }

                except Exception as e:
                    logger.error(f"Error processing sheet {sheet_name}", error=str(e))
                    result[sheet_name] = {
                        "error": str(e),
                        "data": [],
                        "columns": []
                    }

            logger.info(
                "Excel extraction completed",
                sheets_processed=len(result),
                total_sheets=len(all_sheets)
            )

        except Exception as e:
            logger.error("Excel extraction failed", error=str(e))
            raise

        return result

    def _read_in_chunks(
        self,
        file: io.BytesIO,
        sheet_name: str,
        header_row: int,
        skip_rows: int,
        chunk_size: int
    ):
        """Read Excel file in chunks for memory efficiency."""
        import pandas as pd

        chunks = []
        for chunk in pd.read_excel(
            file,
            sheet_name=sheet_name,
            header=header_row,
            skiprows=skip_rows,
            chunksize=chunk_size
        ):
            chunks.append(chunk)

        return pd.concat(chunks, ignore_index=True)

    def _process_dataframe(self, df) -> Dict[str, Any]:
        """
        Process pandas DataFrame into structured format.

        Args:
            df: pandas DataFrame

        Returns:
            Processed data dictionary
        """
        import pandas as pd
        import numpy as np

        # Handle merged cells (NaN forward fill)
        df = df.fillna(method='ffill', axis=0)

        # Infer better dtypes
        df = df.infer_objects()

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

        # Get column info
        columns = [str(col) for col in df.columns.tolist()]
        dtypes = {str(k): str(v) for k, v in df.dtypes.to_dict().items()}
        null_counts = {str(k): int(v) for k, v in df.isnull().sum().to_dict().items()}

        return {
            "data": cleaned_records,
            "columns": columns,
            "dtypes": dtypes,
            "row_count": len(df),
            "null_counts": null_counts
        }

    async def _get_cell_formatting(
        self,
        content: bytes,
        sheet_name: str
    ) -> Dict[str, Any]:
        """
        Get cell formatting information.

        Args:
            content: Excel file content
            sheet_name: Sheet name

        Returns:
            Formatting information
        """
        import openpyxl

        try:
            wb = openpyxl.load_workbook(io.BytesIO(content), data_only=False)
            ws = wb[sheet_name]

            # Get merged cells
            merged_ranges = [str(r) for r in ws.merged_cells.ranges]

            # Get conditional formatting
            conditional_formats = []
            for cf in ws.conditional_formatting:
                conditional_formats.append({
                    "range": str(cf.sqref),
                    "rules_count": len(cf.cfRule)
                })

            # Get comments
            comments = []
            for row in ws.iter_rows():
                for cell in row:
                    if cell.comment:
                        comments.append({
                            "cell": cell.coordinate,
                            "author": cell.comment.author,
                            "text": cell.comment.text
                        })

            wb.close()

            return {
                "merged_cells": merged_ranges,
                "conditional_formatting": conditional_formats,
                "comments": comments
            }

        except Exception as e:
            logger.warning("Could not extract formatting", error=str(e))
            return {}

    async def extract_formulas(
        self,
        content: bytes,
        sheet_name: Optional[str] = None
    ) -> Dict[str, List[Dict[str, str]]]:
        """
        Extract formulas from Excel file.

        Args:
            content: Excel file content
            sheet_name: Specific sheet (None for all)

        Returns:
            Dictionary of formulas by sheet
        """
        import openpyxl

        wb = openpyxl.load_workbook(io.BytesIO(content), data_only=False)
        result = {}

        sheets = [sheet_name] if sheet_name else wb.sheetnames

        for sheet in sheets:
            if sheet not in wb.sheetnames:
                continue

            ws = wb[sheet]
            formulas = []

            for row in ws.iter_rows():
                for cell in row:
                    if cell.value and isinstance(cell.value, str) and cell.value.startswith('='):
                        formulas.append({
                            "cell": cell.coordinate,
                            "formula": cell.value
                        })

            result[sheet] = formulas

        wb.close()
        return result
