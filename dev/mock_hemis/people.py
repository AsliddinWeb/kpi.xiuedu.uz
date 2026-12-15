"""Soxta HEMIS xodimlari. Kirish sahifasida shu guruhlar bo'yicha chiqadi: har guruh - bitta vazifa."""


def person(number, name, department, jobs, degree="Darajasiz", rank="Unvonsiz", subjects=()):
    return dict(number=number, name=name, department=department, jobs=jobs, degree=degree, rank=rank,
                subjects=list(subjects), kind="employee", email=f"{number}@mock.hemis.uz")


IT, PEDAGOGY, RECTORATE = (702, "Axborot texnologiyalari kafedrasi"), (701, "Umumiy pedagogika kafedrasi"), (700, "Rektorat")

GROUPS = {
    "O'qituvchilar: hujjat yuklaydi, ish reja tuzadi": [
        person("3001", "ALIYEVA MALIKA RUSTAM QIZI", PEDAGOGY, ["Assistent"], subjects=["Umumiy pedagogika", "Pedagogik mahorat"]),
        person("3002", "KARIMOV BOBUR SHAVKATOVICH", IT, ["Dotsent"], "Falsafa doktori (PhD)", "Dotsent",
               ["Dasturlash asoslari", "Ma'lumotlar bazasi", "Kiberxavfsizlik"]),
        person("3003", "TURSUNOV JAHONGIR", IT, ["Stajyor-o'qituvchi"], subjects=["Informatika"]),
        person("3008", "ERGASHEVA ZILOLA", IT, ["Katta o'qituvchi"], "Falsafa doktori (PhD)", subjects=["Web dasturlash"]),
        person("3009", "MAHMUDOV SANJAR", PEDAGOGY, ["Assistent"], subjects=["Bolalar psixologiyasi"]),
        person("3010", "YULDASHEVA NODIRA", PEDAGOGY, ["Professor"], "Fan doktori (DSc)", "Professor", ["Didaktika"]),
    ],
    "Kafedra mudirlari: ish rejani kelishadi": [
        person("3006", "SAIDOV OYBEK", IT, ["Kafedra mudiri"], "Falsafa doktori (PhD)", "Dotsent", ["Kompyuter tarmoqlari"]),
        person("3007", "HAMIDOVA LOLA", PEDAGOGY, ["Kafedra mudiri"], "Fan doktori (DSc)", "Professor", ["Pedagogika tarixi"]),
    ],
    "Yo'nalish mas'ullari: xulosa berib, sifat bo'limiga o'tkazadi yoki qaytaradi": [
        person("4005", "RASHIDOVA DILNOZA", (711, "O'quv-uslubiy boshqarma"), ["Bo'lim boshlig'i"]),
        # Ham xodim (bo'lim boshlig'i), ham o'qituvchi: profil o'qituvchilik qatoridan olinishi kerak
        person("4004", "YUSUPOV SARDOR", (712, "Ilmiy ishlar bo'limi"), ["Bo'lim boshlig'i", "Dotsent"],
               "Falsafa doktori (PhD)", "Dotsent", ["Tadqiqot metodologiyasi"]),
        person("4006", "TOJIBOYEV FARRUX", (713, "Ma'naviy-ma'rifiy ishlar bo'limi"), ["Bo'lim boshlig'i"]),
        person("4007", "ABDULLAYEVA NILUFAR", (714, "Xalqaro hamkorlik bo'limi"), ["Bo'lim boshlig'i"]),
    ],
    "Ta'lim sifatini nazorat qilish bo'limi: ball qo'yadi": [
        person("4008", "KARIMOV AZIZ", (715, "Ta'lim sifatini nazorat qilish bo'limi"), ["Bosh mutaxassis"]),
    ],
    "Vazifasi yo'q xodim: kiradi, administratorga xabar boradi": [
        person("4009", "SOBIROVA GULNORA", (716, "Marketing va PR bo'limi"), ["Uslubchi"]),
    ],
    "Rektor va prorektorlar: yil yakunida tavsiya bali beradi": [
        person("4001", "ORTIQOV UMIDJON", RECTORATE, ["Rektor"]),
        person("4002", "NORMATOV SHERZOD", RECTORATE, ["Birinchi prorektor"]),
        person("3004", "RASULOV ANVAR", RECTORATE, ["O'quv ishlari bo'yicha prorektor", "Professor"], "Fan doktori (DSc)",
               "Professor", ["Oliy matematika"]),
        person("4003", "QOSIMOV ULUG'BEK", RECTORATE, ["Xalqaro hamkorlik bo'yicha prorektor"]),
    ],
}
PEOPLE = {p["number"]: p for people in GROUPS.values() for p in people}
