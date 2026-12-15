# Axborot xavfsizligi

Tekshiruv uchun qisqa ma'lumotnoma: qaysi himoya qayerda ishlaydi.

## Kirish

| Himoya | Amalda |
|---|---|
| Xodimlar | Faqat HEMIS (OAuth2, `state` bilan). Talabalar kiritilmaydi |
| Boshqaruv hisoblari | Alohida `/login/admin`: parol va 2 bosqichli tasdiqlash (TOTP). Production'da TOTP yoqilmaguncha boshqa bo'limlar ochilmaydi |
| Parol | Kamida 12 belgi, 4 turdan 3 tasi, ism yoki email qismi bo'lmasligi kerak. bcrypt bilan saqlanadi |
| Vaqtinchalik parol | Birinchi kirishda almashtirish majburiy |
| Parol tanlab ko'rish | 5 xato urinishdan keyin 15 daqiqa blok, qo'shimcha IP cheklovi. Hisob bor-yo'qligi javobdan bilinmaydi |
| TOTP kodi | Bir marta ishlaydi, sir bazada shifrlangan |

## Sessiya

- Kirish tokeni 15 daqiqa yashaydi va serverdagi sessiyaga bog'langan. Sessiya yopilsa, token darhol ishlamaydi.
- Yangilash tokeni har safar almashadi, bazada faqat xeshi turadi. Eski token qayta ishlatilsa, sessiya yopiladi va auditga yoziladi.
- 2 soat harakatsizlikdan keyin sessiya yopiladi.
- Cookie'lar `HttpOnly`, `SameSite=Lax`, production'da `Secure`.
- Foydalanuvchi o'z sessiyalarini **Profil**da ko'radi va yopadi.

## Ruxsatlar

Har bir so'rovda serverda tekshiriladi; interfeysda tugmani yashirish himoya hisoblanmaydi. Vazifalar ajratilgan: tekshirgan odam ball qo'ymaydi, ball qo'ygan odam natijani tasdiqlamaydi, hech kim o'z hujjati yoki akti bo'yicha qaror qilmaydi. Batafsil: [`ROLLAR.md`](./ROLLAR.md).

### HEMIS lavozimidan beriladigan rol

- Manba: server tokeni bilan olingan HEMIS xodimlar ro'yxati. Foydalanuvchi uni o'zgartira olmaydi.
- Administrator va superadministrator roli avtomatik berilmaydi.
- Lavozim o'zgarsa, rol olinadi va barcha sessiyalar yopiladi. Har bir o'zgarish auditda va administrator bildirishnomasida.
- HEMIS'ga bog'langan hisobga parol bilan kirib bo'lmaydi.
- Oqibati: HEMIS'da lavozimni o'zgartira oladigan xodim bu tizimdagi rolga ham ta'sir qiladi. HEMIS boshqaruvi hisoblari shunga yarasha himoyalanishi kerak.

## Fayllar

- Ruxsat etilgan turlar: PDF, JPG, PNG, WEBP, DOCX, XLSX, PPTX; 20 MB gacha, bir hujjatda 10 tagacha.
- Fayl ichi kengaytmasiga mosligi tekshiriladi, makrosli Office fayllari rad etiladi.
- Tasodifiy nom bilan, veb-papkadan tashqarida saqlanadi. Faqat ruxsati bor foydalanuvchiga beriladi, SHA-256 xeshi yoziladi.
- Antivirus tekshiruvi yo'q.

## Veb himoya

- Boshqa saytdan kelgan o'zgartiruvchi so'rovlar rad etiladi (`Origin`, `Sec-Fetch-Site`).
- CSP har bir sahifada bir martalik `nonce` bilan; HSTS, `nosniff`, `X-Frame-Options`.
- Barcha so'rovlar SQLAlchemy parametrlari orqali bajariladi.
- Production'da API hujjatlari (`/docs`) yopiq. Zaif sir bilan backend ishga tushmaydi.

## Audit

Kirish, xulosa, ball, akt, tasdiq, rol va sozlama o'zgarishlari kim, qachon, qaysi IP'dan qilgani bilan yoziladi. Interfeysda audit yozuvini o'chirish yoki tahrirlash yo'q.

## Server tomonida bajariladigan ishlar

1. HTTPS (TLS 1.2+) tashqi proxy'da sozlanadi; 6100-port faqat proxy uchun ochiladi.
2. Tashqi proxy mijoz IP'sini `X-Forwarded-For` orqali uzatishi va kelgan qiymatni ustidan yozishi kerak, aks holda auditdagi IP noto'g'ri bo'ladi.
3. `ops/backup.sh` cron orqali ishlaydi; nusxalar shifrlangan holda boshqa joyda saqlanadi.
4. Server va Docker obrazlari muntazam yangilanadi.
5. Rasmiy tekshiruvdan oldin mustaqil penetratsion test o'tkazish tavsiya etiladi.
