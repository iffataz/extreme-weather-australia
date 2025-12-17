from __future__ import annotations

"""Data quality overrides for known bad upstream records."""

RESOURCE_REGION_OVERRIDES = {
    31141: 'WA',
}

RESOURCE_LOCATION_OVERRIDES = {
    1425: 'Wagerup WA 6215, Australia',
}


def corrected_region(resource_id: int | None, region: str | None) -> str | None:
    """Return an overridden region when we know the upstream value is wrong."""
    if resource_id is None:
        return region
    if resource_id in RESOURCE_REGION_OVERRIDES:
        return RESOURCE_REGION_OVERRIDES[resource_id]
    return region


def corrected_location(resource_id: int | None, location: str | None) -> str | None:
    """Return an overridden location when we know the upstream value is wrong."""
    if resource_id is None:
        return location
    if resource_id in RESOURCE_LOCATION_OVERRIDES:
        return RESOURCE_LOCATION_OVERRIDES[resource_id]
    return location
