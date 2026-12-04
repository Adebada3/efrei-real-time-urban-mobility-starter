#!/usr/bin/env bash

set -euo pipefail

echo "Checking application health..."

for attempt in $(seq 1 30); do

    if docker exec mobility-backend python -c '
import json
import urllib.request

with urllib.request.urlopen(
    "http://localhost:8000/health", timeout=10
) as response:
    assert response.status == 200
    print(json.load(response))
' && docker exec mobility-frontend python -c '
import urllib.request

with urllib.request.urlopen(
    "http://localhost:8501/_stcore/health", timeout=10
) as response:
    assert response.status == 200
'; then
        echo "Application services are healthy."
        break
    fi

    if [ "$attempt" -eq 30 ]; then
        echo "Application health check failed."
        exit 1
    fi

    sleep 10
done

echo "Checking Cassandra cluster..."

docker exec mobility-cassandra1 nodetool status

NODES=$(docker exec mobility-cassandra1 \
    nodetool status | grep -c '^UN' || true)

if [ "$NODES" -ne 3 ]; then
    echo "Expected 3 healthy Cassandra nodes."
    exit 1
fi

echo "Checking pipeline container..."

RUNNING=$(docker inspect mobility-pipeline \
    --format '{{.State.Running}}')

if [ "$RUNNING" != "true" ]; then
    echo "ETL pipeline is not running."
    exit 1
fi

echo "Checking mobility data..."

docker exec mobility-backend python -c '
import json
import urllib.request

with urllib.request.urlopen(
    "http://localhost:8000/kpis", timeout=15
) as response:
    data = json.load(response)

assert data["total_vehicles"] > 0
print(data)
'

echo "Deployment verification successful."