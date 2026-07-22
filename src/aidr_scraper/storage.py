from __future__ import annotations

import logging
import os
from pathlib import Path
from typing import Iterable, List, Optional

from sqlalchemy import (
    BigInteger,
    Column,
    DateTime,
    Float,
    Integer,
    MetaData,
    String,
    Table,
    Text,
    create_engine,
    make_url,
    text,
)
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.engine import Engine

logger = logging.getLogger(__name__)

# Local SQLite file used when no DATABASE_URL is configured. This lets anyone
# clone the repo and run the full pipeline without provisioning Postgres.
DEFAULT_DATABASE_URL = 'sqlite:///data/aidr.db'

metadata = MetaData()

events = Table(
    'aidr_disaster_events',
    metadata,
    Column('aidr_id', Integer, primary_key=True, autoincrement=True),
    Column('resource_id', Integer, nullable=False, unique=True),
    Column('title', String, nullable=False),
    Column('category', String, nullable=True, index=True),
    Column('region', String, nullable=True, index=True),
    Column('location', String, nullable=True),
    Column('latitude', Float, nullable=True),
    Column('longitude', Float, nullable=True),
    Column('start_date', DateTime, nullable=True, index=True),
    Column('end_date', DateTime, nullable=True),
    Column('url', String, nullable=True),
    Column('summary', Text, nullable=True),
    Column('deaths', Integer, nullable=False, default=0),
    Column('injuries', Integer, nullable=False, default=0),
    Column('insurance_cost', BigInteger, nullable=False, default=0),
    Column('homes_destroyed', BigInteger, nullable=False, default=0),
    Column('businesses_destroyed', BigInteger, nullable=False, default=0),
    Column('last_updated', DateTime, nullable=True, index=True),
)

def get_engine(database_url: Optional[str] = None) -> Engine:
    db_url = database_url or os.getenv('DATABASE_URL') or DEFAULT_DATABASE_URL
    url = make_url(db_url)
    # For a file-backed SQLite DB, make sure the parent directory exists first.
    if url.drivername.startswith('sqlite') and url.database and url.database != ':memory:':
        Path(url.database).parent.mkdir(parents=True, exist_ok=True)
    engine = create_engine(db_url, future=True)
    return engine

def init_db(engine: Optional[Engine] = None) -> Engine:
    eng = engine or get_engine()
    metadata.create_all(eng)
    logger.info('Database ensured at %s', eng.url)
    return eng

def upsert_events(records: Iterable, engine: Optional[Engine] = None) -> int:
    """Insert-or-update events, deduping on aidr_id."""
    eng = engine or get_engine()
    payload: List[dict] = []
    for record in records:
        data = record if isinstance(record, dict) else getattr(record, '__dict__', {})
        if not data:
            continue
        data = {k: v for k, v in data.items() if not k.startswith('_')}
        # Let the database assign the primary key; drop aidr_id when not provided.
        if data.get('aidr_id') is None:
            data.pop('aidr_id', None)
        payload.append(data)

    if not payload:
        return 0

    dialect = eng.dialect.name
    logger.info('Upserting %d events into %s', len(payload), eng.url)

    # Columns refreshed when a row with the same resource_id already exists.
    updatable_columns = [
        'title', 'category', 'region', 'location', 'latitude', 'longitude',
        'start_date', 'end_date', 'url', 'summary', 'deaths', 'injuries',
        'insurance_cost', 'homes_destroyed', 'businesses_destroyed', 'last_updated',
    ]

    if dialect == 'postgresql':
        insert_stmt = pg_insert(events)
    elif dialect == 'sqlite':
        insert_stmt = sqlite_insert(events)
    else:
        raise RuntimeError(f'Unsupported dialect for this project: {dialect}')

    stmt = insert_stmt.values(payload)
    stmt = stmt.on_conflict_do_update(
        index_elements=[events.c.resource_id],
        set_={col: getattr(stmt.excluded, col) for col in updatable_columns},
    )

    with eng.begin() as conn:
        result = conn.execute(stmt)
        affected = result.rowcount or 0
        if dialect == 'postgresql':
            # Belt-and-suspenders dedup on Postgres (the resource_id UNIQUE
            # constraint already prevents duplicates; SQLite relies on it alone).
            conn.execute(
                text(
                    "DELETE FROM aidr_disaster_events a USING aidr_disaster_events b "
                    "WHERE a.ctid < b.ctid AND a.resource_id = b.resource_id"
                )
            )
    return affected
