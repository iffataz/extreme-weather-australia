from __future__ import annotations

import logging
from typing import List, Optional

from sqlalchemy import text
from sqlalchemy.engine import Engine

from aidr_scraper.storage import get_engine

logger = logging.getLogger(__name__)

def category_counts(engine: Optional[Engine] = None) -> List[dict]:
    eng = engine or get_engine()
    with eng.connect() as conn:
        rows = conn.execute(
            text(
                'SELECT category, COUNT(*) AS count '
                'FROM aidr_disaster_events '
                'GROUP BY category '
                'ORDER BY count DESC'
            )
        ).mappings().all()
    return [dict(row) for row in rows]

def refresh_materialized_views(engine: Optional[Engine] = None) -> None:
    """Create/refresh a simple materialized table for category counts."""
    eng = engine or get_engine()
    with eng.begin() as conn:
        conn.execute(
            text(
                'CREATE TABLE IF NOT EXISTS event_counts_by_category (category TEXT, count INTEGER)'
            )
        )
        conn.execute(text('DELETE FROM event_counts_by_category'))
        conn.execute(
            text(
                'INSERT INTO event_counts_by_category (category, count) '
                'SELECT category, COUNT(*) FROM aidr_disaster_events GROUP BY category'
            )
        )
    logger.info('Refreshed materialized view: event_counts_by_category')
