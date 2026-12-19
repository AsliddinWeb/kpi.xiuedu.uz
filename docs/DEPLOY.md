# Serverga joylashtirish (production deploy)

Bu qo'llanma XIU KPI tizimini production serverga joylashtirish uchun. Hozirgi
sozlamalar shu topologiyaga mos: server o'zi faqat **6100-portda** (HTTPS'siz,
oddiy HTTP) ishlaydi, tashqi domen (`kpi.xiuedu.uz`) va HTTPS'ni **serverchi
tomonidagi reverse proxy** boshqaradi va shu 6100-portga yo'naltiradi. Ya'ni
bizning `nginx` konteynerimiz HTTPS sertifikatlari bilan shug'ullanmaydi —
buni serverchi proxy hal qiladi.

## 1. Talablar

- Serverda Docker va Docker Compose (v2, `docker compose` buyrug'i) o'rnatilgan bo'lishi kerak.
- Git orqali reponi serverga olib kelish imkoniyati.
- Serverchi tomonidan: `kpi.xiuedu.uz` (yoki tanlangan domen) uchun HTTPS sertifikat + reverse proxy, `https://kpi.xiuedu.uz` → `http://<server>:6100` yo'naltirilgan bo'lishi kerak.

## 2. Reponi serverga olib kelish

```bash
git clone <repo-url> kpi_project
cd kpi_project
```

## 3. `.env` faylini yaratish (MUHIM — hech qachon gitga tushmaydi)

```bash
cp .env.example .env
```

So'ngra `.env`ni oching va quyidagilarni **albatta** o'zgartiring (demo/dev
qiymatlar bilan production'ga chiqib bo'lmaydi):

| O'zgaruvchi | Nima qilish kerak |
|---|---|
| `POSTGRES_PASSWORD` | Kuchli, tasodifiy parolga almashtiring (`DATABASE_URL` ichidagi parolni ham shunga moslang) |
| `JWT_SECRET` | Kuchli tasodifiy qiymat: `openssl rand -hex 32` buyrug'i bilan generatsiya qiling |
| `ENV` | `production` qiling. Zaif sir yoki `https` bo'lmagan manzil bilan backend ataylab ishga tushmaydi |
| `HEMIS_API_TOKEN` | Lavozim, kafedra va fanlarni har kirishda yangilash uchun — [`HEMIS_OAUTH.md`](./HEMIS_OAUTH.md) |
| `SESSION_IDLE_MINUTES`, `LOGIN_MAX_ATTEMPTS`, `LOGIN_LOCK_MINUTES` | Standart qiymatlari yetarli (120 / 5 / 15) |
| `SUPER_ADMIN_EMAIL` / `SUPER_ADMIN_PASSWORD` | Haqiqiy admin email va kuchli parol (bu — bootstrap hisob, pastga qarang) |
| `HEMIS_CLIENT_ID` / `HEMIS_CLIENT_SECRET` | HEMIS admin panelida OAuth ilova ro'yxatdan o'tkazib olinadi — batafsil: [`HEMIS_OAUTH.md`](./HEMIS_OAUTH.md) |
| `HEMIS_REDIRECT_URI` | `https://kpi.xiuedu.uz/api/v1/auth/hemis/callback` — HEMIS'da ro'yxatdan o'tkazilgan callback bilan **so'zma-so'z bir xil** bo'lishi shart |
| `FRONTEND_BASE_URL` | `https://kpi.xiuedu.uz` |
| `NGINX_PORT` | `6100` (serverchi shu portga yo'naltiradi, o'zgartirmang — yoki o'zgartirsangiz serverchiga xabar bering) |

**Eslatma**: `HEMIS_REDIRECT_URI`/`FRONTEND_BASE_URL`da `https://` yozilishi
shart, garchi bizning konteynerimiz ichida hammasi HTTP bo'lsa ham — bu
brauzer va HEMIS ko'radigan **tashqi** manzil, u https bo'ladi (serverchi
proxy orqali).

## 4. Qurish, migratsiya, ishga tushirish (**shu tartibda**, birinchi deploy'da muhim)

`Dockerfile.prod` migratsiyalarni avtomatik ishga tushirmaydi — bu qadam
har doim qo'lda bajariladi (bir nechta backend worker bir vaqtda parallel
migratsiya urinishining oldini olish uchun ataylab shunday). **Bo'sh
(yangi) baza uchun** avval bazani, keyin migratsiyani, so'ng qolgan
xizmatlarni ishga tushiring:

```bash
# 1) faqat baza va navbat xizmatlarini ishga tushirish
docker compose -f docker-compose.prod.yml up -d postgres redis

# 2) backend image'ni qurish (hali ishga tushirmasdan) va migratsiyalarni qo'llash
docker compose -f docker-compose.prod.yml build backend
docker compose -f docker-compose.prod.yml run --rm backend alembic upgrade head

# 3) qolgan hamma narsani qurish va ishga tushirish
docker compose -f docker-compose.prod.yml up -d --build
```

Bu `backend` (4 ta uvicorn worker bilan), `worker` (Celery), `frontend`
(Next.js production build) va `nginx` (6100-portda) konteynerlarini ishga
tushiradi.

> **Eslatma**: agar tasodifan migratsiyasiz `up -d --build` qilib
> yuborsangiz — ilova endi qulamaydi (backend shunchaki bootstrap
> admin'ni o'tkazib yuboradi va log'ga ogohlantirish yozadi), lekin
> birinchi super_admin hisobi paydo bo'lishi uchun baribir migratsiyani
> qo'llab, keyin `docker compose -f docker-compose.prod.yml restart backend`
> qilishingiz kerak bo'ladi.

## 5. Keyingi deploy'larda migratsiya

Bazada allaqachon jadvallar bo'lgani uchun jarayon soddaroq, lekin tartib
muhim: **avval migratsiyani qo'llang, keyin yangi kodni ishga tushiring** —
aks holda yangi kod eski (hali migratsiya qilinmagan) sxema bilan bir necha
soniya ishlab, xato berishi mumkin.

Bu qadamlarni `./ops/deploy.sh` o'zi bajaradi (9-bo'lim); quyidagisi qo'lda qilish uchun.

```bash
git pull
docker compose -f docker-compose.prod.yml build backend
docker compose -f docker-compose.prod.yml run --rm backend alembic upgrade head
docker compose -f docker-compose.prod.yml up -d --build
```

`up -d --build` oxirida ham qo'yilgan — u `backend`dan tashqari
`worker`/`frontend`/`nginx`ni ham yangi kod bilan qayta quradi va ishga
tushiradi (`backend` xizmati o'zi allaqachon yangi image bilan ishlamoqda,
`build backend` bosqichida qurilgan).

### Kengash hisoboti (PDF, 0033-migratsiya)

PDF hisobot WeasyPrint bilan yasaladi: backend image'ga Pango kutubxonalari
qo'shilgan (`Dockerfile.prod`), shuning uchun bu yangilanishda image qayta
quriladi — `./ops/deploy.sh` buni o'zi qiladi. Fayllar `exports_data`
hajmidagi `/data/exports/reports/` ichida saqlanadi. QR kod
`FRONTEND_BASE_URL/verify/<token>` manzilini ochadi, shuning uchun `.env`dagi
`FRONTEND_BASE_URL` haqiqiy domen bo'lishi kerak.

### Nizom asosida qayta qurilgan versiyaga o'tish (0025-migratsiya, bir martalik)

Bu versiyada konteynerlar `root` huquqisiz ishlaydi va baza sxemasi sezilarli
o'zgaradi. Shu sababli birinchi yangilashda:

```bash
./ops/backup.sh      # avval zaxira: 0025 eski tekshiruvchi jadvallarini o'chiradi
git pull
docker compose -f docker-compose.prod.yml build backend
# eski fayllar egasini yangi "app" foydalanuvchisiga o'tkazish (kpixiueduuz - loyiha nomi,
# `docker volume ls | grep _data` bilan tekshiring; eski docker compose `run --cap-add`ni bilmaydi)
docker run --rm --user root -v kpixiueduuz_exports_data:/data/exports -v kpixiueduuz_ariza_files_data:/data/ariza-files -v kpixiueduuz_company_logo_data:/data/company-logo kpixiueduuz-backend chown -R app /data
docker compose -f docker-compose.prod.yml run --rm backend alembic upgrade head
docker compose -f docker-compose.prod.yml up -d --build
```

Yangilangandan keyin barcha foydalanuvchilar qayta kiradi, administratorlar esa
2 bosqichli kirishni yoqadi. So'ng [`ROLLAR.md`](./ROLLAR.md)dagi "Birinchi
sozlash" bo'limini bajaring.

## 6. Tekshirish

```bash
curl -s http://localhost:6100/health
# {"status":"ok"} qaytishi kerak
```

Serverchi proxy to'g'ri sozlangandan keyin `https://kpi.xiuedu.uz/health` ham
xuddi shunday javob berishi kerak.

## 7. Birinchi kirish va boshlang'ich sozlash

1. `https://kpi.xiuedu.uz/login/admin` sahifasiga o'ting (bu — administrator
   uchun alohida, reklama qilinmagan sahifa; oddiy `/login` faqat HEMIS
   tugmasini ko'rsatadi).
2. `.env`dagi `SUPER_ADMIN_EMAIL`/`SUPER_ADMIN_PASSWORD` bilan kiring — bu
   hisob server birinchi marta ishga tushganda avtomatik yaratiladi
   (`backend/app/db/bootstrap.py`).
   Parolni almashtirish va autentifikator ilovasini ulash so'raladi.
3. Tizim sizni `/setup` sahifasiga yo'naltiradi — tashkilot nomi, logotipi,
   bo'lim/lavozimlar tuzilmasini shu yerda kiritasiz.
4. Sozlash tugagach, **Sozlamalar** sahifasidan logotipni yuklang,
   **Baholash jadvallari**da Nizomning ikkala jadvali borligini tekshiring
   (o'zi yaratiladi) va yo'nalish mas'ullarini biriktiring — [`ROLLAR.md`](./ROLLAR.md).
5. HEMIS orqali kirishni sozlash uchun [`HEMIS_OAUTH.md`](./HEMIS_OAUTH.md)ga
   qarang — `HEMIS_CLIENT_ID`/`SECRET` to'g'ri kiritilgan bo'lsa, xodimlar
   endi asosiy `/login` sahifasidan HEMIS orqali kira oladilar.

## 8. Zaxira nusxalash (backup)

`ops/backup.sh` Postgres bazasi va yuklangan fayllarni saqlaydi, eskirganlarini
avtomatik tozalaydi (`BACKUP_RETENTION_DAYS`, `.env`da sozlanadi). Cron
orqali kunlik ishga tushirish tavsiya etiladi:

```bash
crontab -e
# quyidagi qatorni qo'shing:
0 3 * * * cd /to/lu/hi/kpi_project && ./ops/backup.sh >> ops/backup.log 2>&1
```

Tiklash: avval baza, keyin fayllar:

```bash
./ops/restore.sh backups/<fayl>.sql.gz
docker compose exec -T backend tar -C /data -xzf - < backups/<kpi_files_...>.tar.gz
```

Nusxalarda shaxsiy ma'lumotlar bor: ularni serverdan tashqarida, shifrlangan joyda saqlang.

## 9. Yangilash (keyingi deploy'lar)

Hamma qadamlar bitta skriptda. Server papkasida:

```bash
cd ~/xiu/kpi.xiuedu.uz
./ops/deploy.sh
```

Skript tartib bilan:

1. `.env`ni tekshiradi: takror yozilgan qator, bo'sh majburiy sozlama, qisqa `JWT_SECRET` (32 belgidan kam)
   yoki `SUPER_ADMIN_PASSWORD` (12 belgidan kam), `https://` bo'lmagan manzil. Sirlar ekranga chiqmaydi.
   Kamchilik bo'lsa hech narsaga tegmasdan to'xtaydi. Faqat tekshirish: `./ops/deploy.sh --check`.
2. Zaxira oladi (`ops/backup.sh`).
3. `git pull --ff-only` bilan kodni oladi va yangi commitlarni ko'rsatadi.
4. Backend image'ni quradi.
5. Fayl papkalariga yozish mumkinligini tekshiradi, kerak bo'lsa egasini tuzatadi.
6. Migratsiyani qo'llaydi (**avval migratsiya, keyin yangi kod**).
7. Hamma xizmatni qayta quradi va ishga tushiradi.
8. `/health` javobini kutadi va qayta-qayta o'chib yonayotgan konteyner yo'qligini tekshiradi.

Biror qadam xato bersa skript shu yerda to'xtaydi va sababini yozadi.

**HEMIS'dan hammani yangilash.** Lavozim, fanlar va rasmlar har kirishda va har kecha 03:00 da o'zi yangilanadi.
Darhol kerak bo'lsa (masalan, HEMIS bilan ishlash qoidasi o'zgargan yangilanishdan keyin):

```bash
./ops/deploy.sh --hemis-sync
```

### Orqaga qaytarish

Yangi versiya ishlamasa, oxirgi zaxiraga va oldingi commitga qayting:

```bash
git log --oneline -5                      # oldingi commitni toping
git checkout <oldingi-commit>
./ops/restore.sh backups/<eng-yangi>.sql.gz
docker compose -f docker-compose.prod.yml up -d --build
```

Keyin `git checkout main` bilan asosiy branchga qayting va muammo tuzatilgach `./ops/deploy.sh`ni qayta ishga tushiring.

## 10. Xavfsizlik bo'yicha eslatmalar

- 6100-port faqat serverchi proxy'dan kirish uchun ochiq bo'lishi kerak —
  agar proxy boshqa mashinada ishlasa, firewall orqali shu portni faqat
  proxy IP-manzilidan kiritishga cheklang.
- `.env` fayli hech qachon gitga tushmasligi kerak (allaqachon
  `.gitignore`da) — sirlarni faqat serverda saqlang.
- `JWT_SECRET`, `POSTGRES_PASSWORD`, `HEMIS_CLIENT_SECRET` — har biri
  boshqa muhitlardan (dev, staging) farqli, faqat shu serverga tegishli
  qiymat bo'lishi kerak.
- Kirish, sessiya va fayl himoyasi qanday ishlashi: [`XAVFSIZLIK.md`](./XAVFSIZLIK.md).
