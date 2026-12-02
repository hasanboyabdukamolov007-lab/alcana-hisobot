"""Lavozimlar va hisobot savollari.

Har bir savol: (kalit, savol matni, turi). Turi:
  "son"   — faqat raqam (0 ham to'g'ri javob)
  "matn"  — erkin matn ("yo'q" ham to'g'ri javob)

Foiz = javob berilgan savollar / jami savollar. O'tkazib yuborilgan savol foizni tushiradi.
Shablonni o'zgartirish uchun shu faylni tahrirlang — bot va guruhdagi post o'zi moslashadi.
"""
from dataclasses import dataclass


@dataclass(frozen=True)
class Q:
    key: str
    text: str
    kind: str = "matn"  # "son" | "matn"
    label: str | None = None  # guruhdagi postda qisqa nom

    @property
    def short(self) -> str:
        return self.label or self.text.split("?")[0].split("(")[0].strip().rstrip(":")


@dataclass(frozen=True)
class Role:
    key: str
    title: str
    dept: str  # "ofis" | "sex"
    questions: tuple[Q, ...]


DEVELOPMENT = (
    Q("rivoj_manba", "📚 Shaxsiy rivojlanish: bugun nima o'qidingiz / ko'rdingiz? (kitob, kurs, video — nomi va qancha)", label="📚 Rivojlanish"),
    Q("rivoj_xulosa", "💡 Undan nimani o'rgandingiz, ishda qanday qo'llaysiz? (1–2 gap)", label="💡 O'rgangani"),
)

ROLES: dict[str, Role] = {
    r.key: r
    for r in (
        Role("nazoratchi", "Nazoratchi", "ofis", (
            Q("kechikkan", "Kechikkan xodimlar (kim, necha daqiqa)"),
            Q("kelmagan", "Kelmagan xodimlar (kim, sababi)"),
            Q("buzilish", "Qoida buzilishlari (kim, nima)"),
            Q("ogohlantirish", "Berilgan ogohlantirish va jarimalar (kimga, qancha)"),
            Q("namunali", "Namunali ishlagan xodimlar (kim, nima uchun)"),
            Q("hal_qilingan", "Hal qilingan muammolar"),
            Q("takliflar", "Xodimlardan tushgan takliflar"),
            Q("intizom", "Tartib-intizom bo'yicha qilingan ishlar"),
        )),
        Role("dizayner", "Dizayner", "ofis", (
            Q("olingan", "Bugun nechta vazifa oldingiz?", "son"),
            Q("yakunlangan", "Nechtasi yakunlandi?", "son"),
            Q("yakunlanmagan", "Yakunlanmaganlari: nomi va necha foizda (masalan: Korzinka banner — 70%)"),
        )),
        Role("sotuv", "Sotuv menejeri", "ofis", (
            Q("lid", "Nechta lid tushdi?", "son"),
            Q("sovuq", "Nechtasi sovuq mijoz?", "son"),
            Q("issiq", "Nechtasi issiq mijoz?", "son"),
            Q("sotuv", "Nechtasi sotuvga aylandi?", "son"),
            Q("avans", "Olingan avans summasi (so'm)", "son"),
            Q("eski", "Nechta eski mijoz bilan ishladingiz?", "son"),
        )),
        Role("ai", "AI xodimi", "ofis", (
            Q("olingan", "Bugun nechta vazifa oldingiz?", "son"),
            Q("yakunlangan", "Nechtasi yakunlandi?", "son"),
            Q("kontent", "Generatsiya qilingan kontent: nima, nechta, qaysi buyurtma uchun (rasm / video / matn / mokap)"),
            Q("avtomat", "Avtomatlashtirish: qaysi jarayon, nima qilindi (bot, prompt, shablon, skript)"),
            Q("yordam", "Boshqa bo'limlarga yordam (kimga, nima)"),
            Q("tejalgan", "Tejalgan vaqt, taxminan (soat)", "son"),
            Q("muammo", "Muammolar va kerakli resurslar (obuna, kompyuter kuchi, ma'lumot)"),
        )),
        Role("sex_boshligi", "Sex boshlig'i", "sex", (
            Q("olingan", "Nechta buyurtma olindi?", "son"),
            Q("tayyor", "Nechtasi tayyor?", "son"),
            Q("jarayonda", "Nechtasi jarayonda?", "son"),
            Q("kechikayotgan", "Kechikayotgan buyurtmalar va sababi"),
        )),
        Role("harf", "Harf yasovchi", "sex", (
            Q("tayyor", "Nechta harf tayyorlandi?", "son"),
            Q("jarayonda", "Nechtasi jarayonda?", "son"),
            Q("brak", "Brak: nechta va sababi (bo'lmasa — 0)"),
        )),
        Role("pechatnik", "Pechatnik", "sex", (
            Q("buyurtma", "Nechta buyurtma chop etildi?", "son"),
            Q("m2", "Jami necha m² chop etildi?", "son"),
            Q("navbat", "Navbatda nechta buyurtma bor?", "son"),
            Q("brak", "Brak: necha m² va sababi (bo'lmasa — 0)"),
            Q("uskuna", "Uskuna holati (printer, kraska, golovka)"),
        )),
        Role("montajchi", "Montajchi", "sex", (
            Q("ornatildi", "Nechta obyektga o'rnatildi? (manzillari)"),
            Q("olchov", "Nechta o'lchov olindi?", "son"),
            Q("qoldirilgan", "Qoldirilgan ishlar va sababi"),
        )),
    )
}

DEPT_TITLES = {"ofis": "🏢 Ofis", "sex": "🏭 Sex"}


def questions_for(role_key: str) -> tuple[Q, ...]:
    return ROLES[role_key].questions + DEVELOPMENT


SKIP_WORDS = {"", "-", "—", "/skip", "o'tkazish"}


def is_answered(value: str | None) -> bool:
    return value is not None and value.strip().lower() not in SKIP_WORDS


def percent(role_key: str, answers: dict[str, str]) -> int:
    qs = questions_for(role_key)
    filled = sum(1 for q in qs if is_answered(answers.get(q.key)))
    return round(filled * 100 / len(qs))


def normalize_number(text: str) -> str | None:
    """'1 500 000', '1.5', '12 ta' kabilarni tekshiradi. Raqam bo'lmasa None."""
    cleaned = text.strip().lower().replace(" ", "").replace(" ", "")
    for suffix in ("so'm", "som", "ta", "m²", "m2", "soat"):
        if cleaned.endswith(suffix):
            cleaned = cleaned[: -len(suffix)]
    cleaned = cleaned.replace(",", ".")
    if cleaned.count(".") > 1:  # 1.500.000
        cleaned = cleaned.replace(".", "")
    try:
        float(cleaned)
    except ValueError:
        return None
    return text.strip()
