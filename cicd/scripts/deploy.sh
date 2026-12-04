#!/usr/bin/env bash

set -euo pipefail

: "${DEPLOY_DIR:?DEPLOY_DIR required}"
: "${IMAGE_TAG:?IMAGE_TAG required}"

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"

PREVIOUS_TAG=""

if [ -f "$DEPLOY_DIR/current-version" ]; then
    PREVIOUS_TAG=$(cat "$DEPLOY_DIR/current-version")
fi

compose() {
    docker compose \
        --project-name urban-mobility \
        --env-file "$DEPLOY_DIR/.env" \
        -f "$DEPLOY_DIR/docker-compose.yml" \
        -f "$DEPLOY_DIR/docker-compose.app.yml" \
        -f "$DEPLOY_DIR/docker-compose.prod.yml" \
        "$@"
}

deploy_version() {
    export IMAGE_TAG="$1"

    echo "Deploying version: $IMAGE_TAG"

    compose config --quiet || return 1

    compose pull backend frontend pipeline || return 1

    compose up -d --no-build \
        --wait --wait-timeout 600 || return 1
}

TARGET_TAG="$IMAGE_TAG"

if deploy_version "$TARGET_TAG" &&
   bash "$SCRIPT_DIR/verify.sh"; then

    printf '%s\n' "$TARGET_TAG" \
        > "$DEPLOY_DIR/current-version"

    echo "Deployment successful: $TARGET_TAG"

else

    echo "Deployment failed."

    if [ -n "$PREVIOUS_TAG" ]; then

        echo "Rolling back to $PREVIOUS_TAG"

        if deploy_version "$PREVIOUS_TAG" &&
           bash "$SCRIPT_DIR/verify.sh"; then

            echo "Rollback successful."

        else

            echo "Rollback failed. Manual intervention required."

        fi

    else

        echo "No previous version available."

    fi

    exit 1

fi