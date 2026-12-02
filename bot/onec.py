"""1C bilan ulanish: har kungi bonus/jarima yozuvlarini 1C HTTP-servisiga yuboradi.

Har yozuvning kaliti — "xodim:sana". Yozuv o'zgarsa (admin sababli qildi, dam olish kuni belgiladi)
bot uni qayta yuboradi, 1C o'sha kalit bo'yicha ustidan yozadi. Kun hisobdan chiqsa — holat "bekor", summalar 0.
Faqat o'zgargan yozuvlar yuboriladi. Xato bo'lsa — keyingi urinishda qaytadan.
"""
import base64
import hashlib
import json
import logging
import urllib.error
import urllib.request
from dataclasses import dataclass
from datetime import date, datetime, timedelta

from .db import DB
from .logic import BONUS, JARIMA, KECH, SABABLI, Ledger
from .templates import ROLES

log = logging.getLogger("alcana.1c")

HOLAT = {BONUS: "bonus", KECH: "bonus", JARIMA: "jarima", SABABLI: "sababli"}


@dataclass(frozen=True)
class OneC:
    url: str
    user: str
    password: str
    timeout: int = 30


def sync_start(today: date) -> date:
    """Joriy oy boshidan; oyning 1–10 kunlari o'tgan oy ham (oylik yopilguncha tuzatishlar yetib borsin)."""
    first = today.replace(day=1)
    if today.day <= 10:
        return (first - timedelta(days=1)).replace(day=1)
    return first


def records(db: DB, led: Ledger, start: date, end: date, now: datetime) -> tuple[dict[str, dict], list[str]]:
    """Yopilgan kunlar bo'yicha yozuvlar. Qaytaradi: {kalit: yozuv}, tabel raqami yo'q xodimlar."""
    out, missing = {}, []
    for em in led.period(start, end, now):
        emp = em.emp
        closed = {d: s for d, s in em.days.items() if s in HOLAT and led.is_closed(d, now)}
        if not closed:
            continue
        if not emp.tabel:
            missing.append(emp.full_name)
            continue
        for d, st in closed.items():
            rep = em.reports.get(d)
            izoh = ""
            if st == KECH:
                izoh = f"kechikib topshirgan {rep.submitted_at:%H:%M}"
            elif st == SABABLI:
                izoh = em.excuse_notes.get(d) or "sababli"
            out[f"{emp.id}:{d.isoformat()}"] = {
                "id": f"{emp.id}:{d.isoformat()}",
                "tabel": emp.tabel,
                "fish": emp.full_name,
                "lavozim": ROLES[emp.role].title if emp.role in ROLES else emp.role,
                "sana": d.isoformat(),
                "holat": HOLAT[st],
                "bonus": led.bonus if st in (BONUS, KECH) else 0,
                "jarima": led.fine if st == JARIMA else 0,
                "foiz": rep.percent if rep else None,
                "izoh": izoh,
            }
    return out, missing


def _digest(rec: dict) -> str:
    return hashlib.sha1(json.dumps(rec, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def pending(db: DB, led: Ledger, now: datetime) -> tuple[list[dict], list[str]]:
    """Yuborilishi kerak bo'lgan yozuvlar (yangi, o'zgargan yoki bekor bo'lganlar)."""
    start = sync_start(now.date())
    current, missing = records(db, led, start, now.date(), now)
    sent = db.onec_sent()
    todo = [r for k, r in current.items() if sent.get(k, ("",))[0] != _digest(r)]
    for key, (_, payload) in sent.items():
        day = date.fromisoformat(key.split(":")[1])
        if start <= day <= now.date() and key not in current:
            old = json.loads(payload)
            if old.get("holat") != "bekor":
                todo.append({**old, "holat": "bekor", "bonus": 0, "jarima": 0, "izoh": "hisobdan chiqarildi"})
    todo.sort(key=lambda r: (r["sana"], r["fish"]))
    return todo, missing


def post(conf: OneC, batch: list[dict]) -> None:
    body = json.dumps({"manba": "alcana-bot", "yozuvlar": batch}, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(conf.url, data=body, method="POST",
                                 headers={"Content-Type": "application/json; charset=utf-8"})
    if conf.user:
        token = base64.b64encode(f"{conf.user}:{conf.password}".encode()).decode()
        req.add_header("Authorization", f"Basic {token}")
    with urllib.request.urlopen(req, timeout=conf.timeout) as resp:
        text = resp.read().decode("utf-8", "replace")
        if resp.status != 200:
            raise RuntimeError(f"1C javobi {resp.status}: {text[:200]}")
        try:
            data = json.loads(text)
        except ValueError:
            raise RuntimeError(f"1C javobi JSON emas: {text[:200]}")
        if not data.get("ok"):
            raise RuntimeError(f"1C rad etdi: {text[:300]}")


def mark(db: DB, batch: list[dict], now: datetime) -> None:
    db.onec_mark([(r["id"], _digest(r) if r["holat"] != "bekor" else "bekor", json.dumps(r, ensure_ascii=False))
                  for r in batch], now)


async def sync(conf: OneC, db: DB, led: Ledger, now: datetime, batch_size: int = 200) -> tuple[int, list[str]]:
    """Yuboradi va yuborilgan sonini qaytaradi. Xato bo'lsa — exception (yuborilganlari saqlanib qoladi).
    Baza bilan ishlash asosiy oqimda, faqat HTTP so'rov alohida oqimda."""
    import asyncio
    todo, missing = pending(db, led, now)
    sent = 0
    for i in range(0, len(todo), batch_size):
        batch = todo[i:i + batch_size]
        await asyncio.to_thread(post, conf, batch)
        mark(db, batch, now)
        sent += len(batch)
    return sent, missing


def describe_error(e: Exception) -> str:
    if isinstance(e, urllib.error.HTTPError):
        return f"HTTP {e.code}: {e.read().decode('utf-8', 'replace')[:200]}"
    if isinstance(e, urllib.error.URLError):
        return f"ulanib bo'lmadi: {e.reason}"
    return str(e)
