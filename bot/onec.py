"""1C bilan ulanish: har kungi bonus/jarima yozuvlarini 1C HTTP-servisiga yuboradi.

Har yozuvning kaliti — "xodim:sana". Yozuv o'zgarsa (admin sababli qildi, dam olish kuni belgiladi)
bot uni qayta yuboradi, 1C o'sha kalit bo'yicha ustidan yozadi. Kun hisobdan chiqsa — holat "bekor", summalar 0.
Faqat o'zgargan yozuvlar yuboriladi. Xato bo'lsa — keyingi urinishda qaytadan.

Oylik qoralama: har yuborishdan keyin bot oy bo'yicha jami summalarni /qoralama ga yuboradi.
1C bonus (hisoblash) va jarima (ushlab qolish) hujjatlarini O'TKAZMASDAN — qoralama sifatida
yaratadi yoki yangilaydi. Buxgalter tekshirib o'zi o'tkazadi. O'tkazilgan hujjatga bot tegmaydi.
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
from .logic import BONUS, JARIMA, KECH, SABABLI, Ledger, month_bounds
from .templates import ROLES

log = logging.getLogger("alcana.1c")

HOLAT = {BONUS: "bonus", KECH: "bonus", JARIMA: "jarima", SABABLI: "sababli"}


@dataclass(frozen=True)
class OneC:
    url: str
    user: str
    password: str
    timeout: int = 30
    drafts: bool = True  # oylik qoralama hujjatlar

    @property
    def draft_url(self) -> str:
        base = self.url.rstrip("/")
        return (base.rsplit("/", 1)[0] if base.endswith("/hisobot") else base) + "/qoralama"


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


def _request(conf: OneC, url: str, payload: dict) -> dict:
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(url, data=body, method="POST",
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
        return data


def post(conf: OneC, batch: list[dict]) -> None:
    data = _request(conf, conf.url, {"manba": "alcana-bot", "yozuvlar": batch})
    if not data.get("ok"):
        raise RuntimeError(f"1C rad etdi: {json.dumps(data, ensure_ascii=False)[:300]}")


# --- oylik qoralama hujjatlar ---
def month_totals(db: DB, led: Ledger, year: int, month: int, now: datetime) -> tuple[list[dict], list[str]]:
    """Oy bo'yicha har xodimning yopilgan kunlardagi bonus/jarima jami. Tabelsizlar — alohida ro'yxat."""
    from .texts import explain  # aylanma importdan qochish
    out, missing = [], []
    for em in led.month(year, month, now):
        closed = {d: st for d, st in em.days.items() if st in HOLAT and led.is_closed(d, now)}
        bonus_kun = sum(1 for st in closed.values() if st in (BONUS, KECH))
        jarima_kun = sum(1 for st in closed.values() if st == JARIMA)
        if not bonus_kun and not jarima_kun:
            continue
        if not em.emp.tabel:
            missing.append(em.emp.full_name)
            continue
        em.days = closed
        out.append({
            "tabel": em.emp.tabel,
            "fish": em.emp.full_name,
            "lavozim": ROLES[em.emp.role].title if em.emp.role in ROLES else em.emp.role,
            "bonus_kun": bonus_kun, "jarima_kun": jarima_kun,
            "bonus": bonus_kun * led.bonus, "jarima": jarima_kun * led.fine,
            "izoh": explain(em, led),
        })
    out.sort(key=lambda r: r["fish"])
    return out, missing


def draft_months(today: date) -> list[tuple[int, int]]:
    start = sync_start(today)
    months = [(start.year, start.month)]
    if (today.year, today.month) not in months:
        months.append((today.year, today.month))
    return months


async def sync_drafts(conf: OneC, db: DB, led: Ledger, now: datetime) -> list[str]:
    """Oylik qoralamalarni yangilaydi (faqat summalar o'zgargan bo'lsa). Qaytaradi: adminga xabarlar."""
    import asyncio
    notes = []
    for year, month in draft_months(now.date()):
        ym = f"{year}-{month:02d}"
        rows, _ = month_totals(db, led, year, month, now)
        digest = hashlib.sha1(json.dumps(rows, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
        state = db.get_setting(f"draft:{ym}") or ""
        if state in (digest, "locked"):
            continue
        start, end = month_bounds(year, month)
        payload = {"manba": "alcana-bot", "oy": ym, "holat": "qoralama",
                   "hisob_sanasi": min(end, now.date()).isoformat(), "xodimlar": rows}
        data = await asyncio.to_thread(_request, conf, conf.draft_url, payload)
        if data.get("ok"):
            db.set_setting(f"draft:{ym}", digest)
            docs = ", ".join(f"{h.get('turi')} №{h.get('nomer')}" for h in data.get("hujjatlar", []) if h.get("nomer"))
            notes.append(f"📝 {ym}: 1C qoralama yangilandi" + (f" ({docs})" if docs else "") + ".")
        elif data.get("otkazilgan"):
            db.set_setting(f"draft:{ym}", "locked")
            notes.append(f"🔒 {ym}: 1C da hujjat allaqachon o'tkazilgan — bot uni o'zgartirmadi. "
                         f"Yangi tuzatishlar bo'lsa, buxgalter hujjatni o'tkazishdan chiqarsin, keyin /1c.")
        else:
            raise RuntimeError(f"1C qoralamani rad etdi: {json.dumps(data, ensure_ascii=False)[:300]}")
    return notes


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
