import asyncio
import json
import threading
from datetime import date, datetime, time
from http.server import BaseHTTPRequestHandler, HTTPServer
from zoneinfo import ZoneInfo

from bot import onec
from bot.db import DB
from bot.logic import Ledger

TZ = ZoneInfo("Asia/Tashkent")


def server(replies):
    got = []

    class H(BaseHTTPRequestHandler):
        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            got.append((self.headers.get("Authorization"), body))
            code, text = replies.pop(0) if replies else (200, '{"ok": true}')
            self.send_response(code)
            self.end_headers()
            self.wfile.write(text.encode())

        def log_message(self, *a):
            pass

    srv = HTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, got


def test_sync_roundtrip():
    srv, got = server([(500, "xato")])
    conf = onec.OneC(f"http://127.0.0.1:{srv.server_port}/hs/alcana/hisobot", "bot", "parol", timeout=5)
    db = DB(":memory:")
    led = Ledger(db, frozenset(range(6)), time(22), 60, 10000, 20000, time(22, 10))
    a = db.add_employee(1, "Karimov Jasur", None, "dizayner", "ofis", date(2026, 12, 1))
    b = db.add_employee(2, "Aliyev Sardor", None, "olchov", "sex", date(2026, 12, 1))
    db.update_employee(a.id, tabel="0001")
    db.save_report(a.id, date(2026, 12, 1), {"olingan": "1"}, 100, datetime(2026, 12, 1, 20, tzinfo=TZ), False)
    now = datetime(2026, 12, 2, 22, 11, tzinfo=TZ)
    run = lambda: asyncio.run(onec.sync(conf, db, led, now))

    try:
        run()
        assert False, "500 xato bo'lishi kerak edi"
    except Exception as e:
        assert "500" in onec.describe_error(e)
    sent, missing = run()
    assert sent == 2 and missing == ["Aliyev Sardor"]
    auth, body = got[-1]
    assert auth.startswith("Basic ")
    recs = {r["sana"]: r for r in body["yozuvlar"]}
    assert recs["2026-12-01"]["bonus"] == 10000 and recs["2026-12-01"]["foiz"] == 100
    assert recs["2026-12-02"]["holat"] == "jarima" and recs["2026-12-02"]["jarima"] == 20000
    assert run()[0] == 0  # o'zgarish yo'q — hech narsa ketmaydi

    db.set_excuse(a.id, date(2026, 12, 2), "kasal")
    assert run()[0] == 1
    assert got[-1][1]["yozuvlar"][0]["holat"] == "sababli"

    db.set_override(date(2026, 12, 2), "dam", "bayram")
    assert run()[0] == 1
    r = got[-1][1]["yozuvlar"][0]
    assert r["holat"] == "bekor" and r["jarima"] == 0
    assert run()[0] == 0
    srv.shutdown()
