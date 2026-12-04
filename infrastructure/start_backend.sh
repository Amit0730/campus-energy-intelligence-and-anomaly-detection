#!/bin/sh
set -eu
umask 077

jwt_secret="${NEXUS_JWT_SECRET:-}"
if [ "${#jwt_secret}" -lt 32 ]; then
    echo "Set a unique NEXUS_JWT_SECRET of at least 32 characters." >&2
    exit 1
fi

if [ "${NEXUS_ENVIRONMENT:-}" != production ] || [ "${NEXUS_PHYSICAL_CONTROL_ENABLED:-}" != false ]; then
    echo "The hosted backend requires production mode with physical control disabled." >&2
    exit 1
fi

model_dir="${NEXUS_MODEL_REGISTRY_DIR}/nexus_v2"
mkdir -p "$model_dir"
for artifact in /app/model_registry/nexus_v2/*; do
    filename="${artifact##*/}"
    if [ ! -f "$model_dir/$filename" ]; then
        cp "$artifact" "$model_dir/$filename"
    fi
done

exec python -m uvicorn backend.main:app --host 0.0.0.0 --port "${PORT:-8000}" --workers 1
