import re
import json
import logging
import pandas as pd
from sqlalchemy import Table, Column, Integer, Float, Boolean, String, DateTime, MetaData, text
from sqlalchemy.engine import Engine
from typing import Dict, Tuple, Any

logger = logging.getLogger("app.agents.ingestion")

class DataIngestionAgent:
    def __init__(self, engine: Engine):
        self.engine = engine
        self.metadata = MetaData()

    def sanitize_column_name(self, name: str) -> str:
        """Sanitize column names to be safe for SQL queries."""
        # Replace non-alphanumeric with underscores, convert to lowercase
        sanitized = re.sub(r'[^a-zA-Z0-9_]', '_', str(name).strip())
        sanitized = re.sub(r'_+', '_', sanitized)
        sanitized = sanitized.lower().strip('_')
        # If starts with a digit, prefix with col_
        if sanitized and sanitized[0].isdigit():
            sanitized = f"col_{sanitized}"
        # Fallback for empty names
        if not sanitized:
            sanitized = "column"
        return sanitized

    def infer_sql_type(self, series: pd.Series) -> Tuple[Any, str]:
        """Infer SQLAlchemy type and string representation for a Pandas Series."""
        col_type = series.dtype
        
        # Try parsing dates
        if pd.api.types.is_datetime64_any_dtype(col_type):
            return DateTime, "TIMESTAMP"
            
        if pd.api.types.is_integer_dtype(col_type):
            return Integer, "INTEGER"
            
        if pd.api.types.is_float_dtype(col_type):
            return Float, "DOUBLE PRECISION"
            
        if pd.api.types.is_bool_dtype(col_type):
            return Boolean, "BOOLEAN"
            
        # Try parsing dates from string column
        if pd.api.types.is_object_dtype(col_type):
            # Check if all non-null values match a date pattern
            non_nulls = series.dropna()
            if not non_nulls.empty and len(non_nulls) > 0:
                is_date = True
                quarter_pattern = re.compile(r'^\s*\d{4}[-_ ]?q[1-4]\s*$', re.IGNORECASE)
                for val in non_nulls.head(100):  # Check sample
                    # Quarter labels like "2023-Q1" parse as dates in pandas
                    # but should remain strings for grouping/forecasting.
                    if isinstance(val, str) and quarter_pattern.match(val):
                        is_date = False
                        break
                    try:
                        pd.to_datetime(val)
                    except (ValueError, TypeError):
                        is_date = False
                        break
                if is_date:
                    return DateTime, "TIMESTAMP"

        # Fallback to String
        return String(255), "VARCHAR(255)"

    def ingest_file(self, filepath: str, filename: str) -> Tuple[str, int, Dict[str, str]]:
        """
        Ingest CSV/Excel, infer schema, create table, load data.
        Returns:
            table_name (str), row_count (int), schema_info (dict of col -> type)
        """
        # Determine file type and load into pandas
        if filename.endswith('.xlsx') or filename.endswith('.xls'):
            df = pd.read_excel(filepath)
        else:
            df = pd.read_csv(filepath)

        row_count = len(df)
        logger.info(f"Loaded file {filename} with {row_count} rows.")

        # Sanitize column headers
        original_cols = df.columns.tolist()
        sanitized_cols = [self.sanitize_column_name(c) for c in original_cols]
        
        # Deduplicate names if any
        seen = {}
        deduped_cols = []
        for col in sanitized_cols:
            if col in seen:
                seen[col] += 1
                deduped_cols.append(f"{col}_{seen[col]}")
            else:
                seen[col] = 0
                deduped_cols.append(col)
        
        df.columns = deduped_cols
        logger.info(f"Sanitized columns: {dict(zip(original_cols, deduped_cols))}")

        # Create safe table name based on filename
        base_name = re.sub(r'[^a-zA-Z0-9]', '_', filename.split('.')[0]).lower()
        table_name = f"data_{base_name}_{int(pd.Timestamp.now().timestamp())}"

        # Build schema definitions and infer types
        schema_info = {}
        columns_to_create = []
        
        # Primary key column
        columns_to_create.append(Column("id", Integer, primary_key=True, autoincrement=True))
        
        for col in df.columns:
            # Parse dates if inferred
            sa_type, type_str = self.infer_sql_type(df[col])
            schema_info[col] = type_str
            columns_to_create.append(Column(col, sa_type, nullable=True))
            
            # If the column was inferred as date, convert the series to datetime
            if sa_type == DateTime:
                df[col] = pd.to_datetime(df[col], errors='coerce')

        # Define and create table
        table = Table(table_name, self.metadata, *columns_to_create)
        self.metadata.create_all(self.engine)
        logger.info(f"Created table '{table_name}' in the database.")

        # Insert data
        # Note: we use standard pandas to_sql with if_exists='append'
        # to write to the table we just created.
        # Use chunksize for efficiency on larger datasets.
        # We need to ensure we don't write the 'id' column since it's autoincremented.
        # But SQLite and PostgreSQL handles this nicely if we don't pass it.
        df.to_sql(
            table_name,
            con=self.engine,
            if_exists='append',
            index=False,
            chunksize=1000
        )
        logger.info(f"Loaded {row_count} rows into '{table_name}'.")

        return table_name, row_count, schema_info
