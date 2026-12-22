#!/usr/bin/env bash
# Serverni yangi kodga o'tkazish: .env tekshiruvi -> zaxira -> git pull -> qurish -> migratsiya ->
# ishga tushirish -> sog'liq tekshiruvi. Har qadam xato bersa, skript to'xtaydi.
#
# Usage:
#   ./ops/deploy.sh                 # odatiy yangilash
#   ./ops/deploy.sh --hemis-sync    # oxirida barcha xodimlarni HEMIS'dan yangilash (lavozim, fanlar, rasm)
#   ./ops/deploy.sh --check         # faqat .env tekshiruvi, hech narsa o'zgarmaydi
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"
cd "$PROJECT_ROOT"

COMPOSE=(docker compose -f docker-compose.prod.yml)
# docker compose loyiha nomi: papka nomi, kichik harf, faqat a-z0-9_- (kpi.xiuedu.uz -> kpixiueduuz)
PROJECT="${COMPOSE_PROJECT_NAME:-$(basename "$PROJECT_ROOT" | tr '[:upper:]' '[:lower:]' | tr -cd 'a-z0-9_-')}"
HEMIS_SYNC=false
CHECK_ONLY=false
for arg in "$@"; do
  case "$arg" in
    --hemis-sync) HEMIS_SYNC=true ;;
    --check) CHECK_ONLY=true ;;
    *) echo "Noma'lum parametr: $arg" >&2; exit 2 ;;
  esac
done

step() { printf '\n\033[1m==> %s\033[0m\n' "$1"; }
warn() { printf '  ! %s\n' "$1"; }
fail() { printf '\nXATO: %s\n' "$1" >&2; exit 1; }

check_env() {
  [ -f .env ] || fail ".env fayli yo'q (namuna: .env.example, docs/DEPLOY.md 3-bo'lim)"
  local problems=0 dup key value

  dup="$(grep -E '^[A-Za-z_][A-Za-z0-9_]*=' .env | cut -d= -f1 | sort | uniq -d)"
  if [ -n "$dup" ]; then
    warn "Bir necha marta yozilgan: $(echo "$dup" | tr '\n' ' ')- eskisini o'chiring"; problems=1
  fi

  # Qiymatlar ekranga chiqarilmaydi, faqat tekshiriladi.
  set -a; # shellcheck disable=SC1091
  source .env; set +a
  for key in POSTGRES_USER POSTGRES_PASSWORD POSTGRES_DB JWT_SECRET SUPER_ADMIN_EMAIL SUPER_ADMIN_PASSWORD \
             FRONTEND_BASE_URL HEMIS_CLIENT_ID HEMIS_CLIENT_SECRET HEMIS_REDIRECT_URI; do
    [ -n "${!key:-}" ] || { warn "$key bo'sh"; problems=1; }
  done
  local jwt="${JWT_SECRET:-}" admin_password="${SUPER_ADMIN_PASSWORD:-}"
  [ "${#jwt}" -ge 32 ] || { warn "JWT_SECRET kamida 32 belgi bo'lsin (openssl rand -hex 32)"; problems=1; }
  [ "${#admin_password}" -ge 12 ] || { warn "SUPER_ADMIN_PASSWORD kamida 12 belgi bo'lsin"; problems=1; }
  case "${FRONTEND_BASE_URL:-}" in https://*) ;; *) warn "FRONTEND_BASE_URL https:// bilan boshlansin"; problems=1 ;; esac
  case "${HEMIS_REDIRECT_URI:-}" in https://*) ;; *) warn "HEMIS_REDIRECT_URI https:// bilan boshlansin"; problems=1 ;; esac
  [ -n "${HEMIS_API_TOKEN:-}" ] || warn "HEMIS_API_TOKEN bo'sh: lavozim, fanlar va rasmlar HEMIS'dan yangilanmaydi"

  # .env.example'da bor, lekin .env'da yo'q sozlamalar: majburiy emas, standart qiymat ishlatiladi
  value="$(comm -23 <(grep -E '^[A-Z_]+=' .env.example | cut -d= -f1 | sort -u) <(grep -E '^[A-Z_]+=' .env | cut -d= -f1 | sort -u) | tr '\n' ' ')"
  [ -z "$value" ] || warn "Yangi sozlamalar .env'da yo'q (standart qiymat olinadi): $value"

  [ "$problems" -eq 0 ] || fail ".env tuzatilmaguncha davom etilmaydi"
  echo "  .env joyida"
}

volumes_writable() {
  "${COMPOSE[@]}" run --rm --no-deps -T backend sh -c \
    'test -w /data/exports && test -w /data/ariza-files && test -w /data/company-logo' >/dev/null 2>&1
}

fix_volume_owner() {
  # Ilova root'siz ishlaydi. Eski versiyadan qolgan fayllar root'niki bo'lsa, egasi bir marta almashtiriladi.
  # `docker compose run --cap-add` eski docker compose'da yo'q, shuning uchun oddiy `docker run`.
  docker run --rm --user root \
    -v "${PROJECT}_exports_data:/data/exports" \
    -v "${PROJECT}_ariza_files_data:/data/ariza-files" \
    -v "${PROJECT}_company_logo_data:/data/company-logo" \
    "${PROJECT}-backend" chown -R app /data
}

step "1. .env tekshiruvi"
check_env
$CHECK_ONLY && exit 0

step "2. Zaxira"
if [ -n "$("${COMPOSE[@]}" ps -q postgres 2>/dev/null)" ]; then
  ./ops/backup.sh
else
  warn "Baza ishlamayapti - zaxira o'tkazib yuborildi (birinchi o'rnatish bo'lsa normal)"
fi

step "3. Yangi kod"
before="$(git rev-parse --short HEAD)"
git pull --ff-only
after="$(git rev-parse --short HEAD)"
if [ "$before" = "$after" ]; then
  echo "  Kod o'zgarmagan ($after), baribir qayta quriladi"
else
  git log --oneline "$before..$after" | sed 's/^/  /'
fi

step "4. Backend qurish"
"${COMPOSE[@]}" build backend

step "5. Fayllar egasi"
if volumes_writable; then
  echo "  Joyida"
else
  echo "  Tuzatilmoqda..."
  fix_volume_owner
  volumes_writable || fail "Fayl papkalariga yozib bo'lmayapti. Volume nomlarini tekshiring: docker volume ls | grep ${PROJECT}_"
  echo "  Tuzatildi"
fi

step "6. Migratsiya"
"${COMPOSE[@]}" run --rm backend alembic upgrade head

step "7. Ishga tushirish"
"${COMPOSE[@]}" up -d --build
# nginx sozlamasi fayl sifatida ulangan: o'zgargan bo'lsa ham konteyner qayta yaratilmaydi, shuning uchun qayta o'qitiladi.
"${COMPOSE[@]}" exec -T nginx nginx -t >/dev/null 2>&1 && "${COMPOSE[@]}" exec -T nginx nginx -s reload >/dev/null 2>&1 || warn "nginx sozlamasi qayta o'qilmadi"

step "8. Tekshiruv"
for _ in $(seq 1 30); do
  curl -fsS http://localhost:6100/health >/dev/null 2>&1 && break
  sleep 2
done
curl -fsS http://localhost:6100/health >/dev/null 2>&1 || {
  "${COMPOSE[@]}" logs --tail 40 backend >&2
  fail "Sayt javob bermayapti (yuqorida backend logi). Orqaga qaytish: docs/DEPLOY.md, 'Orqaga qaytarish'"
}
sleep 5
restarting="$("${COMPOSE[@]}" ps 2>/dev/null | grep -i restarting || true)"
[ -z "$restarting" ] || fail "Qayta-qayta o'chib yonayotgan konteyner bor (${COMPOSE[*]} logs --tail 40 <xizmat>): $restarting"
"${COMPOSE[@]}" ps
echo "  /health: ok"

step "9. Toifa va jadvallar"
# Lavozim qoidalari o'zgargan bo'lsa (masalan, "Stajer"), o'qituvchilar darhol to'g'ri jadvalga o'tadi.
"${COMPOSE[@]}" exec -T backend python -c \
  "from app.tasks.maintenance import refresh_assignments; print('  Jadvali o\'zgargan o\'qituvchilar:', refresh_assignments())"

if $HEMIS_SYNC; then
  step "10. HEMIS'dan yangilash (bir necha daqiqa olishi mumkin)"
  "${COMPOSE[@]}" exec -T backend python -c \
    "from app.tasks.maintenance import sync_all_from_hemis; print('  ', sync_all_from_hemis())"
fi

printf '\nYangilash tugadi: %s\n' "$after"
