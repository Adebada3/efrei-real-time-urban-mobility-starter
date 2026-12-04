

-- Initialisation de PostgreSQL

CREATE TABLE IF NOT EXISTS vehicles (
    vehicle_id VARCHAR(255) PRIMARY KEY,
    vehicle_type VARCHAR(100) NOT NULL,

    latitude DOUBLE PRECISION NOT NULL
        CHECK (latitude BETWEEN -90 AND 90),

    longitude DOUBLE PRECISION NOT NULL
        CHECK (longitude BETWEEN -180 AND 180),

    battery_percent DOUBLE PRECISION
        CHECK (battery_percent BETWEEN 0 AND 100),

    range_km DOUBLE PRECISION
        CHECK (range_km >= 0),

    is_disabled BOOLEAN,
    is_reserved BOOLEAN,
    is_available BOOLEAN,

    battery_status VARCHAR(20) NOT NULL
        CHECK (
            battery_status IN (
                'critical', 'low', 'good', 'unknown'
            )
        ),

    last_reported TIMESTAMPTZ,
    ingested_at TIMESTAMPTZ NOT NULL
);


CREATE TABLE IF NOT EXISTS weather (
    id INTEGER PRIMARY KEY CHECK (id = 1),

    temperature DOUBLE PRECISION,
    humidity DOUBLE PRECISION
        CHECK (humidity BETWEEN 0 AND 100),

    precipitation DOUBLE PRECISION,
    wind_speed DOUBLE PRECISION,

    weather_time TIMESTAMPTZ,
    ingested_at TIMESTAMPTZ NOT NULL
);


-- Index pour accélérer les recherches

CREATE INDEX IF NOT EXISTS idx_vehicles_type
ON vehicles (vehicle_type);

CREATE INDEX IF NOT EXISTS idx_vehicles_battery
ON vehicles (battery_percent);

CREATE INDEX IF NOT EXISTS idx_vehicles_available
ON vehicles (is_available);

CREATE INDEX IF NOT EXISTS idx_vehicles_location
ON vehicles (latitude, longitude);


-- Vue des véhicules critiques

CREATE OR REPLACE VIEW v_critical_vehicles AS
SELECT *
FROM vehicles
WHERE battery_percent < 20;


-- Vue des indicateurs métier

CREATE OR REPLACE VIEW v_mobility_kpis AS
SELECT
    COUNT(*) AS total_vehicles,

    COUNT(*) FILTER (
        WHERE is_available IS TRUE
    ) AS available_vehicles,

    COUNT(*) FILTER (
        WHERE is_disabled IS TRUE
    ) AS disabled_vehicles,

    COUNT(*) FILTER (
        WHERE is_reserved IS TRUE
    ) AS reserved_vehicles,

    COUNT(*) FILTER (
        WHERE battery_percent < 20
    ) AS critical_vehicles,

    COUNT(*) FILTER (
        WHERE battery_percent IS NULL
    ) AS unknown_battery_vehicles,

    ROUND(
        AVG(battery_percent)::numeric, 2
    ) AS average_battery,

    ROUND(
        AVG(range_km)::numeric, 2
    ) AS average_range_km,

    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE is_available IS TRUE
        ) / NULLIF(COUNT(*), 0),
        2
    ) AS availability_rate,

    MAX(ingested_at) AS last_update

FROM vehicles;
