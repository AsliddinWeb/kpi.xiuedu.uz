# HEMIS orqali kirish (OAuth2)

Tizimga XIU xodimlari `hemis.xiuedu.uz` orqali (o'zining mavjud HEMIS hisobi bilan) kirishlari mumkin. Bu standart OAuth2 "Authorization Code" oqimi.

## Qanday ishlaydi

1. Foydalanuvchi `/login` sahifasida **"HEMIS orqali kirish"** tugmasini bosadi → `GET /api/v1/auth/hemis/login`.
2. Backend tasodifiy `state` qiymatini yaratadi (CSRF himoyasi uchun, qisqa muddatli cookie'da saqlanadi) va foydalanuvchini HEMIS'ning `oauth/authorize` sahifasiga yo'naltiradi.
3. Foydalanuvchi HEMIS'da (odatda allaqachon login qilingan bo'lgani uchun) ruxsat beradi.
4. HEMIS foydalanuvchini bizning `HEMIS_REDIRECT_URI` manzilimizga (`/api/v1/auth/hemis/callback`) `code` va `state` bilan qaytaradi.
5. Backend `state`ni tekshiradi, `code`ni HEMIS'ning `oauth/access-token` metodiga almashtiradi, so'ng `oauth/api/user` orqali xodim profilini oladi.
6. Profil `uuid` bo'yicha, keyin xodim raqami (`employee_id_number`) bo'yicha mavjud hisobga bog'lanadi. Email bo'yicha bog'lash faqat `employee` rolidagi hisoblar uchun ishlaydi: HEMIS'da emailni o'zgartirib administrator hisobini egallab bo'lmaydi. Topilmasa, yangi hisob yaratiladi. Talabalar kiritilmaydi. HEMIS'ga bog'langan mahalliy hisobning paroli bekor qilinadi va sessiyalari yopiladi.
7. Lavozim, kafedra, ilmiy daraja va fanlar REST API orqali yangilanadi, rol lavozimdan aniqlanadi (pastga qarang). Lavozimidan vazifa chiqmagan xodim ham kiradi, chunki baholashga jalb qilingan bo'lishi mumkin. U faqat umumiy sahifalarni (Nizom, jadvallar, reyting) ko'radi va bosh sahifada «vazifa biriktirilmagan» degan izoh chiqadi. Uning birinchi kirishida administratorlarga xabar boradi. Administrator rol yoki yo'nalish biriktirgach, xabar yopiladi.
8. Sessiya ochiladi: `access_token` (15 daqiqa) va `session_refresh` (har yangilanishda almashadi) cookie'lari o'rnatiladi va foydalanuvchi `/dashboard`ga o'tadi.

Administrator va superadministrator parol bilan `/login/admin` sahifasida kiradi;
`/login` sahifasida unga «Administrator kirishi» tugmasi bor.

## Sozlash (production yoki yangi muhitda)

1. HEMIS admin panelida (`hemis.xiuedu.uz`) yangi **OAuth ilova** ro'yxatdan o'tkazing, callback (redirect) manzili sifatida aynan quyidagini bering:
   ```
   https://<sizning-domeningiz>/api/v1/auth/hemis/callback
   ```
2. Olingan `client_id` va `client_secret`ni `.env` fayliga yozing:
   ```
   HEMIS_BASE_URL=https://hemis.xiuedu.uz
   HEMIS_CLIENT_ID=...
   HEMIS_CLIENT_SECRET=...
   HEMIS_REDIRECT_URI=https://<sizning-domeningiz>/api/v1/auth/hemis/callback
   FRONTEND_BASE_URL=https://<sizning-domeningiz>
   ```
3. Konteynerlarni qayta ishga tushiring (env o'zgargani uchun): dev muhitda
   `docker compose up -d backend worker`, production serverda
   `docker compose -f docker-compose.prod.yml up -d backend worker`
   (to'liq deploy jarayoni: [`DEPLOY.md`](./DEPLOY.md)).

`HEMIS_CLIENT_ID` bo'sh bo'lsa, `/api/v1/auth/hemis/login` `503` xato qaytaradi — bu sozlanmaganini bildiradi, xato emas.

## Foydalanuvchi jadvalidagi HEMIS maydonlari

HEMIS profilidan kelgan ma'lumotlar `users` jadvalidagi `hemis_*` ustunlarida saqlanadi (`auth_provider`, `hemis_uuid`, `hemis_id`, `hemis_employee_id_number`, `hemis_login`, `hemis_type`, `hemis_roles`, `hemis_first_name/surname/patronymic`, `hemis_birth_date`, `hemis_university_id`, `hemis_phone`, `hemis_email`, `hemis_picture_url`, `hemis_last_synced_at`) — har safar HEMIS orqali kirilganda yangilanadi.

## HEMIS nimani boshqaradi

| Ma'lumot | Kim boshqaradi |
|---|---|
| Ism, rasm, lavozim, kafedra, ilmiy daraja va unvon, fanlar | HEMIS — har kirishda va har kecha soat 03:00 da yangilanadi |
| Toifa (darajali / darajasiz) va baholash jadvali | Tizim — HEMIS lavozimidan o'zi aniqlaydi. Administrator qo'lda qulflasa, avtomatika tegmaydi |
| Rol, yo'nalish mas'ulligi, o'qituvchining rahbari | Tizim — HEMIS lavozimidan aniqlaydi (quyidagi jadval). Administrator qo'lda belgilasa, avtomatika tegmaydi |
| Administrator va superadministrator | Faqat qo'lda. HEMIS lavozimi bu rolni hech qachon bermaydi |

**O'qituvchi va xodim.** HEMIS'da bir odam ikki ro'yxatda bo'lishi mumkin: o'qituvchilar (`type=teacher`) va xodimlar (`type=employee`), masalan bo'lim boshlig'i va shu bilan birga dotsent. Ikkala ro'yxat ham olinadi. Kafedra, lavozim, ilmiy daraja, unvon va rasm **o'qituvchilik** qatoridan olinadi, hatto u o'rindoshlik bo'lsa ham. O'qituvchilik qatori bo'lmasa, asosiy ish joyidan olinadi. Rol esa barcha lavozimlar bo'yicha aniqlanadi. Xodim kartasida HEMIS'dagi barcha lavozimlar «O'qituvchi» va «Xodim» belgisi bilan ko'rinadi.

**Rasm.** Server rasmni HEMIS'dan o'zi yuklab oladi va tizimda saqlaydi (`user_photos` jadvali). Rasm faqat HEMIS domenidan olinadi, 5 MB gacha bo'ladi va haqiqiy rasm ekani tekshiriladi. U 320×320 JPEG qilib qayta saqlanadi, shuning uchun ichidagi metama'lumot (EXIF) tushib qoladi. Brauzer rasmni `/api/v1/users/{id}/photo` orqali faqat tizimga kirgan holda oladi. HEMIS `http` yoki nisbiy manzil bersa ham, vaqtincha ishlamasa ham rasm ko'rinadi. Rasm manzili o'zgarmasa qayta yuklanmaydi.

Darajasiz jadval faqat **assistent** va **stajyor o'qituvchi**ga beriladi, boshqa barcha o'qituvchilar darajali. Rol ahamiyatsiz: prorektor dars bersa, unga ham jadval biriktiriladi. Lavozim yil o'rtasida o'zgarsa, hujjatlar yangi jadvalning mos bandlariga ko'chadi.

### Rol lavozimdan qanday aniqlanadi

Kod: `backend/app/services/duties.py`.

| HEMIS lavozimi va bo'limi | Tizimdagi vazifa |
|---|---|
| Rektor | Rektor |
| Birinchi prorektor; o'quv ishlari; xalqaro yoki ilmiy ishlar bo'yicha prorektor | Mos prorektor |
| Yo'nalishi yozilmagan «Prorektor» | Rol berilmaydi, administratorga xabar boradi |
| «Ta'lim sifatini nazorat qilish» bo'limidagi xodim | Ball qo'yadi |
| O'quv-uslubiy, ilmiy, ma'naviy-ma'rifiy, xalqaro bo'lim boshlig'i | Shu yo'nalish mas'uli (yo'nalishda mas'ul bo'lmasa) |
| Kafedra mudiri, dekan | Rahbar; mudir kafedrasidagi rahbari yo'q o'qituvchilarga rahbar bo'ladi |
| O'qituvchilik lavozimi | O'qituvchi (yuqoridagi vazifalar bilan birga ham) |

Rol faqat server tokeni bilan olingan xodimlar ro'yxatidan aniqlanadi, foydalanuvchi profilidan emas. Lavozim o'zgarsa, rol qaytarib olinadi, sessiyalar yopiladi, administratorlarga xabar boradi va auditga yoziladi.

## HEMIS REST API

Lavozim va fanlar OAuth profilida kelmaydi, shuning uchun alohida server-server REST API (statik token) ishlatiladi: `backend/app/services/hemis_rest.py`. Xodim `hemis_employee_id_number` orqali qidiriladi.

**Sozlash:**
1. HEMIS admin panelida ("API" yoki "Token" bo'limida) yangi token generatsiya qiling.
2. `.env` fayliga yozing:
   ```
   HEMIS_REST_BASE_URL=https://student.xiuedu.uz/rest
   HEMIS_API_TOKEN=...
   ```
3. Konteynerlarni qayta ishga tushiring.

Token sozlanmagan yoki HEMIS javob bermagan bo'lsa ham kirish ishlaydi, faqat ma'lumot oxirgi holatida qoladi.

## Haqiqiy kalitlarsiz sinash

```bash
docker compose -f docker-compose.yml -f docker-compose.hemis-mock.yml up -d
```

`dev/mock_hemis` soxta HEMIS'ni ko'taradi: kirish sahifasida vazifasi bo'yicha guruhlangan odamlar bor: o'qituvchilar, kafedra mudirlari, to'rt yo'nalish mas'ullari, sifat bo'limi, rektor va prorektorlar (ro'yxat: `dev/mock_hemis/people.py`). Faqat lokal ishlatiladi, production faylida yo'q.

## Texnik manba

Bu integratsiya HEMIS'ning rasmiy namunaviy loyihasiga asoslangan: https://github.com/homidjonov/hemis-oauth
