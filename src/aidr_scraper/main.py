from __future__ import annotations

import logging
from pathlib import Path
from typing import Optional

import pandas as pd
import typer
from dotenv import load_dotenv

from aidr_scraper.analytics_sql import (
    annual_losses_by_state_last_five_years,
    events_per_hazard_type,
    monthly_events_by_state_last_year,
    most_significant_event_per_state_year,
    _persist_table,
)
from aidr_scraper.fetch import fetch_events
from aidr_scraper.normalize import asdict_events, normalize_events
from aidr_scraper.storage import get_engine, init_db, upsert_events
from aidr_scraper.transform import category_counts, refresh_materialized_views
from aidr_scraper.visualize import generate_charts

load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(name)s: %(message)s',
)

app = typer.Typer(help='AIDR scraper CLI')

@app.command()
def scrape(
    start_year: int = typer.Option(2005, help='Starting year for search'),
    end_year: int = typer.Option(2025, help='Ending year for search'),
    database_url: Optional[str] = typer.Option(None, '--database-url', help='SQLAlchemy database URL'),
):
    """Fetch events from the AIDR API and store them."""
    engine = init_db(get_engine(database_url))
    raw = fetch_events(start_year=start_year, end_year=end_year)
    normalized = normalize_events(raw)
    stored = upsert_events(asdict_events(normalized), engine=engine)
    typer.echo(f'Stored {stored} events')

@app.command()
def analytics(database_url: Optional[str] = typer.Option(None, '--database-url', help='SQLAlchemy database URL')):
    engine = get_engine(database_url)
    rows = category_counts(engine)
    if not rows:
        typer.echo('No data yet. Run scrape first.')
        raise typer.Exit(code=1)
    typer.echo('Events by category:')
    for row in rows:
        cat = row.get('category') or 'Unspecified'
        typer.echo(f"- {cat}: {row.get('count')}")

@app.command('sample-csv')
def sample_csv(
    start_year: int = typer.Option(2005, help='Starting year for search'),
    end_year: int = typer.Option(2025, help='Ending year for search'),
    limit: int = typer.Option(5, help='Number of rows to show'),
    output: Optional[str] = typer.Option(None, '--output', '-o', help='Optional CSV path to write'),
):
    """Fetch events and emit a small CSV preview (defaults to stdout)."""
    raw = fetch_events(start_year=start_year, end_year=end_year)
    normalized = normalize_events(raw)
    df = pd.DataFrame(asdict_events(normalized))
    # enforce curated column order
    columns = [
        'aidr_id',
        'resource_id',
        'title',
        'category',
        'region',
        'location',
        'latitude',
        'longitude',
        'start_date',
        'end_date',
        'url',
        'summary',
        'deaths',
        'injuries',
        'insurance_cost',
        'homes_destroyed',
        'businesses_destroyed',
        'last_updated',
    ]
    df = df[columns].head(limit)
    if output:
        out_path = Path(output)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        df.to_csv(out_path, index=False)
        typer.echo(f'Wrote {len(df)} rows to {out_path}')
    else:
        typer.echo(df.to_csv(index=False).rstrip())

@app.command()
def charts(
    database_url: Optional[str] = typer.Option(None, '--database-url', help='SQLAlchemy database URL'),
    output_dir: str = typer.Option('charts', '--output-dir', '-o', help='Directory for PNG output'),
):
    """Render chart images (PNG) from the stored events."""
    engine = get_engine(database_url)
    paths = generate_charts(engine, Path(output_dir))
    if not paths:
        typer.echo('No data yet. Run scrape first.')
        raise typer.Exit(code=1)
    typer.echo(f'Wrote {len(paths)} charts to {output_dir}/')
    for path in paths:
        typer.echo(f'  {path}')

@app.command('refresh-views')
def refresh_views(database_url: Optional[str] = typer.Option(None, '--database-url', help='SQLAlchemy database URL')):
    engine = get_engine(database_url)
    refresh_materialized_views(engine)
    typer.echo('Materialized views refreshed')

@app.command('analytics-sql')
def analytics_sql(
    database_url: Optional[str] = typer.Option(None, '--database-url', help='SQLAlchemy database URL'),
):
    """Run the requested analytics directly in SQL and print results."""
    engine = get_engine(database_url)
    sections = [
        ('Monthly events by state (last 12 months)', monthly_events_by_state_last_year, 'analytics_monthly_events_by_region'),
        ('Annual financial losses by state (last 5 years)', annual_losses_by_state_last_five_years, 'analytics_annual_losses_by_region'),
        ('Most significant event per year per region (last 5 years)', most_significant_event_per_state_year, 'analytics_top_event_per_region_year'),
        ('Events per hazard type', events_per_hazard_type, 'analytics_events_per_hazard'),
    ]

    for title, func, table_name in sections:
        typer.echo(title)
        rows = func(engine)
        _persist_table(engine, table_name, rows)
        if not rows:
            typer.echo('  (no data)')
            typer.echo()
            continue
        for row in rows:
            typer.echo(f"  {row}")
        typer.echo()

if __name__ == '__main__':
    app()
