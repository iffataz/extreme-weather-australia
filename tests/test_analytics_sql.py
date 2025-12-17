from datetime import datetime, timedelta, timezone

from sqlalchemy import create_engine

from aidr_scraper.analytics_sql import (
    annual_losses_by_state_last_five_years,
    events_per_hazard_type,
    monthly_events_by_state_last_year,
    most_significant_event_per_state_year,
)
from aidr_scraper.storage import events, metadata


def _setup_engine_with_data():
    """Create an in-memory SQLite DB populated with sample events."""
    eng = create_engine('sqlite:///:memory:', future=True)
    metadata.create_all(eng)

    now = datetime.now(timezone.utc).replace(tzinfo=None)
    recent_30 = now - timedelta(days=30)
    recent_60 = now - timedelta(days=60)
    within_5yrs = now - timedelta(days=400)  # outside last 12 months, inside last 5 years
    within_5yrs_same_year = within_5yrs + timedelta(days=10)  # same year as within_5yrs
    old_6yrs = now - timedelta(days=6 * 365)

    sample = [
        {
            'resource_id': 1,
            'title': 'Flood Recent NSW',
            'category': 'Flood',
            'region': 'NSW',
            'start_date': recent_30,
            'insurance_cost': 100,
            'deaths': 0,
            'injuries': 1,
        },
        {
            'resource_id': 2,
            'title': 'Storm Big NSW',
            'category': 'Storm',
            'region': 'NSW',
            'start_date': within_5yrs,
            'insurance_cost': 300,
            'deaths': 1,
            'injuries': 0,
        },
        {
            'resource_id': 3,
            'title': 'Flood Smaller NSW',
            'category': 'Flood',
            'region': 'NSW',
            'start_date': within_5yrs_same_year,
            'insurance_cost': 120,
            'deaths': 0,
            'injuries': 0,
        },
        {
            'resource_id': 4,
            'title': 'Hail Recent VIC',
            'category': 'Hail',
            'region': 'VIC',
            'start_date': recent_60,
            'insurance_cost': 50,
            'deaths': 0,
            'injuries': 0,
        },
        {
            'resource_id': 5,
            'title': 'Hail Old VIC',
            'category': 'Hail',
            'region': 'VIC',
            'start_date': old_6yrs,
            'insurance_cost': 75,
            'deaths': 0,
            'injuries': 0,
        },
    ]

    with eng.begin() as conn:
        conn.execute(events.insert(), sample)
    return eng, {
        'recent_30': recent_30,
        'recent_60': recent_60,
        'within_5yrs': within_5yrs,
    }


def test_monthly_events_by_state_last_year():
    eng, ctx = _setup_engine_with_data()
    rows = monthly_events_by_state_last_year(eng)
    months = {row['year_month']: row['region'] for row in rows}

    assert months[ctx['recent_30'].strftime('%Y-%m')] == 'NSW'
    assert months[ctx['recent_60'].strftime('%Y-%m')] == 'VIC'
    # Only two rows inside 12 months
    assert len(rows) == 2


def test_annual_losses_by_state_last_five_years():
    eng, ctx = _setup_engine_with_data()
    rows = annual_losses_by_state_last_five_years(eng)
    # Aggregate totals for NSW within last 5 years (resource_id 1,2,3)
    nsw_year = ctx['within_5yrs'].strftime('%Y')
    nsw_recent_year = ctx['recent_30'].strftime('%Y')
    totals = {(row['year'], row['region']): row['total_insurance_cost'] for row in rows}
    assert totals[(nsw_year, 'NSW')] == 420
    assert totals[(nsw_recent_year, 'NSW')] == 100
    # VIC has only one event inside 5 years
    vic_year = ctx['recent_60'].strftime('%Y')
    assert totals[(vic_year, 'VIC')] == 50
    # Old VIC event outside 5 years should not appear
    assert all(row['total_insurance_cost'] != 75 for row in rows)


def test_most_significant_event_per_state_year():
    eng, ctx = _setup_engine_with_data()
    rows = most_significant_event_per_state_year(eng)
    by_state_year = {(row['region'], row['year']): row for row in rows}
    nsw_year = ctx['within_5yrs'].strftime('%Y')
    nsw_recent_year = ctx['recent_30'].strftime('%Y')
    vic_year = ctx['recent_60'].strftime('%Y')

    assert by_state_year[('NSW', nsw_year)]['title'] == 'Storm Big NSW'
    assert by_state_year[('NSW', nsw_recent_year)]['title'] == 'Flood Recent NSW'
    assert by_state_year[('VIC', vic_year)]['title'] == 'Hail Recent VIC'
    # Resource outside 5 years should be ignored
    assert all(row['region'] != 'VIC' or row['title'] != 'Hail Old VIC' for row in rows)


def test_events_per_hazard_type_counts_all():
    eng, _ = _setup_engine_with_data()
    rows = events_per_hazard_type(eng)
    counts = {row['category']: row['events'] for row in rows}
    assert counts['Flood'] == 2
    assert counts['Storm'] == 1
    assert counts['Hail'] == 2
