#!/usr/bin/env sh
set -eu
BACKUP_DIR="${1:-./backups}"
mkdir -p "$BACKUP_DIR"
STAMP="$(date -u +%Y%m%d_%H%M%S)"
OUT="${BACKUP_DIR}/omega_sri_v3_${STAMP}.dump"
docker compose exec -T postgres pg_dump -U omega -Fc omega_sri_v3 > "$OUT"
echo "Backup created: $OUT"

