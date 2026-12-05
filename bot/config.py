"""Sozlamalar .env fayldan yoki muhit o'zgaruvchilaridan o'qiladi."""
import os
from dataclasses import dataclass, field
from datetime import time
from pathlib import Path
from zoneinfo import ZoneInfo


def _load_dotenv(path: Path) -> None:
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def _time(value: str) -> time:
    h, m = value.strip().split(":")
    return time(int(h), int(m))


@dataclass(frozen=True)
class Config:
    token: str
    admin_ids: frozenset[int]
    db_path: str
    tz: ZoneInfo
    bonus: int
    fine: int
    min_percent: int
    deadline: time
    cutoff: time  # shu vaqtgacha ogohlantirish bilan qabul qilinadi
    summary_time: time
    reminder_times: tuple[time, ...] = field(default_factory=tuple)
    onec_url: str = ""
    onec_user: str = ""
    onec_password: str = ""
    onec_drafts: bool = True
    # Ish kunlari: 0=dushanba ... 6=yakshanba
    work_weekdays: frozenset[int] = frozenset({0, 1, 2, 3, 4, 5})


def load() -> Config:
    _load_dotenv(Path(__file__).resolve().parent.parent / ".env")
    token = os.environ.get("BOT_TOKEN", "")
    if not token:
        raise SystemExit("BOT_TOKEN berilmagan. .env faylga BOT_TOKEN=... yozing.")
    admins = frozenset(
        int(x) for x in os.environ.get("ADMIN_IDS", "").replace(" ", "").split(",") if x
    )
    if not admins:
        raise SystemExit("ADMIN_IDS berilmagan. .env faylga o'zingizning Telegram ID'ingizni yozing.")
    return Config(
        token=token,
        admin_ids=admins,
        db_path=os.environ.get("DB_PATH", "data/alcana.db"),
        tz=ZoneInfo(os.environ.get("TZ_NAME", "Asia/Tashkent")),
        bonus=int(os.environ.get("BONUS", "10000")),
        fine=int(os.environ.get("JARIMA", "20000")),
        min_percent=int(os.environ.get("MIN_FOIZ", "60")),
        deadline=_time(os.environ.get("MUDDAT", "22:00")),
        cutoff=_time(os.environ.get("QABUL_OXIRI", "22:10")),
        summary_time=_time(os.environ.get("XULOSA_VAQTI", "22:10")),
        reminder_times=tuple(
            _time(t) for t in os.environ.get("ESLATMA_VAQTLARI", "18:00,20:00,21:00,21:40,22:00").split(",") if t.strip()
        ),
        onec_url=os.environ.get("ONEC_URL", ""),
        onec_user=os.environ.get("ONEC_USER", ""),
        onec_password=os.environ.get("ONEC_PASSWORD", ""),
        onec_drafts=os.environ.get("ONEC_QORALAMA", "1").strip() not in ("0", "yo'q", "false"),
        work_weekdays=frozenset(
            int(x) for x in os.environ.get("ISH_KUNLARI", "0,1,2,3,4,5").split(",") if x.strip()
        ),
    )
