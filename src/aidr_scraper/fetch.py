from __future__ import annotations

import logging
import os
from typing import Any, Dict, List, Tuple

import requests
from bs4 import BeautifulSoup

logger = logging.getLogger(__name__)

AIDR_URL = os.getenv(
    'AIDR_API_URL', 'https://knowledge.aidr.org.au/umbraco/Api/searchapi/Resource'
)
DEFAULT_TIMEOUT = int(os.getenv('AIDR_TIMEOUT', '30'))

CATEGORIES: List[str] = [
    'Tornado',
    'Tsunami',
    'Storm',
    'Landslide',
    'Flood',
    'Environment',
    'Earthquake',
    'Cyclone',
    'Fire - Bushfire',
]

HEADERS = {
    'Content-Type': 'application/x-www-form-urlencoded; charset=UTF-8',
    'Accept': 'application/json, */*',
    'User-Agent': 'Mozilla/5.0 (compatible; AIDR-scraper/1.0)',
    'X-Requested-With': 'XMLHttpRequest',
}

def build_form(start_year: int = 2005, end_year: int = 2025) -> List[Tuple[str, str]]:
    """Construct POST form payload. Mirrors web_scraper.py while keeping category repeats."""
    form: List[Tuple[str, str]] = [
        ('startyear', str(start_year)),
        ('endyear', str(end_year)),
    ]
    for cat in CATEGORIES:
        form.append(('categories', cat))
    form.append(('ResourceType', 'disaster event'))
    return form



def fetch_events(start_year: int = 2005, end_year: int = 2025) -> List[Dict[str, Any]]:
    """POST to the AIDR API and return the raw results list."""
    payload = build_form(start_year, end_year)
    logger.info('Requesting events from %s', AIDR_URL)
    response = requests.post(AIDR_URL, data=payload, headers=HEADERS, timeout=DEFAULT_TIMEOUT)
    response.raise_for_status()
    body = response.json()
    results = body.get('results', [])

    if results:
        logger.debug('Example result keys: %s', list(results[0].keys()))
    logger.info('Fetched %d events', len(results))
    return results
