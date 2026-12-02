"""shablonlar/Shablonlar.md ni bot/templates.py dan qayta yasaydi: python scripts/make_templates_md.py"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from bot.templates import ROLES, SUMMARY_TEMPLATE  # noqa: E402

out = ["# Kunlik hisobot shablonlari", "",
       "Bot savollarni shu tartibda beradi. Bot ishlamay qolsa — shablonni nusxa olib, to'ldirib, guruhga tashlanadi.",
       "Bo'lmagan narsaga «yo'q» yoki 0 yoziladi. Har bir lavozim oxirida — shaxsiy rivojlanish.", "",
       "Hisobotni faqat shu lavozimlar topshiradi. Savollarni o'zgartirish: `bot/templates.py`, keyin shu skript.", ""]
for i, r in enumerate(ROLES.values(), 1):
    out += [f"## {i}. {r.title} ({r.dept})", "", "```", f"📝 KUNLIK HISOBOT — {r.title}", "Sana: __.__.____", "F.I.Sh.: ", ""]
    out += [f"▪️ {q.text.rstrip('?')}: " for q in r.questions]
    out += ["```", "", "Guruhga tushadigan ko'rinish:", "", "```", r.post, "```", ""]
out += ["## Kunlik xulosa (22:10)", "", "```", SUMMARY_TEMPLATE, "```", ""]
(ROOT / "shablonlar" / "Shablonlar.md").write_text("\n".join(out), encoding="utf-8")
print("ok")
