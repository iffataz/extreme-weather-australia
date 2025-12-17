from __future__ import annotations

import logging
from typing import List, Optional

from sqlalchemy import text
from sqlalchemy.engine import Engine

from aidr_scraper.storage import get_engine

logger = logging.getLogger(__name__)


def _dialect(engine: Engine) -> str:
    return engine.dialect.name


def _monthly_events_sql(dialect: str) -> str:
    # if dialect == 'sqlite':
    #     return (
    #         "SELECT strftime('%Y-%m', start_date) AS year_month, "
    #         "COALESCE(region, 'Unspecified') AS region, "
    #         "COUNT(*) AS events "
    #         "FROM aidr_disaster_events "
    #         "WHERE start_date >= date('now', '-12 months') "
    #         "GROUP BY year_month, region "
    #         "ORDER BY year_month, region"
    #     )
    return (
        "SELECT to_char(start_date, 'YYYY-MM') AS year_month, "
        "COALESCE(region, 'Unspecified') AS region, "
        "COUNT(*) AS events "
        "FROM aidr_disaster_events "
        "WHERE start_date >= (CURRENT_DATE - INTERVAL '12 months') "
        "GROUP BY year_month, region "
        "ORDER BY year_month, region"
    )


def _annual_losses_sql(dialect: str) -> str:
    if dialect == 'sqlite':
        return (
            "SELECT strftime('%Y', start_date) AS year, "
            "COALESCE(region, 'Unspecified') AS region, "
            "SUM(insurance_cost) AS total_insurance_cost "
            "FROM aidr_disaster_events "
            "WHERE start_date >= date('now', '-5 years') "
            "GROUP BY year, region "
            "ORDER BY year, region"
        )
    return (
        "SELECT to_char(start_date, 'YYYY') AS year, "
        "COALESCE(region, 'Unspecified') AS region, "
        "SUM(insurance_cost) AS total_insurance_cost "
        "FROM aidr_disaster_events "
        "WHERE start_date >= (CURRENT_DATE - INTERVAL '5 years') "
        "GROUP BY year, region "
        "ORDER BY year, region"
    )


def _top_event_sql(dialect: str) -> str:
    if dialect == 'sqlite':
        return (
            "WITH scoped AS ("
            "  SELECT strftime('%Y', start_date) AS year, "
            "         COALESCE(region, 'Unspecified') AS region, "
            "         title, resource_id, start_date, insurance_cost, deaths, injuries, "
            "         ROW_NUMBER() OVER ("
            "           PARTITION BY COALESCE(region, 'Unspecified'), strftime('%Y', start_date) "
            "           ORDER BY insurance_cost DESC, deaths DESC, injuries DESC, start_date DESC"
            "         ) AS rn "
            "  FROM aidr_disaster_events "
            "  WHERE start_date >= date('now', '-5 years')"
            ") "
            "SELECT year, region, title, resource_id, start_date, insurance_cost, deaths, injuries "
            "FROM scoped WHERE rn = 1 "
            "ORDER BY year, region"
        )
    return (
        "WITH scoped AS ("
        "  SELECT to_char(start_date, 'YYYY') AS year, "
        "         COALESCE(region, 'Unspecified') AS region, "
        "         title, resource_id, start_date, insurance_cost, deaths, injuries, "
        "         ROW_NUMBER() OVER ("
        "           PARTITION BY COALESCE(region, 'Unspecified'), to_char(start_date, 'YYYY') "
        "           ORDER BY insurance_cost DESC NULLS LAST, deaths DESC, injuries DESC, start_date DESC"
        "         ) AS rn "
        "  FROM aidr_disaster_events "
        "  WHERE start_date >= (CURRENT_DATE - INTERVAL '5 years')"
        ") "
        "SELECT year, region, title, resource_id, start_date, insurance_cost, deaths, injuries "
        "FROM scoped WHERE rn = 1 "
        "ORDER BY year, region"
    )


def _hazard_counts_sql(dialect: str) -> str:
    return (
        "SELECT COALESCE(category, 'Unspecified') AS category, COUNT(*) AS events "
        "FROM aidr_disaster_events "
        "GROUP BY category "
        "ORDER BY events DESC"
    )


def _persist_table(engine: Engine, table_name: str, rows: List[dict]) -> None:
    """Create/replace a simple analytics table with the given rows."""
    with engine.begin() as conn:
        if not rows:
            conn.execute(text(f"CREATE TABLE IF NOT EXISTS {table_name} (placeholder TEXT)"))
            conn.execute(text(f"TRUNCATE TABLE {table_name}")) if engine.dialect.name == 'postgresql' else conn.execute(text(f"DELETE FROM {table_name}"))
            return

        columns = rows[0].keys()
        col_defs = ", ".join(f"{col} TEXT" for col in columns)
        conn.execute(text(f"CREATE TABLE IF NOT EXISTS {table_name} ({col_defs})"))
        if engine.dialect.name == 'postgresql':
            conn.execute(text(f"TRUNCATE TABLE {table_name}"))
        else:
            conn.execute(text(f"DELETE FROM {table_name}"))
        insert_cols = ", ".join(columns)
        placeholders = ", ".join(f":{col}" for col in columns)
        conn.execute(text(f"INSERT INTO {table_name} ({insert_cols}) VALUES ({placeholders})"), rows)


def monthly_events_by_state_last_year(engine: Optional[Engine] = None) -> List[dict]:
    eng = engine or get_engine()
    sql = _monthly_events_sql(_dialect(eng))
    with eng.connect() as conn:
        rows = conn.execute(text(sql)).mappings().all()
    return [dict(row) for row in rows]


def annual_losses_by_state_last_five_years(engine: Optional[Engine] = None) -> List[dict]:
    eng = engine or get_engine()
    sql = _annual_losses_sql(_dialect(eng))
    with eng.connect() as conn:
        rows = conn.execute(text(sql)).mappings().all()
    return [dict(row) for row in rows]


def most_significant_event_per_state_year(engine: Optional[Engine] = None) -> List[dict]:
    eng = engine or get_engine()
    sql = _top_event_sql(_dialect(eng))
    with eng.connect() as conn:
        rows = conn.execute(text(sql)).mappings().all()
    return [dict(row) for row in rows]


def events_per_hazard_type(engine: Optional[Engine] = None) -> List[dict]:
    eng = engine or get_engine()
    sql = _hazard_counts_sql(_dialect(eng))
    with eng.connect() as conn:
        rows = conn.execute(text(sql)).mappings().all()
    return [dict(row) for row in rows]
