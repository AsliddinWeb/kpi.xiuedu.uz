"""Shaxsiy ish reja katalogi.

Manba: "Oliy ta'lim muassasasi professor-o'qituvchilar tarkibining o'quv yuklamasi hamda o'quv-uslubiy,
ilmiy-tadqiqot va «ustoz-shogird» ishlarini belgilash qoidalari" (Adliya vazirligida 2018-yil 8-oktabrda
3076-son bilan ro'yxatga olingan, 20.01.2025 dagi 3076-2 tahriri; lex.uz/docs/-3967278).

1-ilova - o'quv yuklamasi va vaqt me'yorlari (`hours` - bir birlik uchun soat), 2-ilova - qolgan uch bo'lim.
Qoidalar 2-ilova ishlariga soat belgilamaydi, shuning uchun ularda `hours` yo'q. DEVELOPMENT bo'limi 2-ilovada
yo'q: u KPI Nizomining malaka oshirish va xalqaro faoliyat bandlarini qamrab oladi.

`kpi` - Nizom jadvalidagi bandning kaliti (app/nizom/definition.py): shu ish qaysi bandga ball keltiradi.
"""

from dataclasses import dataclass

TEACHING, METHODICAL, RESEARCH, MENTORING, DEVELOPMENT = "teaching", "methodical", "research", "mentoring", "development"
SECTIONS = (TEACHING, METHODICAL, RESEARCH, MENTORING, DEVELOPMENT)

RECOMMENDED_TEACHING_HOURS = 400
"""Qoidalar 8-bandi: dars mashg'ulotlari yiliga kamida 400 soat bo'lishi tavsiya etiladi (majburiy emas)."""

LESSON = "1"
"""Dars mashg'ulotlari - bajarilgani HEMIS'dagi o'tilgan soatlardan avtomatik olinadi."""


@dataclass(frozen=True)
class WorkType:
    key: str
    section: str
    number: str
    name: str
    unit: str
    evidence: str
    hours: float | None = None
    max_quantity: float | None = None
    kpi: tuple[str, ...] = ()


def _t(key, name, unit, hours, evidence="Guruh jurnali", max_quantity=None, kpi=()):
    return WorkType(key, TEACHING, "".join(c for c in key if c.isdigit()), name, unit, evidence, hours, max_quantity, kpi)


def _w(section, number, name, evidence, *kpi, unit="dona", max_quantity=None):
    return WorkType(f"{section[0]}{number}", section, str(number), name, unit, evidence, None, max_quantity, kpi)


WORK_TYPES: tuple[WorkType, ...] = (
    _t(LESSON, "Dars mashg'ulotlari: ma'ruza, amaliy, seminar, laboratoriya", "akademik soat", 1),
    _t("2", "Yakuniy davlat attestatsiyasi oldidan umumlashtirilgan ma'ruza va maslahatlar", "fan (oqim)", 6, "Attestatsiya jadvali"),
    _t("3a", "Kurs ishiga rahbarlik", "kurs ishi", 2, "Guruh jurnali, kurs ishlari"),
    _t("3b", "Kurs loyihasiga rahbarlik", "kurs loyihasi", 3, "Guruh jurnali, kurs loyihalari"),
    _t("4a", "Kurs ishi himoyasini qabul qilish", "kurs ishi", 0.4, "Himoya qaydnomasi"),
    _t("4b", "Kurs loyihasi himoyasini qabul qilish", "kurs loyihasi", 0.6, "Himoya qaydnomasi"),
    _t("5a", "Yakuniy davlat attestatsiyasi: yozma shakl", "guruh", 3, "Attestatsiya komissiyasi bayonnomasi"),
    _t("5b", "Yakuniy davlat attestatsiyasi: og'zaki shakl", "talaba", 0.2, "Attestatsiya komissiyasi bayonnomasi"),
    _t("5c", "Yakuniy davlat attestatsiyasi: yozma ishlarni tekshirish", "yozma ish", 0.2, "Attestatsiya komissiyasi bayonnomasi"),
    _t("5d", "Yakuniy davlat attestatsiyasi: test shakli", "guruh", 1, "Attestatsiya komissiyasi bayonnomasi"),
    _t("6", "Nazorat, hisob va hisob-chizma ishlarini tekshirish, maslahat berish va qabul qilish", "topshiriq", 0.3),
    _t("7a", "Oraliq nazorat o'tkazish", "talaba", 0.2, "Baholash qaydnomasi"),
    _t("7b", "Yakuniy nazorat o'tkazish", "talaba", 0.3, "Baholash qaydnomasi"),
    _t("7c", "Qayta topshirishlarni qabul qilish (semestrda ko'pi bilan 20 soat)", "talaba", 0.3, "Baholash qaydnomasi"),
    _t("8a", "Bakalavrlar malaka amaliyotiga rahbarlik", "talaba-ish kuni", 0.5, "Amaliyot hisoboti"),
    _t("8b", "O'quv amaliyotiga rahbarlik", "guruh-ish kuni", 6, "Amaliyot hisoboti"),
    _t("8c", "Ishlab chiqarish yoki pedagogik amaliyot (universitet hududida)", "guruh-ish kuni", 3, "Amaliyot hisoboti"),
    _t("8d", "Ishlab chiqarish yoki pedagogik amaliyot (hududdan tashqarida)", "guruh-ish kuni", 6, "Amaliyot hisoboti"),
    _t("8e", "Individual amaliyotga rahbarlik (butun davr uchun)", "talaba", 2, "Amaliyot hisoboti"),
    _t("9a", "Bitiruv malakaviy ishiga rahbarlik (yiliga ko'pi bilan 7 talaba)", "talaba", 25, "Biriktirish buyrug'i", 7),
    _t("9b", "Bitiruv malakaviy ishiga rahbarlik: texnika sohasi (ko'pi bilan 7 talaba)", "talaba", 30, "Biriktirish buyrug'i", 7),
    _t("10a", "Bitiruv malakaviy ishi himoyasi komissiyasida ishtirok", "ish", 0.4, "Attestatsiya komissiyasi bayonnomasi"),
    _t("10b", "Magistrlik dissertatsiyasi himoyasi komissiyasida ishtirok", "dissertatsiya", 0.8, "Attestatsiya komissiyasi bayonnomasi"),
    _t("11", "Magistrantning ilmiy-pedagogik ishi va amaliyotiga rahbarlik", "magistrant", 50, "Biriktirish buyrug'i", 5),
    _t("12", "Magistrlik dissertatsiyasiga ilmiy rahbarlik", "magistrant", 50, "Biriktirish buyrug'i", 5),
    _t("13a", "Qabul va malaka imtihonlari: yozma shakl", "oqim", 3, "Komissiya bayonnomasi"),
    _t("13b", "Qabul va malaka imtihonlari: og'zaki shakl", "abituriyent", 0.3, "Komissiya bayonnomasi"),
    _t("13c", "Qabul va malaka imtihonlari: test shakli", "oqim", 1, "Komissiya bayonnomasi"),
    _t("13d", "Qabul va malaka imtihonlari: yozma ishlarni tekshirish", "yozma ish", 0.3, "Komissiya bayonnomasi"),
    _t("14a", "Doktorantga ilmiy maslahatchilik (ko'pi bilan 3 nafar)", "doktorant", 100, "Biriktirish buyrug'i", 3),
    _t("14b", "Mustaqil izlanuvchiga ilmiy rahbarlik (ko'pi bilan 3 nafar)", "izlanuvchi", 50, "Biriktirish buyrug'i", 3),
    _t("15", "Ochiq, muammoli yoki integratsiyalashgan ma'ruza, master-klass", "akademik soat", 5, "Kafedra bayonnomasi, dars tahlili"),
    _t("16", "Qayta tayyorlash va malaka oshirish kurslarida dars berish", "hafta", 36, "Kurs jadvali"),
    _t("17a", "Sirtqi ta'lim nazorat ishlariga taqriz", "nazorat ishi", 0.75, "Taqrizlar"),
    _t("17b", "Sirtqi ta'lim nazorat ishi bo'yicha suhbat", "nazorat ishi", 0.25, "Suhbat qaydnomasi"),

    _w(METHODICAL, 1, "Ma'ruza matnlari, masalalar to'plami, laboratoriya va ijodiy ishlar bo'yicha uslubiy qo'llanma", "Uslubiy kengash tavsiyasi", "method_guide"),
    _w(METHODICAL, 2, "Tarqatma material, elektron o'quv dasturi, videodars, taqdimot", "Joriy yilda foydalanilgan materiallar", "content.video", "content.slides", "hemis_activity.resources"),
    _w(METHODICAL, 3, "Darslik va o'quv qo'llanma yozish, nashrga tayyorlash", "Kengash tavsiyasi, nashr ruxsatnomasi", "textbook", "study_guide"),
    _w(METHODICAL, 4, "Darslik va o'quv qo'llanmani qayta ishlab nashr etish", "Kengash tavsiyasi, nashr ruxsatnomasi", "textbook", "study_guide"),
    _w(METHODICAL, 5, "Uslubiy qo'llanma, ko'rsatma va risola tayyorlash", "Kengash tavsiyasi", "method_guide"),
    _w(METHODICAL, 6, "Fanning o'quv-uslubiy majmuasi va elektron modul papkasi", "O'quv jarayonida qo'llanilgani", "hemis_activity.resources", "content.syllabus"),
    _w(METHODICAL, 7, "Mavjud laboratoriya ishini yangilash", "Kafedra bayonnomasi, yangi ko'rsatma"),
    _w(METHODICAL, 8, "Yangi (shu jumladan virtual) laboratoriya ishini yaratish", "Kafedra bayonnomasi, yangi ko'rsatma"),
    _w(METHODICAL, 9, "Malaka talabi, namunaviy o'quv reja va yangi fan dasturi", "Joriy yilda tasdiqlangan hujjat", "content.syllabus"),
    _w(METHODICAL, 10, "Fanning ishchi dasturi va sillabusi", "Kafedra bayonnomasi", "content.syllabus"),
    _w(METHODICAL, 11, "Darslik va o'quv materiallarini tarjima qilish", "Buyruq va kengash qarori"),
    _w(METHODICAL, 12, "Oraliq va yakuniy nazorat uchun test va topshiriqlar bazasi", "Kafedra bayonnomasi", "content.tests"),

    _w(RESEARCH, 13, "Ilmiy maqola, tezis, patent va dasturiy ta'minot", "Joriy yilda chop etilgan ish yoki guvohnoma",
       "publications.scopus", "publications.oak", "publications.impact", "publications.theses", "intellectual_property"),
    _w(RESEARCH, 14, "Monografiya, risola, tahliliy material, ijodiy ish", "Joriy yilda chop etilgan ish", "publications.monograph"),
    _w(RESEARCH, 15, "Shaxsiy ijodiy ishlar katalogi va yangi loyihalar", "Joriy yilda bajarilgan ish"),
    _w(RESEARCH, 16, "Darslik, monografiya va qo'llanmalarni tahrir qilish", "Joriy yilda chop etilgan ish"),
    _w(RESEARCH, 17, "Kengash tasdiqlagan mavzu bo'yicha ilmiy tadqiqot, grant loyihalari", "Ilmiy hisobot", "grants", "funding.over5", "funding.upto5"),
    _w(RESEARCH, 18, "Darslik, dissertatsiya, avtoreferat va maqolalarga taqriz", "Yozilgan taqrizlar"),
    _w(RESEARCH, 19, "PhD yoki DSc dissertatsiyasini tayyorlash va himoya qilish (3 o'quv yiligacha)", "Ilmiy kengash bayonnomasi", "dissertation.phd", "dissertation.dsc", "dissertation"),
    _w(RESEARCH, 20, "Ilmiy jurnal tahririyat hay'ati a'zoligi", "Jurnal soni va hujjatlar"),
    _w(RESEARCH, 21, "Talabalarning ilmiy va ijodiy ishlariga rahbarlik", "Talabalarning chop etilgan ishlari"),
    _w(RESEARCH, 22, "Talabalar ilmiy to'garagiga rahbarlik", "To'garak rejasi va hisoboti", "clubs"),
    _w(RESEARCH, 23, "Ilmiy yoki uslubiy anjuman va seminar tashkil etish", "O'tkazilgani haqida ma'lumot", "science_events"),
    _w(RESEARCH, 24, "Ilmiy yoki uslubiy kengash a'zoligi", "Tasdiqlovchi hujjat"),

    _w(MENTORING, 25, "Yangi talabalarni moslashtirish, shaxsiy hujjatlar jildi, bo'sh vaqtini rejalashtirish", "Hujjatlar jildi"),
    _w(MENTORING, 26, "Olimlar, iqtidorli talabalar va ish beruvchilar bilan uchrashuvlar", "Bayonnoma, foto yoki video", "practitioners"),
    _w(MENTORING, 27, "Baholash tizimini tushuntirish va o'quv yordami", "Talabalar o'zlashtirishi", "hemis_activity.mastery"),
    _w(MENTORING, 28, "Talabalarning shaxsiy va o'quv muammolarini hal etishda ko'maklashish", "Guruh tahlili"),
    _w(MENTORING, 29, "Ta'lim va kasb tanlash bo'yicha yo'l-yo'riq", "Soha ish beruvchilari haqida ma'lumot"),
    _w(MENTORING, 30, "O'zlashtirishi past talabalar bilan qo'shimcha ishlash", "Jadval, o'zlashtirish ko'rsatkichi"),
    _w(MENTORING, 31, "Fanlar ahamiyati va bitiruvchiga talablarni tushuntirish", "Bitiruvchilar tayyorgarligi"),
    _w(MENTORING, 32, "Talaba kamolotini kuzatib borish", "Talaba haqida ma'lumot"),
    _w(MENTORING, 33, "Ota-onalar bilan ishlash", "Suhbatni tasdiqlovchi hujjat"),
    _w(MENTORING, 34, "Yangi g'oyalar, bahs-munozara, seminar va davra suhbatlari", "Tasdiqlovchi hujjat", "initiative"),
    _w(MENTORING, 35, "Talabalarni xabardor qilish va OAVda chiqishlar", "Chiqish havolasi", "media"),
    _w(MENTORING, 36, "Bitiruvchilar bandligini kuzatish, ish beruvchilar bilan uchrashuv", "Bandlik ko'rsatkichi", "admission.employment"),
    _w(MENTORING, 37, "Maktab o'quvchilarini kasbga yo'naltirish", "Kengash tasdiqlagan hisobot", "admission.recruit", "outreach_lessons"),
    _w(MENTORING, 38, "Talabani Prezident va nomdor stipendiya, olimpiada va tanlovlarga tayyorlash (ko'pi bilan 2 talaba)", "Ishtirok hujjati", "student_winners", unit="talaba", max_quantity=2),
    _w(MENTORING, 39, "Sport, madaniy-ma'rifiy va ijodiy tadbirlar", "Ma'naviyat bo'limi rejasi va hisoboti", "student_events"),
    _w(MENTORING, 40, "Talabalar ijodiy ko'rgazmasiga rahbarlik", "Ishtirokni tasdiqlovchi hujjat"),
    _w(MENTORING, 41, "Tashkilotlarda ma'ruza, OAVda va huquqiy targ'ibot bo'yicha chiqishlar", "Ma'naviyat bo'limiga topshirilgan hujjat", "media"),

    _w(DEVELOPMENT, 1, "Malaka oshirish (mahalliy)", "Sertifikat", "qualification.local"),
    _w(DEVELOPMENT, 2, "Stajirovka", "Buyruq, sertifikat", "qualification.internship"),
    _w(DEVELOPMENT, 3, "Xalqaro almashinuv dasturida ishtirok", "Buyruq, taklifnoma", "qualification.exchange"),
    _w(DEVELOPMENT, 4, "Xorijiy til sertifikatini olish", "Sertifikat", "languages"),
    _w(DEVELOPMENT, 5, "Xorijiy OTMda dars berish", "Taklifnoma, sertifikat", "foreign.teaching"),
    _w(DEVELOPMENT, 6, "Xorijiy mutaxassisni darsga jalb qilish", "Buyruq, dars jadvali", "foreign.experts"),
    _w(DEVELOPMENT, 7, "Xorijlik talabalarni jalb qilish, xalqaro aloqalarni mustahkamlash", "Shartnoma yoki buyruq", "foreign.students"),
)

BY_KEY = {w.key: w for w in WORK_TYPES}
CUSTOM = "custom"
"""O'qituvchi o'zi nomlagan ish (o'quv yuklamasidan boshqa bo'limlarda)."""
