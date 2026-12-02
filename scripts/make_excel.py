"""Bo'sh Excel shablon yasash: python scripts/make_excel.py 2026 12"""
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from bot import excel  # noqa: E402

today = date.today()
year = int(sys.argv[1]) if len(sys.argv) > 1 else today.year
month = int(sys.argv[2]) if len(sys.argv) > 2 else today.month
out = Path(sys.argv[3]) if len(sys.argv) > 3 else Path(__file__).resolve().parent.parent / "excel" / "Alcana_bonus_jarima_jadvali.xlsx"
wb = excel.build(year, month, [], bonus=10000, fine=20000, min_rows=40)
out.parent.mkdir(parents=True, exist_ok=True)
wb.save(out)
print(out)
