"""Nizom 3.2-bandidagi ikkala baholash jadvalining aynan nusxasi.

Bu fayl - KPI shablonlarining yagona manbasi. Raqamlar (`number`) va bandcha harflari
(`letter`) imzolangan hujjatdagi T/r ustuni bilan bir xil, shu jumladan hujjatning
o'zidagi takror raqamlar ham (2-jadvalda "9" ikki marta, "5" va "8" yo'q).

`key` - ikkala jadvalda ma'nosi bir xil bandlarni bog'laydi. O'qituvchining toifasi yil
o'rtasida o'zgarsa (assistent -> katta o'qituvchi), yuklangan hujjatlari shu kalit
orqali yangi jadvalning mos bandiga ko'chiriladi.
"""

from dataclasses import dataclass, field


@dataclass(frozen=True)
class SubItem:
    letter: str
    key: str
    label: str
    max_score: float
    # Nizom: "mualliflarga bo'linganda N baldan oshmaydi" - bitta ish uchun bitta muallif oladigan eng ko'p ball.
    per_author_cap: float | None = None


@dataclass(frozen=True)
class Indicator:
    number: str
    key: str
    name: str
    max_score: float
    # Nizom: "Ballar barcha mualliflar o'rtasida teng taqsimlanadi".
    split_by_authors: bool = False
    requires_file: bool = True
    sub_items: tuple[SubItem, ...] = field(default=())
    # Alohida ballanmaydigan, faqat yo'l-yo'riq: nima yuklash mumkin. Hujjat bandning o'ziga bitta umumiy yuklanadi
    # va mas'ul butun band chegarasida ball qo'yadi (bazada `kpi_indicators.description`, har qator alohida).
    hints: tuple[str, ...] = field(default=())


@dataclass(frozen=True)
class Category:
    code: str
    name: str
    max_score: float
    indicators: tuple[Indicator, ...]
    is_bonus: bool = False


@dataclass(frozen=True)
class Table:
    track: str
    annex_code: str
    name: str
    categories: tuple[Category, ...]


METHODICAL, INTERNATIONAL, SCIENCE, SOCIAL, LEADERSHIP = (
    "methodical",
    "international",
    "science",
    "social",
    "leadership",
)
CATEGORY_CODES = (METHODICAL, INTERNATIONAL, SCIENCE, SOCIAL, LEADERSHIP)
REVIEWABLE_CATEGORY_CODES = (METHODICAL, INTERNATIONAL, SCIENCE, SOCIAL)

# Rahbar roli -> 25-band (darajasizlarda 24-band) bandchasi kaliti.
LEADER_SLOTS = {
    "rector": "leadership.rector",
    "prorektor_birinchi": "leadership.first",
    "prorektor_oquv": "leadership.academic",
    "prorektor_xalqaro": "leadership.international",
}


def _hemis(number: str) -> Indicator:
    return Indicator(
        number, "hemis_activity", "Professor-o'qituvchilarning HEMIS (hemis.xiuedu.uz) axborot tizimidagi faolligi", 3,
        sub_items=(
            SubItem("a", "hemis_activity.resources", "HEMIS axborot tizimida professor-o'qituvchilar tomonidan yaratilgan sifatli resurslar (ilmiy, uslubiy va tarbiyaviy)", 2),
            SubItem("b", "hemis_activity.mastery", "HEMIS axborot tizimida talabalarning o'zlashtirish ko'rsatkichi", 1),
        ),
    )


def _practitioners(number: str) -> Indicator:
    return Indicator(
        number, "practitioners",
        "O'quv jarayoniga amaliyotchi (davlat boshqaruv organlari, xo'jalik va birlashmalar rahbarlari va o'rinbosarlari)ni jalb qilinganligi yoki sayyor dars mashg'ulotlar o'tkazilganligi hamda dars mashg'ulotlariga mutaxassislarni jalb etganligi",
        2,
    )


def _survey(number: str, score: float) -> Indicator:
    return Indicator(
        number, "teaching_quality",
        "O'qitish sifati darajasi (semestr yakuni bo'yicha o'tkaziladigan talabalar o'rtasidagi anonim (ijtimoiy) so'rovnoma natijalariga ko'ra aniqlanadi)",
        score, requires_file=False,
    )


def _qualification(number: str, total: float, internship: float) -> Indicator:
    return Indicator(
        number, "qualification", "Pedagog xodimlarning malaka oshirganligi", total,
        sub_items=(
            SubItem("a", "qualification.local", "Pedagog xodimlarning malaka oshirganligi (Mahalliy)", 2),
            SubItem("b", "qualification.internship", "Pedagog xodimlarning malaka oshirganligi / (stajirovka) dasturdagi ishtiroki", internship),
            SubItem("c", "qualification.exchange", "Xalqaro almashinuv dasturlarida ishtiroki", 2),
        ),
    )


def _languages(number: str) -> Indicator:
    return Indicator(number, "languages", "Professor-o'qituvchilarning xorijiy tillarni bilish darajasi (B1, B2, C1 va boshqa tan olingan sertifikatlar)", 3)


def _foreign(number: str, total: float, a: float, b: float, d: float) -> Indicator:
    return Indicator(
        number, "foreign",
        "Professor-o'qituvchilarni xorijiy (QS, THE, ARWU TOP-1000 talik) OTMlarida dars mashg'ulotlarini olib borganligi, xorijlik olimlar (ekspert, mutaxassis)ni universitetga dars mashg'ulotlarini olib borishga jalb qilganligi yoki universitetga xorijlik talabalarni jalb qilganligi va universitet bilan xalqaro aloqalarni mustahkamlashda qo'shgan hissasi",
        total,
        sub_items=(
            SubItem("a", "foreign.teaching", "Xorijiy OTMlarda dars mashg'ulotlarini olib borganligi", a),
            SubItem("b", "foreign.experts", "Xorijiy mutaxassislarni universitetga dars mashg'ulotlarini olib borishga jalb qilganligi", b),
            SubItem("d", "foreign.students", "Xorijlik talabalarni jalb qilganligi, xalqaro aloqalarni mustahkamlashda qo'shgan hissasi", d),
        ),
    )


def _publications(number: str, citation_unit: str) -> Indicator:
    return Indicator(
        number, "publications", "Ilmiy nashrlarda chop etgan maqolalar va monografiya", 14, split_by_authors=True,
        sub_items=(
            SubItem("a", "publications.theses", "Xalqaro va respublika ilmiy-amaliy konferensiyalarda chop etilgan tezislar (mualliflarga bo'linganda 1 baldan oshmaydi)", 2, 1),
            SubItem("b", "publications.oak", "OAK e'tirof etgan jurnallarda (mualliflarga bo'linganda 3 baldan oshmaydi)", 3, 3),
            SubItem("d", "publications.impact", "\"Impakt-faktor\" jamlanmasiga kiruvchi jurnallarda chop etilgan maqolalar (mualliflarga bo'linganda 2 baldan oshmaydi)", 2, 2),
            SubItem("e", "publications.scopus", "Scopus, Web of Science jurnallari va Scopus konferensiyalarida chop etilgan maqolalar (mualliflarga bo'linganda 4 baldan oshmaydi)", 4, 4),
            SubItem("f", "publications.citations", f"Xalqaro ko'rsatkichlarga ko'ra universitet professor-o'qituvchilari nashrlariga iqtiboslar (H-indeks) \"Web of Science\", \"Scopus\" va \"Google Scholar\" bazalari bo'yicha mavjudligi (har bir baza uchun {citation_unit} balldan)", 3),
            SubItem("g", "publications.monograph", "Respublika yoki xalqaro miqyosida chop etilgan monografiya", 2),
        ),
    )


def _funding(number: str) -> Indicator:
    return Indicator(
        number, "funding", "Universitet va kafedralar moddiy-texnik bazasini mustahkamlash uchun xo'jalik shartnomalar asosida mablag'lar jalb etish", 2,
        sub_items=(
            SubItem("a", "funding.over5", "5 mln so'mdan oshsa", 2),
            SubItem("b", "funding.upto5", "5 mln so'mgacha", 1),
        ),
    )


def _awards(number: str) -> Indicator:
    return Indicator(
        number, "awards", "Davlat mukofotlari, faxriy unvonlar, ko'krak nishonlari, xalqaro va respublika darajasidagi e'tiroflar", 2,
        sub_items=(
            SubItem("a", "awards.state", "Davlat mukofotlari", 1),
            SubItem("b", "awards.honorary", "Faxriy unvonlar, ko'krak nishonlari, xalqaro va respublika darajasidagi e'tiroflar", 1),
        ),
    )


def _social(numbers: tuple[str, str, str, str, str], initiative: float) -> tuple[Indicator, ...]:
    return (
        Indicator(numbers[0], "media", "OAV yoki ijtimoiy tarmoqlarda universitet va mamlakatda amalga oshirilayotgan islohotlar yuzasidan chiqishlar qilganligi", 4),
        Indicator(numbers[1], "initiative", "Bevosita o'zining tashabbusi bilan ma'naviy-ma'rifiy, adabiy uchrashuvlar, intellektual o'yinlar, mushoira kechalari, turli tanlovlar tashkil etganligi", initiative),
        Indicator(numbers[2], "student_events", "Talabalar bilan tarbiyaviy ish bo'yicha tadbirlarda ishtirok etish: ma'naviy-ma'rifiy ishlar, sport klublari, madaniy tadbirlar va Universitetga biriktirilgan mahallalar va maktablarda tadbirlar olib borish hamda boshqalar", 5),
        _awards(numbers[3]),
        Indicator(numbers[4], "discipline", "Universitetning Ichki tartib qoidalari, Korrupsiyaga qarshi kurashish bo'yicha tadbirlar, Odob-axloq kodeksi hamda mehnat shartnomasida belgilangan vazifalarni o'z vaqtida va sifatli bajarish holati", 5, requires_file=False),
    )


def _leadership(number: str) -> Category:
    return Category(
        LEADERSHIP, "Universitet rahbariyati tomonidan qo'shimcha beriladigan ballar", 10, is_bonus=True,
        indicators=(
            Indicator(
                number, "leadership", "Rektor va prorektorlar tomonidan professor-o'qituvchilarga fidoyiligi, tashkilotchiligi, tashabbuskorligi va shaxsiy namunasi uchun beriladigan tavsiya ballar", 10, requires_file=False,
                sub_items=(
                    SubItem("a", "leadership.rector", "Rektor", 2.5),
                    SubItem("b", "leadership.first", "Birinchi prorektor", 2.5),
                    SubItem("c", "leadership.academic", "O'quv ishlari bo'yicha prorektor", 2.5),
                    SubItem("d", "leadership.international", "Xalqaro hamkorlik, ilmiy ishlar va innovatsiyalar bo'yicha prorektor", 2.5),
                ),
            ),
        ),
    )


TITLED = Table(
    track="titled", annex_code="1", name="Ilmiy daraja va unvonga ega professor-o'qituvchilar",
    categories=(
        Category(METHODICAL, "O'quv-uslubiy ishlar", 36, (
            Indicator("1", "content", "Ta'lim jarayoni uchun sifatli o'quv kontentlari yaratish", 5, hints=(
                "a) Ta'lim yo'nalishlari va mutaxassisliklari bo'yicha sillabus tayyorlash",
                "b) Videodarslar",
                "c) Taqdimotlar",
                "d) Test va topshiriqlar (mustaqil ta'lim va boshqalar)",
            )),
            Indicator("2", "textbook", "Darslik chop etish (Ballar barcha mualliflar o'rtasida teng taqsimlanadi)", 7, split_by_authors=True),
            Indicator("3", "study_guide", "O'quv qo'llanma chop etish (Ballar barcha mualliflar o'rtasida teng taqsimlanadi)", 6, split_by_authors=True),
            Indicator("4", "method_guide", "Uslubiy ko'rsatma va uslubiy qo'llanmalar chop etish (Ballar barcha mualliflar o'rtasida teng taqsimlanadi)", 1, split_by_authors=True),
            _hemis("5"),
            _practitioners("6"),
            _survey("7", 2),
            Indicator("8", "outreach_lessons", "Mahalliy OTMlar, Professional ta'lim muassasalari, texnikumlar, akademik litseylar va umumta'lim maktablarida dars mashg'ulotlarini o'tish", 3),
            _qualification("9", 7, 3),
        )),
        Category(INTERNATIONAL, "Xalqaro faoliyat hamda qayta tayyorlash va malaka oshirish va xalqaro darajadagi sertifikatlar", 10, (
            _languages("10"),
            _foreign("11", 7, 3, 3, 2),
        )),
        Category(SCIENCE, "Ilmiy ishlari", 34, (
            _publications("12", "0,5"),
            Indicator("13", "dissertation", "Pedagog xodimning dissertatsiya himoyasi, Fan doktori (DSc), (maslahatchilik) yoki Falsafa fanlari bo'yicha doktori (PhD) ilmiy rahbarligi (tasdiqlangan avtoreferat yoki diplom ilova qilinadi) va ilmiy unvon olganligi", 6, sub_items=(
                SubItem("a", "dissertation.dsc", "Fan doktori (DSc) yoki Professorlik", 3),
                SubItem("b", "dissertation.phd", "Falsafa fanlari doktori (PhD) va dotsentlik", 3),
            )),
            Indicator("14", "intellectual_property", "Mualliflikda olgan Intellektual mulk ob'yektlari (Ixtiro, patent, mualliflik guvohnomalari, AKT dasturlari va h.k.)", 3),
            Indicator("15", "science_events", "Universitet nomidan ilmiy tadbirlarni tashkil etish, ilmiy anjumanlarda faol ishtirok etish (ma'ruza, ko'rgazma, yarmarka, seminar, tanlovlar)", 2),
            Indicator("16", "student_winners", "Talabalarni Prezident, nomdor stipendiyalarga (rahbarligi) va boshqa (xalqaro) tanlovlarga tayyorlash (g'olib bo'lganda)", 3),
            _funding("17"),
            Indicator("18", "grants", "Xalqaro, respublika ilmiy texnik loyihalari bo'yicha Ilmiy grantlar va tanlovlarda ishtiroki (universitetning ishtiroki)", 3),
            Indicator("19", "clubs", "Mutaxassisligi bo'yicha to'garaklarni tashkil etish", 1),
        )),
        Category(SOCIAL, "Ijtimoiy tarbiyaviy faoliyati", 20, _social(("20", "21", "22", "23", "24"), 4)),
        _leadership("25"),
    ),
)

UNTITLED = Table(
    track="untitled", annex_code="2", name="Ilmiy daraja va unvonga ega bo'lmagan professor-o'qituvchilar",
    categories=(
        Category(METHODICAL, "O'quv-uslubiy ishlar", 36, (
            Indicator("1", "content", "Ta'lim uchun sifatli o'quv kontentlar yaratish", 5, hints=(
                "a) Ta'lim yo'nalishlari va mutaxassisliklari bo'yicha Fan (ishchi) dasturi va sillabus tayyorlash",
                "b) Videodarslar",
                "c) Taqdimotlar",
                "d) Test va topshiriqlar (mustaqil ta'lim va boshqalar)",
            )),
            Indicator("2", "textbook", "Darslik yoki o'quv qo'llanma chop etish (Ballar barcha mualliflar o'rtasida teng taqsimlanadi)", 7, split_by_authors=True),
            Indicator("3", "method_guide", "Uslubiy ko'rsatma va uslubiy qo'llanmalar chop etish (Ballar barcha mualliflar o'rtasida teng taqsimlanadi)", 3, split_by_authors=True),
            _hemis("4"),
            _practitioners("6"),
            _survey("7", 3),
            _qualification("9", 8, 4),
            Indicator("9", "admission", "Professor-o'qituvchilarning bakalavriat ta'lim yo'nalishlariga abituriyentlarni (qabul komissiyasiga) jalb etishda targ'ibot va tashviqot jarayonlarida faol ishtirok etganligi, jalb etilishi hamda bakalavr va magistrlarining bandligi va ishga joylashtirilishida ishtiroki", 3, sub_items=(
                SubItem("a", "admission.recruit", "Ta'lim yo'nalishlari va mutaxassisliklari bo'yicha talaba va magistrantlarni universitetga qabul jarayoniga jalb etish", 1),
                SubItem("b", "admission.employment", "Talabalar va magistrantlarning bandligi va ishga joylashtirishdagi ishtiroki", 2),
            )),
            Indicator("10", "outreach_lessons", "Professional ta'lim, texnikumlar, akademik litsey, umumta'lim maktablarida Mahorat darslarini o'tish", 2),
        )),
        Category(INTERNATIONAL, "Xalqaro faoliyat hamda xalqaro darajadagi sertifikatlar", 8, (
            _languages("11"),
            _foreign("12", 5, 2, 2, 1),
        )),
        Category(SCIENCE, "Ilmiy-uslubiy ishlari", 34, (
            _publications("13", "1"),
            Indicator("14", "dissertation", "Pedagog xodimning dissertatsiya himoyasi, Falsafa doktori (PhD) himoyasi", 5),
            Indicator("15", "intellectual_property", "Mualliflikda olgan Intellektual mulk ob'ektlari (Ixtiro, patent, mualliflik guvohnomalari, AKT dasturlari va h.k.)", 4),
            Indicator("16", "science_events", "Universitet nomidan ilmiy tadbirlarni tashkil etish, ilmiy anjumanlarda faol ishtirok etish (ma'ruza, ko'rgazma, yarmarka, seminar, tanlovlar)", 3),
            Indicator("17", "student_winners", "Talabalarni Prezident, nomdor stipendiyalarga (rahbarligi) va boshqa (xalqaro) tanlovlarga tayyorlash (g'olib bo'lganda)", 3),
            _funding("18"),
            Indicator("19", "grants", "Xalqaro, respublika ilmiy texnik loyihalari bo'yicha Ilmiy grantlar va tanlovlarda ishtiroki (universitetning ishtiroki)", 3),
        )),
        # Hujjatda "Davlat mukofotlari" bandi alohida raqamsiz, 22-band ichida berilgan.
        Category(SOCIAL, "Ijtimoiy tarbiyaviy faoliyati", 22, _social(("20", "21", "22", "22", "23"), 6)),
        _leadership("24"),
    ),
)

TABLES: dict[str, Table] = {t.track: t for t in (TITLED, UNTITLED)}
