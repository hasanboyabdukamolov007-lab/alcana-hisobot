"""Bot yozadigan barcha matnlar. Uslubni o'zgartirish kerak bo'lsa — shu fayl."""
import random
from datetime import date, datetime
import re
from html import escape as _esc


def escape(s: str) -> str:
    return _esc(s, quote=False)

from .db import Employee
from .logic import (BONUS, JARIMA, KECH, KUTILMOQDA, MONTHS, SABABLI, TOPSHIRDI, EmpMonth, Ledger,
                    fmt_day, money)
from .templates import DEPT_TITLES, ROLES, SUMMARY_TEMPLATE, is_answered, questions_for


def first_name(emp: Employee) -> str:
    """F.I.Sh. tartibida ism — ikkinchi so'z."""
    parts = emp.full_name.split()
    return escape(parts[1] if len(parts) > 1 else parts[0])


def mention(emp: Employee) -> str:
    return f'<a href="tg://user?id={emp.tg_id}">{escape(emp.full_name)}</a>'


def role_title(emp: Employee) -> str:
    r = ROLES.get(emp.role)
    return r.title if r else emp.role


PLACEHOLDER = re.compile(r"\{(\w+)\}((?: (?:ta|soat|so'm))?)")


def _is_header(line: str) -> bool:
    letters = "".join(ch for ch in re.sub(r"\(.*?\)", "", line) if ch.isalpha())
    return len(letters) >= 3 and letters.isupper()


def fill(template: str, vals: dict[str, str | None]) -> str:
    """Shablonni to'ldiradi. vals qiymatlari tayyor HTML. Javob yo'q bo'lsa — «—» (birligi bilan birga).
    Birinchi qator va KATTA HARFLI sarlavhalar qalin."""
    out, pos = [], 0
    for m in PLACEHOLDER.finditer(template):
        out.append(escape(template[pos:m.start()]))
        key, unit = m.group(1), m.group(2)
        if key not in vals:
            out.append(escape(m.group(0)))
        elif vals[key] is None or vals[key] == "":
            out.append("—")
        else:
            out.append(vals[key] + escape(unit))
        pos = m.end()
    out.append(escape(template[pos:]))
    lines = "".join(out).split("\n")
    for i, line in enumerate(lines):
        if line.strip() and (i == 0 or _is_header(line)):
            lines[i] = f"<b>{line}</b>"
    return "\n".join(lines)


def answer_vals(emp: Employee, answers: dict) -> dict[str, str | None]:
    return {q.key: (escape(answers[q.key].strip()) if is_answered(answers.get(q.key)) else None)
            for q in questions_for(emp.role)}


def report_text(emp: Employee, day: date, answers: dict, natija: str = "") -> str:
    role = ROLES.get(emp.role)
    vals = {"sana": fmt_day(day), "fish": mention(emp), "natija": natija, **answer_vals(emp, answers)}
    text = fill(role.post, vals)
    return text.rstrip().removesuffix("—").rstrip().removesuffix("━━━━━━━━━━━━").rstrip() if not natija else text


def footer(percent: int, late: bool, led: Ledger) -> str:
    if late:
        return (f"⚠️ Ogohlantirish: hisobot {led.deadline:%H:%M} dan kech topshirildi.\n"
                f"✅ Hisobot {percent}% qoniqarli topshirildi — {money(led.bonus)} bonus beriladi.")
    return f"✅ Hisobot {percent}% qoniqarli topshirildi — {money(led.bonus)} bonus beriladi."


def group_post(emp: Employee, day: date, answers: dict, percent: int, late: bool, led: Ledger) -> str:
    return report_text(emp, day, answers, footer(percent, late, led))


def plain_report(emp: Employee, answers: dict) -> str:
    """Excel uchun oddiy matn."""
    out = []
    for q in questions_for(emp.role):
        v = answers.get(q.key)
        out.append(f"{q.short}: {v.strip() if is_answered(v) else '—'}")
    return "\n".join(out)


# --- 22:10 guruh xulosasi (tasdiqlangan shablon) ---
SUMMARY_LISTS = ("ofis_royxat", "sex_royxat", "kechikkanlar", "bermaganlar")


def _num(n: int) -> str:
    return f"{n:,}".replace(",", ".")


def daily_summary(day: date, rows: list[EmpMonth], led: Ledger) -> str:
    done = [em for em in rows if em.days.get(day) in (BONUS, KECH)]
    late = [em for em in rows if em.days.get(day) == KECH]
    missed = [em for em in rows if em.days.get(day) == JARIMA]

    def roster(dept: str) -> str:
        part = [em for em in done if em.emp.dept == dept]
        lines = []
        for i, em in enumerate(part, 1):
            rep = em.reports[day]
            warn = f" ⚠️ {rep.submitted_at:%H:%M}" if em in late else ""
            lines.append(f"{i}. {escape(em.emp.full_name)} — {role_title(em.emp)} — {rep.percent}%{warn}")
        return "\n".join(lines)

    vals = {
        "sana": fmt_day(day),
        "topshirdi": f"{len(done)}/{len(done) + len(missed)}",
        "ofis_royxat": roster("ofis"),
        "sex_royxat": roster("sex"),
        "kechikkanlar": "\n".join(f"• {mention(em.emp)} — {em.reports[day].submitted_at:%H:%M}" for em in late),
        "bermaganlar": "\n".join(f"• {mention(em.emp)} ({role_title(em.emp)})" for em in missed),
        "bonus_soni": str(len(done)), "bonus_summa": _num(len(done) * led.bonus),
        "jarima_soni": str(len(missed)), "jarima_summa": _num(len(missed) * led.fine),
    }
    template = SUMMARY_TEMPLATE.replace("20.000 so'm", money(led.fine))
    blocks = [blk for blk in template.split("\n\n")
              if not any(f"{{{k}}}" in blk and not vals[k] for k in SUMMARY_LISTS)]
    return fill("\n\n".join(blocks), vals)


# --- shaxsiy xabarlar ---
REMINDERS_EARLY = [
    "📝 {name}, bugungi hisobotni topshirdingizmi? {deadline} gacha topshirsangiz +{bonus}. 2–3 daqiqa vaqt oladi: /hisobot",
    "⏳ {name}, hisobot hali yo'q. Kun tugashidan oldin yozib qo'ying — {deadline} gacha. /hisobot",
    "💼 {name}, bugun nima qildingiz — shuni yozing, xolos. {deadline} gacha +{bonus}, keyin −{fine}. /hisobot",
]
REMINDERS_GRACE = [
    "⚠️ {name}, muddat ({deadline}) o'tdi. {cutoff} gacha ogohlantirish bilan qabul qilinadi, keyin −{fine}. Hozir: /hisobot",
]
REMINDERS_LAST = [
    "🚨 {name}, {left} daqiqa qoldi! {deadline} dan keyin {fine} jarima yoziladi. Hozir topshiring: /hisobot",
    "🚨 {name}, oxirgi eslatma: {left} daqiqadan keyin hisobot jarimaga o'tadi ({fine}). /hisobot",
]


def reminder(emp: Employee, led: Ledger, minutes_left: int, month_line: str) -> str:
    pool = REMINDERS_GRACE if minutes_left < 0 else REMINDERS_LAST if minutes_left <= 30 else REMINDERS_EARLY
    text = random.choice(pool).format(
        name=first_name(emp), deadline=f"{led.deadline:%H:%M}", cutoff=f"{led.cutoff:%H:%M}",
        bonus=money(led.bonus), fine=money(led.fine), left=minutes_left,
    )
    return text + ("\n\n" + month_line if month_line else "")


def month_line(em: EmpMonth | None, led: Ledger) -> str:
    if not em:
        return ""
    b, f, net = led.sums(em)
    return f"📈 Bu oy: {em.bonus_days} kun bonus (+{money(b)}), {em.fine_days} kun jarima (−{money(f)}). Natija: <b>{money(net)}</b>"


def congrats(emp: Employee, led: Ledger, streak: int, mline: str, late: bool = False) -> str:
    first = first_name(emp)
    s = f"\n🔥 Ketma-ket {streak} kun topshirdingiz!" if streak >= 3 else ""
    w = f"\n⚠️ Bugun kechikdingiz — keyingi safar {led.deadline:%H:%M} gacha." if late else ""
    return f"🎉 {first}, bugungi hisobot qabul qilindi — <b>+{money(led.bonus)}</b> bonus.{s}{w}\n\n{mline}"


def fined(emp: Employee, led: Ledger, mline: str) -> str:
    first = first_name(emp)
    why = f"{led.cutoff:%H:%M} gacha topshirilmadi"
    return (f"❗️ {first}, bugungi hisobot {why} — <b>−{money(led.fine)}</b> jarima.\n"
            f"Ertaga {led.deadline:%H:%M} gacha topshiring va bonusni qaytaring (+{money(led.bonus)}).\n\n{mline}")


STATUS_LABEL = {
    BONUS: "✅ topshirdi", TOPSHIRDI: "✅ topshirdi", KECH: "⚠️ kechikib (bonus)", JARIMA: "❌ topshirmadi",
    SABABLI: "🟡 sababli", KUTILMOQDA: "⏳ kutilmoqda",
}


def admin_day(day: date, rows: list[EmpMonth]) -> str:
    lines = [f"<b>{fmt_day(day)}</b>"]
    for dept in ("ofis", "sex"):
        part = [em for em in rows if em.emp.dept == dept and day in em.days]
        if not part:
            continue
        lines.append(f"\n<b>{DEPT_TITLES[dept]}</b>")
        for em in part:
            st = em.days[day]
            rep = em.reports.get(day)
            extra = f" — {rep.percent}%, {rep.submitted_at:%H:%M}" if rep else ""
            lines.append(f"#{em.emp.id} {escape(em.emp.full_name)}: {STATUS_LABEL[st]}{extra}")
    if len(lines) == 1:
        lines.append("Bu kun hech kimdan hisobot talab qilinmaydi.")
    return "\n".join(lines)


def _dates(ds: list[date]) -> str:
    return ", ".join(f"{d:%d.%m}" for d in ds)


def explain(em: EmpMonth, led: Ledger) -> str:
    """Bitta xodim uchun izoh: qaysi kunlar, nima uchun."""
    parts = []
    if em.dates(JARIMA):
        parts.append(f"topshirmagan: {_dates(em.dates(JARIMA))}")
    if em.dates(KECH):
        parts.append("kechikib topshirgan (ogohlantirish): " + ", ".join(f"{d:%d.%m} ({em.reports[d].submitted_at:%H:%M})" for d in em.dates(KECH)))
    if em.dates(SABABLI):
        parts.append("sababli: " + ", ".join(
            f"{d:%d.%m}" + (f" — {em.excuse_notes.get(d)}" if em.excuse_notes.get(d) else "") for d in em.dates(SABABLI)))
    if not parts:
        parts.append("hamma kun o'z vaqtida topshirilgan")
    return "; ".join(parts)


def month_admin(year: int, month: int, rows: list[EmpMonth], led: Ledger, final: bool) -> str:
    title = "yakuniy" if final else "hozirgacha"
    tb = tf = 0
    lines = [f"📑 <b>{MONTHS[month - 1].capitalize()} {year} — oylik hisobot ({title})</b>",
             f"Qoida: topshirilgan kun +{money(led.bonus)}, topshirilmagan kun −{money(led.fine)}.", ""]
    for em in sorted(rows, key=lambda e: led.sums(e)[2], reverse=True):
        if not em.days:
            continue
        b, f, net = led.sums(em)
        tb += b
        tf += f
        avg = f", o'rtacha {em.avg_percent}%" if em.avg_percent is not None else ""
        lines.append(f"<b>{escape(em.emp.full_name)}</b> ({role_title(em.emp)})")
        lines.append(f"  {em.bonus_days}/{em.counted_days} kun{avg} → +{money(b)} −{money(f)} = <b>{money(net)}</b>")
        lines.append(f"  {escape(explain(em, led))}")
    lines += ["", f"Jami bonus: <b>{money(tb)}</b>", f"Jami jarima: <b>{money(tf)}</b>",
              f"Sof: <b>{money(tb - tf)}</b>", "", "To'liq jadval va barcha hisobot matnlari — Excel faylda."]
    return "\n".join(lines)


def month_group(year: int, month: int, rows: list[EmpMonth], led: Ledger) -> str:
    rows = [em for em in rows if em.counted_days]
    perfect = [em for em in rows if em.fine_days == 0 and em.bonus_days > 0]
    total = sum(em.counted_days for em in rows)
    done = sum(em.bonus_days for em in rows)
    pct = round(done * 100 / total) if total else 0
    lines = [f"🏁 <b>{MONTHS[month - 1].capitalize()} oyi yakunlandi</b>",
             f"Jamoa bo'yicha topshirish darajasi: <b>{pct}%</b> ({done}/{total})", ""]
    if perfect:
        lines.append("🏆 <b>Bir kun ham qoldirmaganlar:</b>")
        lines += [f"• {mention(em.emp)} — +{money(led.sums(em)[0])}" for em in perfect]
        lines.append("")
    worst = sorted([em for em in rows if em.fine_days], key=lambda e: e.fine_days, reverse=True)[:5]
    if worst:
        lines.append("⚠️ <b>Eng ko'p qoldirganlar:</b>")
        lines += [f"• {mention(em.emp)} — {em.fine_days} kun" for em in worst]
        lines.append("")
    lines.append("Yangi oy — yangi imkoniyat. Har kuni 22:00 gacha!")
    return "\n".join(lines)


def tg_mention(tg_id: int, name: str) -> str:
    return f'<a href="tg://user?id={tg_id}">{escape(name)}</a>'


def group_intro(new: list[str], registered: list[str], led: Ledger, reminders: str) -> str:
    """Guruhga e'lon: kimlar, qanday, qachon. new/registered — tayyor mention'lar."""
    by_dept = {d: [r.title for r in ROLES.values() if r.dept == d] for d in ("ofis", "sex")}
    lines = ["📢 <b>KUNLIK HISOBOT TIZIMI ISHGA TUSHDI</b>", ""]
    if new:
        lines += ["👇 <b>Ro'yxatdan o'ting:</b>", ", ".join(new), ""]
    if registered:
        lines += ["✅ <b>Ro'yxatdan o'tganlar:</b>", ", ".join(registered), ""]
    lines += [
        "<b>Kimlar hisobot topshiradi</b>",
        f"🏢 Ofis: {', '.join(by_dept['ofis'])}",
        f"🏭 Sex: {', '.join(by_dept['sex'])}",
        "",
        "<b>Qanday topshiriladi</b>",
        "1. Pastdagi tugmani bosing → botda F.I.Sh. ni yozing → admin lavozimingizni tasdiqlaydi.",
        f"2. Har ish kuni (dushanba–shanba) {led.deadline:%H:%M} gacha botda «📝 Hisobot topshirish» ni bosing "
        "va savollarga javob bering. 3–5 daqiqa vaqt oladi.",
        "3. Hisobotingiz o'zi shu guruhga tushadi.",
        "",
        "<b>Bonus va jarima</b>",
        f"✅ Topshirilgan kun: <b>+{money(led.bonus)}</b>",
        f"❌ Topshirilmagan kun: <b>−{money(led.fine)}</b>",
        f"⚠️ {led.deadline:%H:%M}–{led.cutoff:%H:%M} oralig'ida ogohlantirish bilan qabul qilinadi, keyin yopiladi.",
        "",
        f"⏰ Bot eslatib turadi: {reminders}. {led.cutoff:%H:%M} da guruhga kunlik xulosa tushadi.",
    ]
    return "\n".join(lines)


def now_str(now: datetime) -> str:
    return f"{now:%d.%m.%Y %H:%M}"
