-- Schema bootstrap for curated events table
-- SQLite-friendly schema (aidr_id autoincrements as INTEGER PRIMARY KEY)
CREATE TABLE IF NOT EXISTS aidr_disaster_events (
    aidr_id INTEGER PRIMARY KEY AUTOINCREMENT,
    resource_id INTEGER NOT NULL UNIQUE,
    title TEXT NOT NULL,
    category TEXT,
    region TEXT,
    location TEXT,
    latitude REAL,
    longitude REAL,
    start_date TEXT,
    end_date TEXT,
    url TEXT,
    summary TEXT,
    deaths INTEGER DEFAULT 0,
    injuries INTEGER DEFAULT 0,
    insurance_cost_text TEXT,
    insurance_cost BIGINT DEFAULT 0,
    homes_destroyed BIGINT DEFAULT 0,
    businesses_destroyed BIGINT DEFAULT 0,
    last_updated TEXT
);

CREATE INDEX IF NOT EXISTS idx_aidr_disaster_events_category ON aidr_disaster_events(category);
CREATE INDEX IF NOT EXISTS idx_aidr_disaster_events_region ON aidr_disaster_events(region);
CREATE INDEX IF NOT EXISTS idx_aidr_disaster_events_start_date ON aidr_disaster_events(start_date);
CREATE INDEX IF NOT EXISTS idx_aidr_disaster_events_last_updated ON aidr_disaster_events(last_updated);
