#!/usr/bin/env bash
# Zaxira: Postgres bazasi va yuklangan fayllar (arizalar, hisobotlar, logotip);
# eskirgan nusxalarni o'chiradi. Intended to run from cron.
#
# Usage:   ./ops/backup.sh
# Cron:    0 3 * * *  cd /path/to/kpi_project && ./ops/backup.sh >> ops/backup.log 2>&1
set -euo pipefail
umask 077  # nusxalarda shaxsiy ma'lumot bor: faqat egasi o'qiy oladi

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"
cd "$PROJECT_ROOT"

# shellcheck disable=SC1091
set -a; source .env; set +a

BACKUP_DIR="$PROJECT_ROOT/backups"
RETENTION_DAYS="${BACKUP_RETENTION_DAYS:-14}"
TIMESTAMP="$(date +%Y%m%d_%H%M%S)"
OUT_FILE="$BACKUP_DIR/${POSTGRES_DB}_${TIMESTAMP}.sql.gz"

mkdir -p "$BACKUP_DIR"

docker compose exec -T postgres pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" --clean --if-exists | gzip > "$OUT_FILE"

FILES_OUT="$BACKUP_DIR/${POSTGRES_DB}_files_${TIMESTAMP}.tar.gz"
docker compose exec -T backend tar -C /data -czf - . > "$FILES_OUT"

echo "Backup yaratildi: $OUT_FILE ($(du -h "$OUT_FILE" | cut -f1)), $FILES_OUT ($(du -h "$FILES_OUT" | cut -f1))"

# Eng yangi 7 ta nusxa yoshidan qat'i nazar saqlanadi: skript uzoq vaqt ishlamay
# qolgan bo'lsa ham, oxirgi ishonchli nusxalar o'chib ketmaydi.
prune() {
  ls -1t "$BACKUP_DIR"/$1 2>/dev/null | tail -n +8 | while IFS= read -r old; do
    find "$old" -mtime "+${RETENTION_DAYS}" -print -delete
  done
}
prune "${POSTGRES_DB}_[0-9]*.sql.gz"
prune "${POSTGRES_DB}_files_*.tar.gz"
