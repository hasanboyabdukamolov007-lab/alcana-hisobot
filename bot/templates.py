"""Lavozimlar va hisobot savollari.

Har bir savol: (kalit, savol matni, turi). Turi:
  "son"   — faqat raqam (0 ham to'g'ri javob)
  "sonli" — avval raqam, keyin izoh: "2 — Ali 15 daq, Vali 30 daq" (bo'lmasa 0)
  "matn"  — erkin matn ("yo'q" ham to'g'ri javob)

Foiz = javob berilgan savollar / jami savollar. O'tkazib yuborilgan savol foizni tushiradi.
Savollar va guruh shablonlari — bot/shablonlar.json (admin tasdiqlagan variant).
O'zgartirish: shu JSON faylda, keyin botni qayta ishga tushirish.
"""
import json
import re
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Q:
    key: str
    text: str
    kind: str = "matn"  # "son" | "sonli" | "matn"
    label: str | None = None  # guruhdagi postda qisqa nom
    example: str | None = None  # savol ostida ko'rsatiladigan, lavozimga mos namuna

    @property
    def short(self) -> str:
        return self.label or self.text.split("?")[0].split("(")[0].strip().rstrip(":")


@dataclass(frozen=True)
class Role:
    key: str
    title: str
    dept: str  # "ofis" | "sex"
    questions: tuple[Q, ...]
    emoji: str = ""
    post: str = ""  # guruhga tushadigan shablon: {kalit} o'rniga javob, {sana}, {fish}, {natija}


SHABLON_FILE = Path(__file__).with_name("shablonlar.json")


def _load() -> tuple[dict[str, Role], str]:
    data = json.loads(SHABLON_FILE.read_text(encoding="utf-8"))
    roles = {}
    for r in data["lavozimlar"]:
        qs = tuple(Q(q["key"], q["text"], q.get("kind", "matn"), q.get("label"), q.get("misol")) for q in r["questions"])
        roles[r["key"]] = Role(r["key"], r["title"], r["dept"], qs, r.get("emoji", ""), r["post"])
    return roles, data["xulosa"]["post"]


ROLES, SUMMARY_TEMPLATE = _load()

DEPT_TITLES = {"ofis": "🏢 Ofis", "sex": "🏭 Sex"}


def questions_for(role_key: str) -> tuple[Q, ...]:
    return ROLES[role_key].questions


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


NONE_WORDS = {"yo'q", "yoq", "yo`q", "hech kim", "hech narsa", "0"}

def hint(q: Q) -> str:
    """Savol ostidagi kichik izoh: javob turi va shu lavozimga mos namuna."""
    if q.kind == "son":
        return "raqam"
    if q.kind == "sonli":
        ex = f": «{q.example}»" if q.example else ""
        return f"avval soni, keyin tafsiloti{ex}. Bo'lmasa — 0"
    return f"masalan: {q.example}" if q.example else ""


def validate(q: Q, text: str) -> str | None:
    """Xato bo'lsa — xodimga ko'rsatiladigan matn."""
    if not is_answered(text):
        return None
    if text.strip().lower().replace("‘", "'").replace("’", "'").rstrip(".") in NONE_WORDS:
        return None  # «yo'q» — 0 degani, to'g'ri javob
    if q.kind == "son" and normalize_number(text) is None:
        return "Raqam yozing (masalan: 5). Bo'lmasa — 0."
    if q.kind == "sonli" and leading_number(text) is None:
        ex = f" Masalan: «{q.example}»." if q.example else ""
        return f"Avval sonini yozing, keyin tafsilotini.{ex} Bo'lmasa — 0 yoki «yo'q»."
    return None
