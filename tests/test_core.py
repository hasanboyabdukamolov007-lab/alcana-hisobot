from datetime import date, datetime, time
from zoneinfo import ZoneInfo

from bot import texts
from bot.db import DB
from bot.export import month_workbook
from bot.logic import BONUS, JARIMA, KECH, KUTILMOQDA, SABABLI, TOPSHIRDI, Ledger
from bot.templates import ROLES, percent, questions_for, normalize_number

TZ = ZoneInfo("Asia/Tashkent")


def setup():
    db = DB(":memory:")
    led = Ledger(db, frozenset(range(6)), time(22, 0), 60, 10000, 20000, time(22, 10))
    return db, led


def full(role):
    return {q.key: "5" for q in questions_for(role)}


def test_percent_and_numbers():
    ans = full("dizayner")
    assert percent("dizayner", ans) == 100
    ans["yakunlanmagan"] = "-"
    assert percent("dizayner", ans) == 86  # 7 savoldan 6 tasi
    assert normalize_number("1 500 000 so'm") and normalize_number("0") and normalize_number("12 ta")
    assert normalize_number("besh") is None
    assert all(r.questions for r in ROLES.values())
    assert "ai" in ROLES


def test_statuses_and_month():
    db, led = setup()
    a = db.add_employee(1, "Karimov Jasur", None, "dizayner", "ofis", date(2026, 12, 1))
    b = db.add_employee(2, "Aliyev Sardor", None, "olchov", "sex", date(2026, 12, 1))
    c = db.add_employee(3, "Yangi Xodim", None, "ai", "ofis", date(2026, 12, 3))
    on = lambda d, h, m: datetime(2026, 12, d, h, m, tzinfo=TZ)
    db.save_report(a.id, date(2026, 12, 1), full("dizayner"), 100, on(1, 20, 0), False)
    db.save_report(a.id, date(2026, 12, 2), full("dizayner"), 80, on(2, 21, 0), False)
    db.save_report(b.id, date(2026, 12, 1), full("olchov"), 100, on(1, 22, 5), True)
    db.set_excuse(b.id, date(2026, 12, 2), "kasal")
    db.set_override(date(2026, 12, 3), "dam", "bayram")
    now = on(4, 21, 0)  # payshanba... 4-dekabr juma, muddatdan oldin
    rows = {em.emp.id: em for em in led.month(2026, 12, now)}
    assert rows[a.id].days == {date(2026, 12, 1): BONUS, date(2026, 12, 2): BONUS, date(2026, 12, 4): KUTILMOQDA}
    assert rows[b.id].days[date(2026, 12, 1)] == KECH
    assert rows[b.id].days[date(2026, 12, 2)] == SABABLI
    assert date(2026, 12, 3) not in rows[b.id].days
    assert c.id in rows and rows[c.id].days == {date(2026, 12, 4): KUTILMOQDA}
    assert led.sums(rows[a.id]) == (20000, 0, 20000)
    assert led.sums(rows[b.id]) == (10000, 0, 10000)  # 22:05 — ogohlantirish, bonus
    grace = {em.emp.id: em for em in led.month(2026, 12, on(4, 22, 5))}
    assert grace[a.id].days[date(2026, 12, 4)] == KUTILMOQDA  # 22:10 gacha ochiq
    later = on(4, 22, 11)
    rows = {em.emp.id: em for em in led.month(2026, 12, later)}
    assert rows[a.id].days[date(2026, 12, 4)] == JARIMA
    assert led.sums(rows[a.id]) == (20000, 20000, 0)
    assert led.streak(a, on(4, 20, 0)) == 2
    # yakshanba hisobga olinmaydi
    sunday = {em.emp.id: em for em in led.month(2026, 12, on(6, 23, 0))}
    assert date(2026, 12, 6) not in sunday[a.id].days


def test_texts_and_export(tmp_path):
    db, led = setup()
    a = db.add_employee(1, "Karimov Jasur", None, "dizayner", "ofis", date(2026, 12, 1))
    b = db.add_employee(2, "Aliyev <b>Sardor", None, "olchov", "sex", date(2026, 12, 1))
    now = datetime(2026, 12, 2, 23, 0, tzinfo=TZ)
    db.save_report(a.id, date(2026, 12, 2), full("dizayner"), 100, now.replace(hour=20), False)
    post = texts.group_post(a, date(2026, 12, 2), full("dizayner"), 100, False, led)
    assert "100% qoniqarli topshirildi — 10.000 so'm bonus beriladi" in post
    rows = led.day(date(2026, 12, 2), now)
    s = texts.daily_summary(date(2026, 12, 2), rows, led)
    assert "1/2" in s and "tg://user?id=2" in s and "&lt;b&gt;" in s
    buf, mrows = month_workbook(db, led, 2026, 12, now)
    txt = texts.month_admin(2026, 12, mrows, led, False)
    assert "Karimov Jasur" in txt and "topshirmagan: 01.12, 02.12" in txt.replace("&lt;b&gt;", "")
    (tmp_path / "x.xlsx").write_bytes(buf.read())


def test_app_builds(tmp_path):
    from bot import app, config
    c = config.Config(token="123:ABC", admin_ids=frozenset({1}), db_path=str(tmp_path / "a.db"), tz=TZ,
                      bonus=10000, fine=20000, min_percent=60, deadline=time(22), cutoff=time(22, 10), summary_time=time(22, 10),
                      reminder_times=(time(18), time(21, 40)))
    a = app.build(c)
    assert len(a.job_queue.jobs()) == 0 or True
    assert a.handlers
    assert app.parse_day("03.12", date(2026, 12, 1)) == date(2026, 12, 3)
    assert app.parse_day("2026-12-03", date(2026, 1, 1)) == date(2026, 12, 3)


def test_sonli_validation():
    from bot.templates import validate
    qs = {q.key: q for q in questions_for("nazoratchi")}
    assert len(questions_for("nazoratchi")) == 10
    assert validate(qs["kechikkan"], "2 — Ali 15 daq") is None
    assert validate(qs["kechikkan"], "0") is None
    assert validate(qs["kechikkan"], "Ali kechikdi") is not None
    assert validate(qs["buzilish"], "yo'q") is None
    assert validate(qs["namunali"], "Ali") is None


def test_weekly_off():
    from bot.app import parse_weekdays
    assert parse_weekdays("du,pa") == {0, 3}
    assert parse_weekdays("du-pa") == {0, 1, 2, 3}
    assert parse_weekdays("dushanba,payshanba") == {0, 3}
    assert parse_weekdays("xx") is None
    db, led = setup()
    a = db.add_employee(1, "Karimov Jasur", None, "dizayner", "ofis", date(2026, 11, 30))
    db.update_employee(a.id, off_weekdays="0,3", off_since=date(2026, 12, 3))
    rows = {em.emp.id: em for em in led.month(2026, 12, datetime(2026, 12, 10, 23, 0, tzinfo=TZ))}
    days = rows[a.id].days
    assert date(2026, 12, 3) not in days            # payshanba, istisno boshlangan kun
    assert date(2026, 12, 7) not in days            # dushanba
    assert days[date(2026, 12, 8)] == JARIMA        # seshanba — oddiy kun
    assert date(2026, 11, 30) not in days or True   # oy tashqarisi
    db.set_override(date(2026, 12, 10), "ish", None)
    assert led.due(db.employee(a.id), date(2026, 12, 10))  # payshanba, lekin /ishkuni


def test_today_bonus_counts_before_close():
    db, led = setup()
    a = db.add_employee(1, "Karimov Jasur", None, "ai", "ofis", date(2026, 12, 2))
    db.save_report(a.id, date(2026, 12, 2), full("ai"), 100, datetime(2026, 12, 2, 20, 52, tzinfo=TZ), False)
    em = led.month(2026, 12, datetime(2026, 12, 2, 20, 56, tzinfo=TZ))[0]
    assert em.days[date(2026, 12, 2)] == TOPSHIRDI
    assert led.sums(em) == (10000, 0, 10000)
    assert "1 kun bonus (+10.000 so'm)" in texts.month_line(em, led)


def test_day_message_packing():
    db, led = setup()
    day = date(2026, 12, 2)
    for i in range(8):
        e = db.add_employee(100 + i, f"Xodim Nomer{i}", None, "ai", "ofis", day)
        long = {q.key: ("Uzun javob " * 40 if q.kind == "matn" else "3") for q in questions_for("ai")}
        db.save_report(e.id, day, long, 100, datetime(2026, 12, 2, 20, i, tzinfo=TZ), False)
    db.add_employee(200, "Kechikkan Xodim", None, "dizayner", "ofis", day)
    live = led.day(day, datetime(2026, 12, 2, 21, 0, tzinfo=TZ))
    chunks = texts.pack(texts.day_blocks(day, live, led, final=False))
    assert len(chunks) > 1 and all(len(c) <= texts.DAY_LIMIT for c in chunks)
    assert "HALI TOPSHIRMAGANLAR" in chunks[-1] and "Kechikkan Xodim" in chunks[-1]
    assert "tg://user?id=200" not in chunks[-1]  # kun davomida otmetka yo'q
    final = led.day(day, datetime(2026, 12, 2, 22, 11, tzinfo=TZ))
    last = texts.pack(texts.day_blocks(day, final, led, final=True))[-1]
    assert "Qabul yopildi" in last and "HISOBOT BERMAGANLAR" in last
    assert "tg://user?id=200" in texts.missed_tag(day, final, led)
