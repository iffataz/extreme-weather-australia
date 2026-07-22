from datetime import datetime

from sqlalchemy import create_engine, func, select

from aidr_scraper.storage import events, metadata, upsert_events


def _engine():
    eng = create_engine('sqlite:///:memory:', future=True)
    metadata.create_all(eng)
    return eng


def _record(resource_id: int, title: str) -> dict:
    return {
        'resource_id': resource_id,
        'title': title,
        'category': 'Flood',
        'region': 'NSW',
        'start_date': datetime(2024, 1, 1),
        'deaths': 0,
        'injuries': 0,
        'insurance_cost': 100,
    }


def _count(engine) -> int:
    with engine.connect() as conn:
        return conn.execute(select(func.count()).select_from(events)).scalar_one()


def test_upsert_is_idempotent_on_sqlite():
    eng = _engine()
    upsert_events([_record(1, 'Flood A')], engine=eng)
    upsert_events([_record(1, 'Flood A')], engine=eng)
    assert _count(eng) == 1  # same resource_id must not duplicate


def test_upsert_updates_existing_row():
    eng = _engine()
    upsert_events([_record(1, 'Original title')], engine=eng)
    upsert_events([_record(1, 'Corrected title')], engine=eng)

    with eng.connect() as conn:
        title = conn.execute(select(events.c.title).where(events.c.resource_id == 1)).scalar_one()
    assert title == 'Corrected title'
    assert _count(eng) == 1


def test_upsert_inserts_distinct_records():
    eng = _engine()
    upsert_events([_record(1, 'A'), _record(2, 'B')], engine=eng)
    assert _count(eng) == 2
