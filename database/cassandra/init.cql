
// EFREI - Real-Time Urban Mobility Intelligence
// Initialisation du cluster Cassandra

CREATE KEYSPACE IF NOT EXISTS mobility
WITH replication = {
    'class': 'NetworkTopologyStrategy',
    'datacenter1': 3
}
AND durable_writes = true;


USE mobility;


// Historique individuel des véhicules

CREATE TABLE IF NOT EXISTS vehicle_history (
    vehicle_id text,
    snapshot_date date,
    ingested_at timestamp,

    vehicle_type text,
    latitude double,
    longitude double,

    battery_percent double,
    range_km double,
    battery_status text,

    is_disabled boolean,
    is_reserved boolean,
    is_available boolean,

    last_reported timestamp,

    PRIMARY KEY (
        (vehicle_id, snapshot_date),
        ingested_at
    )
)
WITH CLUSTERING ORDER BY (
    ingested_at DESC
);


// Historique des indicateurs métier

CREATE TABLE IF NOT EXISTS mobility_history (
    snapshot_date date,
    ingested_at timestamp,

    total_vehicles int,
    available_vehicles int,
    disabled_vehicles int,
    reserved_vehicles int,
    critical_vehicles int,
    unknown_battery_vehicles int,

    average_battery double,
    average_range_km double,
    availability_rate double,

    temperature double,
    humidity double,
    precipitation double,
    wind_speed double,

    PRIMARY KEY (
        snapshot_date,
        ingested_at
    )
)
WITH CLUSTERING ORDER BY (
    ingested_at DESC
);


// Table dédiée aux tests de résilience

CREATE TABLE IF NOT EXISTS replication_test (
    test_id text PRIMARY KEY,
    message text,
    created_at timestamp
);
