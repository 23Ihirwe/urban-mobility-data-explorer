-- defines the trip tables, indexes and summary tables for the urban mobility data explorer SQLite database.
PRAGMA foreign_keys = ON;
CREATE TABLE IF NOT EXISTS trips (
    id TEXT PRIMARY KEY,
    vendor_id INTEGER NOT NULL CHECK (vendor_id IN (1, 2)),
    pickup_datetime TEXT NOT NULL,
    dropoff_datetime TEXT NOT NULL,
    pickup_hour INTEGER NOT NULL CHECK (pickup_hour BETWEEN 0 AND 23),
    pickup_weekday INTEGER NOT NULL CHECK (pickup_weekday BETWEEN 0 AND 6),
    passenger_count INTEGER NOT NULL CHECK (passenger_count BETWEEN 1 AND 6),
    pickup_longitude REAL NOT NULL,
    pickup_latitude REAL NOT NULL,
    dropoff_longitude REAL NOT NULL,
    dropoff_latitude REAL NOT NULL,
    store_and_fwd_flag TEXT NOT NULL CHECK (store_and_fwd_flag IN ('Y', 'N')),
    trip_duration_seconds INTEGER NOT NULL CHECK (trip_duration_seconds > 0),
    straight_line_distance_km REAL NOT NULL CHECK (straight_line_distance_km >= 0),
    estimated_speed_kmh REAL NOT NULL CHECK (estimated_speed_kmh >= 0)
);
CREATE INDEX IF NOT EXISTS idx_trips_pickup_datetime ON trips(pickup_datetime);
CREATE INDEX IF NOT EXISTS idx_trips_hour_weekday ON trips(pickup_hour, pickup_weekday);
CREATE INDEX IF NOT EXISTS idx_trips_duration ON trips(trip_duration_seconds);
CREATE INDEX IF NOT EXISTS idx_trips_pickup_location ON trips(pickup_latitude, pickup_longitude);

-- Compact rollups keep the unfiltered dashboard responsive over the full dataset.
CREATE TABLE IF NOT EXISTS dashboard_summary (
    singleton INTEGER PRIMARY KEY CHECK (singleton = 1), trip_count INTEGER NOT NULL,
    avg_duration REAL, avg_distance REAL, avg_speed REAL, first_trip TEXT, last_trip TEXT
);
CREATE TABLE IF NOT EXISTS hourly_summary (
    pickup_hour INTEGER PRIMARY KEY, trip_count INTEGER NOT NULL, avg_duration REAL
);
CREATE TABLE IF NOT EXISTS weekday_summary (
    pickup_weekday INTEGER PRIMARY KEY, trip_count INTEGER NOT NULL, avg_duration REAL
);
CREATE TABLE IF NOT EXISTS hotspot_summary (
    grid_x INTEGER NOT NULL, grid_y INTEGER NOT NULL, trip_count INTEGER NOT NULL,
    avg_duration REAL, longitude REAL NOT NULL, latitude REAL NOT NULL,
    PRIMARY KEY (grid_x, grid_y)
);

