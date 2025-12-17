from __future__ import annotations

import logging
from dataclasses import asdict, dataclass
from datetime import datetime
from typing import Any, Dict, List, Optional

from aidr_scraper.corrections import corrected_location, corrected_region

logger = logging.getLogger(__name__)

BASE_URL = 'https://knowledge.aidr.org.au'
# Only keep events within Australia; everything else is dropped during normalization.
ALLOWED_REGIONS = ['ACT', 'NSW', 'National', 'QLD', 'SA', 'TAS', 'VIC', 'WA', 'NT']
_ALLOWED_REGION_LOOKUP = {region.lower(): region for region in ALLOWED_REGIONS}


@dataclass
class CanonicalEvent:
    aidr_id: Optional[int]  # database-assigned autoincrement id
    resource_id: Optional[int]
    title: str
    category: Optional[str]
    region: Optional[str]
    location: Optional[str]
    latitude: Optional[float]
    longitude: Optional[float]
    start_date: Optional[datetime]
    end_date: Optional[datetime]
    url: Optional[str]
    summary: Optional[str]
    deaths: int
    injuries: int
    insurance_cost: int
    homes_destroyed: int
    businesses_destroyed: int
    last_updated: Optional[datetime]


def _parse_int(value: Any, default: int = 0) -> int:
    try:
        if value is None:
            return default
        return int(value)
    except (TypeError, ValueError):
        return default


def _parse_float(value: Any) -> Optional[float]:
    try:
        if value is None:
            return None
        return float(value)
    except (TypeError, ValueError):
        return None


def _parse_date(raw_date: Any) -> Optional[datetime]:
    if not raw_date:
        return None
    for fmt in (
        '%Y-%m-%dT%H:%M:%S',
        '%Y-%m-%dT%H:%M:%SZ',
        '%Y-%m-%d',
    ):
        try:
            return datetime.strptime(str(raw_date), fmt)
        except ValueError:
            continue
    logger.debug('Could not parse date %r', raw_date)
    return None


def _canonical_region(resource_id: int | None, region: str | None) -> Optional[str]:
    """Return a canonical region or None if not in the allowed Australian set."""
    candidate = corrected_region(resource_id, (region or '').strip() or None)
    if not candidate:
        return None
    key = candidate.lower()
    return _ALLOWED_REGION_LOOKUP.get(key)


def normalize_event(raw: Dict[str, Any]) -> CanonicalEvent:
    loc = raw.get('location') or {}
    url = raw.get('url') or ''
    if url and not url.startswith('http'):
        url = f"{BASE_URL}{url}"

    resource_id = _parse_int(raw.get('resourceId'), None)

    return CanonicalEvent(
        aidr_id=None,  # autoincrement in DB
        resource_id=resource_id,
        title=(raw.get('name') or '').strip() or 'Untitled',
        category=(raw.get('disasterCategory') or '').strip() or None,
        region=_canonical_region(resource_id, raw.get('region')),
        location=corrected_location(resource_id, (loc.get('searchtyped') or '').strip() or None),
        latitude=_parse_float(loc.get('latitude')),
        longitude=_parse_float(loc.get('longitude')),
        start_date=_parse_date(raw.get('startDate')),
        end_date=_parse_date(raw.get('endDate')),
        url=url or None,
        summary=(raw.get('introduction') or '').strip() or None,
        deaths=_parse_int(raw.get('deaths')),
        injuries=_parse_int(raw.get('injuries')),
        insurance_cost=_parse_int(raw.get('rawInsuranceCost')),
        homes_destroyed=_parse_int(raw.get('homesDestroyed')),
        businesses_destroyed=_parse_int(raw.get('businessesDestroyed')),
        last_updated=_parse_date(raw.get('lastUpdated')),
    )


def normalize_events(raw_events: List[Dict[str, Any]]) -> List[CanonicalEvent]:
    normalized = [normalize_event(item) for item in raw_events]
    filtered = [event for event in normalized if event.region]
    if len(filtered) != len(normalized):
        logger.info(
            'Filtered %d events with non-Australian regions',
            len(normalized) - len(filtered),
        )
    logger.info('Normalized %d events', len(filtered))
    return filtered


def asdict_events(events: List[CanonicalEvent]) -> List[Dict[str, Any]]:
    return [asdict(event) for event in events]
