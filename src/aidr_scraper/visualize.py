"""Generate chart images from the stored disaster-event data.

Each chart answers a single "how much / how many" question, so every chart is a
single-series magnitude view: one hue, direct value labels, a recessive grid,
and no legend. Reading the whole (small) table into pandas keeps the
aggregations dialect-agnostic across SQLite and Postgres.
"""
from __future__ import annotations

import logging
from pathlib import Path
from typing import Optional

import matplotlib

matplotlib.use('Agg')  # headless: render to files, never open a window
import matplotlib.pyplot as plt
import pandas as pd
from sqlalchemy import text
from sqlalchemy.engine import Engine

from aidr_scraper.storage import get_engine

logger = logging.getLogger(__name__)

# Validated light-surface palette (see data-viz design defaults).
SURFACE = '#fcfcfb'
INK = '#0b0b0b'
INK_SECONDARY = '#52514e'
MUTED = '#898781'
GRID = '#e1e0d9'
BLUE = '#2a78d6'

DEFAULT_OUTPUT_DIR = Path('charts')


def _load_events(engine: Engine) -> pd.DataFrame:
    with engine.connect() as conn:
        df = pd.read_sql_query(text('SELECT * FROM aidr_disaster_events'), conn)
    if df.empty:
        return df
    df['start_date'] = pd.to_datetime(df['start_date'], errors='coerce')
    df['year'] = df['start_date'].dt.year
    df['region'] = df['region'].fillna('Unspecified')
    df['category'] = df['category'].fillna('Unspecified')
    return df


def _new_axes(title: str, subtitle: str):
    fig, ax = plt.subplots(figsize=(8, 4.5), dpi=150)
    fig.patch.set_facecolor(SURFACE)
    ax.set_facecolor(SURFACE)
    for spine in ('top', 'right'):
        ax.spines[spine].set_visible(False)
    for spine in ('left', 'bottom'):
        ax.spines[spine].set_color(MUTED)
    ax.tick_params(colors=INK_SECONDARY, labelsize=9)
    ax.set_title(subtitle, loc='left', fontsize=10, color=INK_SECONDARY, pad=6)
    fig.suptitle(title, x=0.02, y=0.98, ha='left', fontsize=14,
                 fontweight='bold', color=INK)
    return fig, ax


def _save(fig, ax, output_dir: Path, name: str) -> Path:
    fig.tight_layout(rect=(0, 0, 1, 0.94))
    path = output_dir / name
    fig.savefig(path, facecolor=SURFACE, bbox_inches='tight')
    plt.close(fig)
    logger.info('Wrote %s', path)
    return path


def _hbar(df: pd.DataFrame, label_col: str, value_col: str, title: str,
          subtitle: str, output_dir: Path, name: str, fmt=lambda v: f'{v:,.0f}') -> Path:
    """Horizontal bar, largest at top, with direct value labels."""
    data = df.sort_values(value_col, ascending=True)
    fig, ax = _new_axes(title, subtitle)
    bars = ax.barh(data[label_col], data[value_col], color=BLUE, height=0.7)
    ax.xaxis.set_visible(False)
    ax.spines['bottom'].set_visible(False)
    span = data[value_col].max() or 1
    for bar, value in zip(bars, data[value_col]):
        ax.text(bar.get_width() + span * 0.01, bar.get_y() + bar.get_height() / 2,
                fmt(value), va='center', ha='left', fontsize=9, color=INK)
    ax.margins(x=0.12)
    return _save(fig, ax, output_dir, name)


def chart_events_by_hazard(df: pd.DataFrame, output_dir: Path) -> Path:
    grouped = df.groupby('category').size().reset_index(name='events')
    return _hbar(grouped, 'category', 'events',
                 'Disaster events by hazard type',
                 'Australia, 2005–2025', output_dir, 'events_by_hazard.png')


def chart_events_by_state(df: pd.DataFrame, output_dir: Path) -> Path:
    grouped = df.groupby('region').size().reset_index(name='events')
    return _hbar(grouped, 'region', 'events',
                 'Disaster events by state / territory',
                 'Australia, 2005–2025', output_dir, 'events_by_state.png')


def chart_losses_by_state(df: pd.DataFrame, output_dir: Path) -> Path:
    grouped = df.groupby('region')['insurance_cost'].sum().reset_index()
    grouped['billions'] = grouped['insurance_cost'] / 1e9
    grouped = grouped[grouped['billions'] > 0]
    return _hbar(grouped, 'region', 'billions',
                 'Insured losses by state / territory',
                 'Total insurance cost, AUD billions, 2005–2025',
                 output_dir, 'losses_by_state.png', fmt=lambda v: f'${v:,.1f}B')


def chart_events_by_year(df: pd.DataFrame, output_dir: Path) -> Path:
    counts = df.dropna(subset=['year']).groupby('year').size()
    counts = counts.reindex(range(int(counts.index.min()), int(counts.index.max()) + 1),
                            fill_value=0)
    years = [int(y) for y in counts.index]
    fig, ax = _new_axes('Disaster events per year',
                        'Australia, count of recorded events')
    ax.bar(years, counts.values, color=BLUE, width=0.7)
    ax.set_axisbelow(True)
    ax.grid(axis='y', color=GRID, linewidth=0.8)
    ax.set_xticks([y for y in years if y % 3 == 0])
    ax.tick_params(axis='x', rotation=0)
    ax.margins(x=0.02)
    return _save(fig, ax, output_dir, 'events_by_year.png')


def generate_charts(engine: Optional[Engine] = None,
                    output_dir: Optional[Path] = None) -> list[Path]:
    """Render all charts to PNG files and return their paths."""
    eng = engine or get_engine()
    out = Path(output_dir) if output_dir else DEFAULT_OUTPUT_DIR
    out.mkdir(parents=True, exist_ok=True)

    df = _load_events(eng)
    if df.empty:
        logger.warning('No events found; run `scrape` first.')
        return []

    return [
        chart_events_by_hazard(df, out),
        chart_events_by_year(df, out),
        chart_losses_by_state(df, out),
        chart_events_by_state(df, out),
    ]
