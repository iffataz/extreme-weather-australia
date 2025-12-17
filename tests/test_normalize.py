from aidr_scraper.normalize import normalize_event


def test_normalize_sets_id_and_title():
    raw = {
        'resourceId': 16075,
        'name': 'Tornado - Bundaberg, Queensland 2013',
        'disasterCategory': 'Tornado',
        'region': 'QLD',
        'location': {
            'latitude': -24.8669736,
            'longitude': 152.35097139999993,
            'searchtyped': 'Bundaberg QLD 4670, Australia',
            'zoom': 3,
        },
        'startDate': '2013-01-26T13:00:00',
        'endDate': None,
        'url': '/resources/tornado-bundaberg-queensland-2013/',
        'introduction': 'A cluster of tornados hit towns within Queenslands Bundaberg Region on 26 January, 2013.',
        'lastUpdated': '2025-09-12T17:15:03',
        'deaths': 0,
        'injuries': 20,
        'insuranceCost': '',
        'rawInsuranceCost': 0,
        'homesDestroyed': 0,
        'businessesDestroyed': 0,
    }

    event = normalize_event(raw)
    assert event.resource_id == 16075
    assert event.aidr_id is None  # assigned by DB on insert
    assert event.title == 'Tornado - Bundaberg, Queensland 2013'
    assert event.category == 'Tornado'
    assert event.location == 'Bundaberg QLD 4670, Australia'
    assert event.region == 'QLD'


def test_state_override_for_known_resource():
    raw = {
        'resourceId': 31141,
        'name': 'Cyclone Seroja',
        'region': 'NSW',  # incorrect upstream value
    }
    event = normalize_event(raw)
    assert event.region == 'WA'


def test_location_override_for_known_resource():
    raw = {
        'resourceId': 1425,
        'name': 'Wagerup Bushfire 2006',
        'region': 'WA',
        'location': {
            'searchtyped': 'Perth',  # incorrect upstream location
        },
    }
    event = normalize_event(raw)
    assert event.location == 'Wagerup WA 6215, Australia'
