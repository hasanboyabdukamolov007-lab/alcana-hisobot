"""Lavozimlar va hisobot savollari.

Har bir savol: (kalit, savol matni, turi). Turi:
  "son"   — faqat raqam (0 ham to'g'ri javob)
  "sonli" — avval raqam, keyin izoh: "2 — Ali 15 daq, Vali 30 daq" (bo'lmasa 0)
  "matn"  — erkin matn ("yo'q" ham to'g'ri javob)

Foiz = javob berilgan savollar / jami savollar. O'tkazib yuborilgan savol foizni tushiradi.
Shablonni o'zgartirish uchun shu faylni tahrirlang — bot va guruhdagi post o'zi moslashadi.
"""
import re
from dataclasses import dataclass


@dataclass(frozen=True)
class Q:
    key: str
    text: str
    kind: str = "matn"  # "son" | "sonli" | "matn"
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
            Q("kechikkan", "Kechikkanlar: nechta va kim (necha daqiqa)", "sonli", "Kechikkanlar"),
            Q("kelmagan", "Kelmaganlar: nechta va kim (sababi)", "sonli", "Kelmaganlar"),
            Q("buzilish", "Qoida buzilishlari, ogohlantirish va jarimalar: nechta, kim, nima, qancha", "sonli",
              "Buzilishlar / jarimalar"),
            Q("namunali", "Namunali ishlagan xodimlar (kim, nima uchun)", label="Namunali ishlaganlar"),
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
        Role("olchov", "O'lchov oluvchi", "sex", (
            Q("chiqildi", "Nechta obyektga chiqdingiz?", "son"),
            Q("olchov", "Nechta o'lchov olindi?", "son"),
            Q("manzil", "Manzillar va mijozlar (qisqacha: qayer, kim, nima o'lchandi)"),
            Q("topshirildi", "Nechtasi dizaynerga / sexga topshirildi?", "son"),
            Q("qoldirilgan", "Qoldirilgan yoki ko'chirilgan o'lchovlar va sababi"),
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


def leading_number(text: str) -> int | None:
    m = re.match(r"\s*(\d+)", text)
    return int(m.group(1)) if m else None


HINTS = {"son": "raqam", "sonli": "avval raqam, keyin kim: «2 — Ali 15 daq, Vali 30 daq». Bo'lmasa 0"}


def validate(q: Q, text: str) -> str | None:
    """Xato bo'lsa — xodimga ko'rsatiladigan matn."""
    if not is_answered(text):
        return None
    if q.kind == "son" and normalize_number(text) is None:
        return "Raqam yozing (masalan: 5). Bo'lmasa — 0."
    if q.kind == "sonli" and leading_number(text) is None:
        return "Avval raqam yozing, keyin kimligini: «2 — Ali 15 daq, Vali 30 daq». Hech kim bo'lmasa — 0."
    return None
