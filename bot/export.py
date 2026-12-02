"""Oylik Excel eksporti: jadval (formulali) + batafsil izoh + barcha hisobot matnlari."""
from datetime import datetime, timedelta
from io import BytesIO

from . import excel
from .db import DB
from .logic import BONUS, JARIMA, KECH, SABABLI, TOPSHIRDI, Ledger, month_bounds
from .texts import STATUS_LABEL, explain, plain_report, role_title

MARK = {BONUS: "✓", TOPSHIRDI: "✓", SABABLI: "S", KECH: "✓"}


def month_workbook(db: DB, led: Ledger, year: int, month: int, now: datetime) -> tuple[BytesIO, list]:
    start, end = month_bounds(year, month)
    rows = led.month(year, month, now)
    rows.sort(key=lambda em: (em.emp.dept, em.emp.full_name))
    asof = min(end, now.date() if now.time() >= led.cutoff else now.date() - timedelta(days=1))
    sheet_rows, details, reports = [], [], []
    for em in rows:
        # Excel hisob sanasigacha: bugun hali yopilmagan bo'lsa, u kirmaydi (jadval formulalari bilan bir xil)
        em.days = {d: st for d, st in em.days.items() if d <= asof}
        marks = {d.day: MARK[s] for d, s in em.days.items() if s in MARK and d <= asof}
        # ishga kirishdan oldingi / ketgandan keyingi ish kunlari — jadvalda S (hisobga olinmaydi)
        d = start
        while d <= asof:
            if d not in em.days and led.is_workday(d):
                marks[d.day] = "S"
            d += timedelta(days=1)
        sheet_rows.append(excel.Row(em.emp.full_name, role_title(em.emp), em.emp.dept, marks))
        b, f, net = led.sums(em)
        counted = {d: s for d, s in em.days.items() if d <= asof}
        details.append([
            em.emp.full_name, role_title(em.emp), em.emp.dept,
            sum(1 for s in counted.values() if s in (BONUS, JARIMA, KECH)),
            em.bonus_days, em.fine_days, len(em.dates(KECH)), len(em.dates(SABABLI)),
            f"{em.avg_percent}%" if em.avg_percent is not None else "—",
            b, f, net, explain(em, led),
        ])
        for day, rep in sorted(em.reports.items()):
            reports.append([day, f"{rep.submitted_at:%H:%M}", em.emp.full_name, role_title(em.emp),
                            f"{rep.percent}%", STATUS_LABEL.get(em.days.get(day), "—"),
                            plain_report(em.emp, rep.answers)])
    overrides = db.overrides()
    holidays = [d for d, (k, _) in overrides.items() if k == "dam" and start <= d <= end]
    extra = [d for d, (k, _) in overrides.items() if k == "ish" and start <= d <= end]
    wb = excel.build(year, month, sheet_rows, led.bonus, led.fine, holidays=holidays, extra_workdays=extra,
                     asof=asof, min_rows=0, details=details, reports=reports)
    buf = BytesIO()
    wb.save(buf)
    buf.seek(0)
    return buf, rows
