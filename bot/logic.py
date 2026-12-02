"""Hisob-kitob: qaysi kun ish kuni, kim bonus/jarima oldi, oylik yakun.

Hamma narsa shu yerda — telegramga bog'liq emas, test qilish oson.
"""
import calendar
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta

from .db import DB, Employee, Report
from .templates import ROLES

BONUS = "bonus"        # 22:00 gacha, yetarli foiz bilan topshirdi
JARIMA = "jarima"      # topshirmadi
KECH = "kech"          # 22:00–22:10 oralig'ida topshirdi — ogohlantirish, bonus beriladi
SABABLI = "sababli"    # admin sababli deb belgilagan — na bonus, na jarima
KUTILMOQDA = "kutilmoqda"  # bugun, muddat hali o'tmagan, topshirmagan
TOPSHIRDI = "topshirdi"    # bugun, muddat o'tmagan, topshirgan (bonus bo'ladi)

WEEKDAYS = ["dushanba", "seshanba", "chorshanba", "payshanba", "juma", "shanba", "yakshanba"]
MONTHS = ["yanvar", "fevral", "mart", "aprel", "may", "iyun", "iyul", "avgust",
          "sentabr", "oktabr", "noyabr", "dekabr"]


def fmt_day(d: date) -> str:
    return f"{d:%d.%m.%Y} ({WEEKDAYS[d.weekday()]})"


def money(n: int) -> str:
    return f"{n:,}".replace(",", ".") + " so'm"


def month_bounds(year: int, month: int) -> tuple[date, date]:
    return date(year, month, 1), date(year, month, calendar.monthrange(year, month)[1])


@dataclass
class EmpMonth:
    emp: Employee
    days: dict[date, str] = field(default_factory=dict)
    reports: dict[date, Report] = field(default_factory=dict)
    excuse_notes: dict[date, str | None] = field(default_factory=dict)

    def dates(self, status: str) -> list[date]:
        return [d for d, s in sorted(self.days.items()) if s == status]

    @property
    def bonus_days(self) -> int:
        # TOPSHIRDI — bugun o'z vaqtida, yetarli foiz bilan topshirilgan: bonus aniq, faqat kun hali yopilmagan
        return len(self.dates(BONUS)) + len(self.dates(KECH)) + len(self.dates(TOPSHIRDI))

    @property
    def fine_days(self) -> int:
        return len(self.dates(JARIMA))

    @property
    def counted_days(self) -> int:
        return self.bonus_days + self.fine_days

    @property
    def avg_percent(self) -> int | None:
        vals = [r.percent for r in self.reports.values()]
        return round(sum(vals) / len(vals)) if vals else None


class Ledger:
    def __init__(self, db: DB, work_weekdays: frozenset[int], deadline: time, min_percent: int,
                 bonus: int, fine: int, cutoff: time | None = None):
        self.db = db
        self.work_weekdays = work_weekdays
        self.deadline = deadline
        self.cutoff = cutoff or deadline
        self.min_percent = min_percent
        self.bonus = bonus
        self.fine = fine

    # --- kunlar ---
    def is_workday(self, d: date, overrides=None) -> bool:
        ov = (overrides if overrides is not None else self.db.overrides()).get(d)
        if ov:
            return ov[0] == "ish"
        return d.weekday() in self.work_weekdays

    def is_closed(self, d: date, now: datetime) -> bool:
        today = now.date()
        return d < today or (d == today and now.time() >= self.cutoff)

    def due(self, emp: Employee, d: date, overrides=None) -> bool:
        """Shu kuni xodimdan hisobot talab qilinadimi."""
        if d < emp.start_day or (emp.end_day and d > emp.end_day):
            return False
        if emp.role not in ROLES:  # hisobot topshirmaydigan lavozim
            return False
        if d.weekday() in emp.off_weekdays and (emp.off_since is None or d >= emp.off_since):  # /haftalik
            ov = (overrides if overrides is not None else self.db.overrides()).get(d)
            if not (ov and ov[0] == "ish"):  # /ishkuni bilan belgilangan kun baribir talab qilinadi
                return False
        return self.is_workday(d, overrides)

    def deadline_at(self, d: date, tz) -> datetime:
        return datetime.combine(d, self.deadline, tzinfo=tz)

    def cutoff_at(self, d: date, tz) -> datetime:
        return datetime.combine(d, self.cutoff, tzinfo=tz)

    # --- holat ---
    def status(self, emp: Employee, d: date, now: datetime, report: Report | None,
               excused: bool, overrides=None) -> str | None:
        if not self.due(emp, d, overrides):
            return None
        good = report is not None and report.percent >= self.min_percent
        if excused and not good:
            return SABABLI
        if not self.is_closed(d, now):
            return TOPSHIRDI if good else KUTILMOQDA
        if good:
            return KECH if report.late else BONUS
        return JARIMA

    def period(self, start: date, end: date, now: datetime, employees: list[Employee] | None = None) -> list[EmpMonth]:
        employees = employees if employees is not None else self.db.employees(active_only=False)
        overrides = self.db.overrides()
        excuses = self.db.excuses()
        reports: dict[tuple[int, date], Report] = {(r.employee_id, r.day): r for r in self.db.reports_between(start, end)}
        out = []
        last = min(end, now.date())
        for emp in employees:
            em = EmpMonth(emp)
            d = start
            while d <= last:
                rep = reports.get((emp.id, d))
                st = self.status(emp, d, now, rep, (emp.id, d) in excuses, overrides)
                if st is not None:
                    em.days[d] = st
                if rep:
                    em.reports[d] = rep
                if (emp.id, d) in excuses:
                    em.excuse_notes[d] = excuses[(emp.id, d)]
                d += timedelta(days=1)
            if em.days or em.reports:
                out.append(em)
        return out

    def month(self, year: int, month: int, now: datetime, employees=None) -> list[EmpMonth]:
        return self.period(*month_bounds(year, month), now, employees)

    def day(self, d: date, now: datetime, employees=None) -> list[EmpMonth]:
        return self.period(d, d, now, employees)

    def streak(self, emp: Employee, now: datetime) -> int:
        """Ketma-ket bonusli ish kunlari (bugundan orqaga)."""
        start = max(emp.start_day, now.date() - timedelta(days=120))
        em = self.period(start, now.date(), now, [emp])
        if not em:
            return 0
        n = 0
        for d in sorted(em[0].days, reverse=True):
            st = em[0].days[d]
            if st in (BONUS, KECH, TOPSHIRDI):
                n += 1
            elif st in (SABABLI, KUTILMOQDA):
                continue
            else:
                break
        return n

    def sums(self, em: EmpMonth) -> tuple[int, int, int]:
        b = em.bonus_days * self.bonus
        f = em.fine_days * self.fine
        return b, f, b - f
