from __future__ import annotations

import re
from functools import lru_cache
from typing import Iterable, List, Optional, Tuple

import pandas as pd
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.engine import Engine


@lru_cache(maxsize=8)
def get_engine(database_url: str) -> Engine:
    if not database_url:
        raise ValueError("database_url is required")
    engine = create_engine(database_url, pool_pre_ping=True)
    return engine


def test_connection(engine: Engine) -> Tuple[bool, Optional[str]]:
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return True, None
    except Exception as exc:  # pragma: no cover - safety net in dashboards
        return False, str(exc)


def list_schemas(engine: Engine) -> List[str]:
    try:
        inspector = inspect(engine)
        schemas = inspector.get_schema_names()
        # Hide internal schemas for common DBs
        hidden = {"information_schema", "pg_catalog", "pg_toast"}
        return [s for s in schemas if s not in hidden]
    except Exception:
        return []


def list_tables(engine: Engine, schema: Optional[str] = None) -> List[str]:
    inspector = inspect(engine)
    try:
        table_names = inspector.get_table_names(schema=schema)
        # Include views too for exploration
        view_names = inspector.get_view_names(schema=schema)
        names = list(dict.fromkeys(table_names + view_names))
        if schema:
            return [f"{schema}.{n}" for n in names]
        return names
    except Exception:
        return []


def get_columns(engine: Engine, table: str) -> List[dict]:
    schema, table_name = split_schema_table(table)
    inspector = inspect(engine)
    return inspector.get_columns(table_name, schema=schema)


def get_table_preview(engine: Engine, table: str, limit: int = 50) -> pd.DataFrame:
    schema, table_name = split_schema_table(table)
    qp = engine.dialect.identifier_preparer
    fqtn = f"{qp.quote_schema(schema) + '.' if schema else ''}{qp.quote(table_name)}"
    sql = f"SELECT * FROM {fqtn} LIMIT {int(limit)}"
    with engine.connect() as conn:
        return pd.read_sql(sql, conn)


def run_query_df(engine: Engine, sql: str) -> pd.DataFrame:
    with engine.connect() as conn:
        return pd.read_sql(sql, conn)


def split_schema_table(ident: str) -> Tuple[Optional[str], str]:
    if ident is None:
        raise ValueError("ident is required")
    if "." in ident:
        schema, table = ident.split(".", 1)
        return (schema or None), table
    return None, ident


_NUMERIC_RX = re.compile(r"int|numeric|decimal|double|real|float", re.I)
_DATETIME_RX = re.compile(r"date|time|timestamp", re.I)


def classify_columns(columns: Iterable[dict]) -> Tuple[List[str], List[str], List[str]]:
    numeric: List[str] = []
    datetime: List[str] = []
    categorical: List[str] = []
    for col in columns:
        name = str(col.get("name"))
        type_str = str(col.get("type"))
        if _NUMERIC_RX.search(type_str):
            numeric.append(name)
        elif _DATETIME_RX.search(type_str):
            datetime.append(name)
        else:
            categorical.append(name)
    return numeric, datetime, categorical


def build_agg_query(
    engine: Engine,
    table: str,
    group_by: Optional[str],
    agg: str,
    agg_col: Optional[str],
    where_clause: Optional[str],
    limit: int = 500,
) -> str:
    """Generate a simple aggregation query portable across common SQL dialects."""
    schema, table_name = split_schema_table(table)
    qp = engine.dialect.identifier_preparer
    fqtn = f"{qp.quote_schema(schema) + '.' if schema else ''}{qp.quote(table_name)}"

    select_parts: List[str] = []
    group_parts: List[str] = []

    if group_by:
        select_parts.append(f"{qp.quote(group_by)} AS group_key")
        group_parts.append(f"{qp.quote(group_by)}")

    agg_upper = agg.upper()
    if agg_upper == "COUNT":
        select_parts.append("COUNT(*) AS metric")
    else:
        if not agg_col:
            raise ValueError("agg_col is required for non-COUNT aggregations")
        select_parts.append(f"{agg_upper}({qp.quote(agg_col)}) AS metric")

    where_sql = f" WHERE {where_clause}" if where_clause else ""
    group_sql = f" GROUP BY {', '.join(group_parts)}" if group_parts else ""

    sql = f"SELECT {', '.join(select_parts)} FROM {fqtn}{where_sql}{group_sql} ORDER BY metric DESC LIMIT {int(limit)}"
    return sql
