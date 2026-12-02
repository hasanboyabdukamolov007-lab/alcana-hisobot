"""Bonus/jarima jadvali (Excel). Bo'sh shablon ham, botning oylik eksporti ham shu yerda yasaladi.

Jadval varag'ida hamma hisob formulada: admin qo'lda ✓ qo'ysa yoki o'chirsa, summa o'zi qayta hisoblanadi.
"""
from dataclasses import dataclass, field
from datetime import date

from openpyxl import Workbook
from openpyxl.formatting.rule import FormulaRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

FONT = "Arial"
FIRST_DAY_COL = 5            # E
LAST_DAY_COL = FIRST_DAY_COL + 30   # AI
C_BERILDI, C_SABABLI, C_BERILMADI, C_BONUS, C_JARIMA, C_JAMI = range(LAST_DAY_COL + 1, LAST_DAY_COL + 7)
HEAD_ROW, WD_ROW, FLAG_ROW, FIRST_ROW = 8, 9, 10, 11

L = get_column_letter
D1, D31 = L(FIRST_DAY_COL), L(LAST_DAY_COL)

thin = Side(style="thin", color="B7B7B7")
BORDER = Border(left=thin, right=thin, top=thin, bottom=thin)
HEAD_FILL = PatternFill("solid", fgColor="1F3864")
SUB_FILL = PatternFill("solid", fgColor="D9E1F2")
GREEN = PatternFill("solid", fgColor="C6EFCE")
RED = PatternFill("solid", fgColor="FFC7CE")
YELLOW = PatternFill("solid", fgColor="FFF2CC")
ORANGE = PatternFill("solid", fgColor="F8CBAD")
GREY = PatternFill("solid", fgColor="EDEDED")
MONEY = '#,##0'


@dataclass
class Row:
    name: str
    role: str
    dept: str
    marks: dict[int, str] = field(default_factory=dict)   # kun raqami -> "✓" | "S" | "K"


def _f(bold=False, color="000000", size=10, italic=False):
    return Font(name=FONT, bold=bold, color=color, size=size, italic=italic)


def build(year: int, month: int, rows: list[Row], bonus: int, fine: int, *,
          holidays: list[date] = (), extra_workdays: list[date] = (), asof: date | None = None,
          min_rows: int = 30, details: list[list] | None = None, reports: list[list] | None = None) -> Workbook:
    wb = Workbook()
    ws = wb.active
    ws.title = "Jadval"
    ws.sheet_view.zoomScale = 90

    # --- sarlavha va sozlamalar ---
    ws["A1"] = "ALCANA PRINT — kunlik hisobot: bonus va jarima jadvali"
    ws["A1"].font = _f(True, size=14)
    labels = [("Yil", year), ("Oy (1–12)", month), ("Bonus, 1 kun uchun", bonus),
              ("Jarima, 1 kun uchun", fine),
              ("Hisob sanasi", asof if asof else "=MIN(TODAY(),EOMONTH(DATE(C2,C3,1),0))")]
    for i, (label, value) in enumerate(labels, start=2):
        ws.cell(i, 2, label).font = _f(True)
        c = ws.cell(i, 3, value)
        c.font = _f(color="1F3864", bold=True)
        c.fill = YELLOW
        c.border = BORDER
        if i in (4, 5):
            c.number_format = MONEY
        if i == 6:
            c.number_format = "DD.MM.YYYY"
    ws["E2"] = "✓ yoki + — topshirdi     S — sababli (ta'til, kasal, hali ishga kirmagan)     K — 22:00 dan keyin topshirdi (jarima)     bo'sh — topshirmadi (jarima)"
    ws["E3"] = "Yakshanba, bayram kunlari va hisob sanasidan keyingi kunlar hisobga olinmaydi (kulrang). Bayram va qo'shimcha ish kunlari — «Kunlar» varag'ida."
    ws["E4"] = "Sariq kataklarni o'zgartiring: yil, oy, summa. Qolgani o'zi hisoblanadi."
    for ref in ("E2", "E3", "E4"):
        ws[ref].font = _f(italic=True, color="595959", size=9)

    # --- ustun sarlavhalari ---
    heads = {1: "№", 2: "F.I.Sh.", 3: "Lavozim", 4: "Bo'lim", C_BERILDI: "Berildi", C_SABABLI: "Sababli",
             C_BERILMADI: "Berilmadi", C_BONUS: "Bonus", C_JARIMA: "Jarima", C_JAMI: "Jami"}
    for col, text in heads.items():
        ws.cell(HEAD_ROW, col, text)
    for n in range(1, 32):
        col = FIRST_DAY_COL + n - 1
        cl = L(col)
        ws.cell(HEAD_ROW, col, f'=IF({n}<=DAY(EOMONTH(DATE($C$2,$C$3,1),0)),DATE($C$2,$C$3,{n}),"")').number_format = "d"
        ws.cell(WD_ROW, col, f'=IF({cl}{HEAD_ROW}="","",CHOOSE(WEEKDAY({cl}{HEAD_ROW},2),"Du","Se","Ch","Pa","Ju","Sh","Ya"))')
        ws.cell(FLAG_ROW, col,
                f'=IF({cl}{HEAD_ROW}="",0,IF({cl}{HEAD_ROW}>$C$6,0,'
                f'IF(COUNTIF(Kunlar!$B$3:$B$100,{cl}{HEAD_ROW})>0,1,'
                f'IF(COUNTIF(Kunlar!$A$3:$A$100,{cl}{HEAD_ROW})>0,0,'
                f'IF(WEEKDAY({cl}{HEAD_ROW},2)=7,0,1)))))')
    ws.cell(FLAG_ROW, 2, "Hisobga olinadigan kun (1/0)")
    for col in range(1, C_JAMI + 1):
        h = ws.cell(HEAD_ROW, col)
        h.font = _f(True, "FFFFFF")
        h.fill = HEAD_FILL
        h.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        h.border = BORDER
        w = ws.cell(WD_ROW, col)
        w.font = _f(size=8, bold=True)
        w.fill = SUB_FILL
        w.alignment = Alignment(horizontal="center")
        w.border = BORDER
        fl = ws.cell(FLAG_ROW, col)
        fl.font = _f(size=7, color="808080")
        fl.alignment = Alignment(horizontal="center")
    ws.cell(FLAG_ROW, 2).alignment = Alignment(horizontal="right")

    # --- xodimlar ---
    n_rows = max(min_rows, len(rows) + (5 if details is not None else 0))
    last_row = FIRST_ROW + n_rows - 1
    flag = f"${D1}${FLAG_ROW}:${D31}${FLAG_ROW}"
    for i in range(n_rows):
        r = FIRST_ROW + i
        data = rows[i] if i < len(rows) else None
        rng = f"{D1}{r}:{D31}{r}"
        ws.cell(r, 1, f'=IF($B{r}="","",{i + 1})')
        if data:
            ws.cell(r, 2, data.name)
            ws.cell(r, 3, data.role)
            ws.cell(r, 4, data.dept)
            for day_n, mark in data.marks.items():
                ws.cell(r, FIRST_DAY_COL + day_n - 1, mark)
        ws.cell(r, C_BERILDI, f'=IF($B{r}="","",SUMPRODUCT(({flag}=1)*(({rng}="✓")+({rng}="+"))))')
        ws.cell(r, C_SABABLI, f'=IF($B{r}="","",SUMPRODUCT(({flag}=1)*({rng}="S")))')
        ws.cell(r, C_BERILMADI, f'=IF($B{r}="","",SUM({flag})-{L(C_BERILDI)}{r}-{L(C_SABABLI)}{r})')
        ws.cell(r, C_BONUS, f'=IF($B{r}="","",{L(C_BERILDI)}{r}*$C$4)')
        ws.cell(r, C_JARIMA, f'=IF($B{r}="","",{L(C_BERILMADI)}{r}*$C$5)')
        ws.cell(r, C_JAMI, f'=IF($B{r}="","",{L(C_BONUS)}{r}-{L(C_JARIMA)}{r})')
        for col in range(1, C_JAMI + 1):
            c = ws.cell(r, col)
            c.border = BORDER
            c.font = _f(bold=col == C_JAMI)
            if col >= FIRST_DAY_COL or col in (1, 4):
                c.alignment = Alignment(horizontal="center")
            if col >= C_BONUS:
                c.number_format = MONEY

    # --- jami qatori ---
    tr = last_row + 1
    ws.cell(tr, 2, "JAMI")
    for col in range(C_BERILDI, C_JAMI + 1):
        ws.cell(tr, col, f"=SUM({L(col)}{FIRST_ROW}:{L(col)}{last_row})")
    for col in range(1, C_JAMI + 1):
        c = ws.cell(tr, col)
        c.font = _f(True)
        c.fill = SUB_FILL
        c.border = BORDER
        if col >= C_BONUS:
            c.number_format = MONEY

    # --- oy yakuni ---
    yr = tr + 2
    ws.cell(yr, 2, "OY YAKUNI").font = _f(True, size=12)
    B, Bm = L(C_BERILDI), L(C_BERILMADI)
    summary = [
        ("Xodimlar soni", f"=COUNTA(B{FIRST_ROW}:B{last_row})", "0"),
        ("Topshirilgan hisobotlar", f"={B}{tr}", "0"),
        ("Topshirilmagan kunlar", f"={Bm}{tr}", "0"),
        ("Sababli kunlar", f"={L(C_SABABLI)}{tr}", "0"),
        ("Topshirish darajasi", f"=IFERROR({B}{tr}/({B}{tr}+{Bm}{tr}),0)", "0%"),
        ("Jami bonus", f"={L(C_BONUS)}{tr}", MONEY),
        ("Jami jarima", f"={L(C_JARIMA)}{tr}", MONEY),
        ("Sof natija (bonus − jarima)", f"={L(C_JAMI)}{tr}", MONEY),
    ]
    for i, (label, formula, fmt) in enumerate(summary, start=1):
        a = ws.cell(yr + i, 2, label)
        b = ws.cell(yr + i, 3, formula)
        a.font = _f(bold=i == len(summary))
        b.font = _f(True)
        b.number_format = fmt
        a.border = b.border = BORDER

    # --- ranglar ---
    area = f"{D1}{FIRST_ROW}:{D31}{last_row}"
    tl = f"{D1}{FIRST_ROW}"
    ws.conditional_formatting.add(area, FormulaRule(formula=[f"{D1}${FLAG_ROW}=0"], fill=GREY, stopIfTrue=True))
    ws.conditional_formatting.add(area, FormulaRule(formula=[f'OR({tl}="✓",{tl}="+")'], fill=GREEN, stopIfTrue=True))
    ws.conditional_formatting.add(area, FormulaRule(formula=[f'{tl}="S"'], fill=YELLOW, stopIfTrue=True))
    ws.conditional_formatting.add(area, FormulaRule(formula=[f'{tl}="K"'], fill=ORANGE, stopIfTrue=True))
    ws.conditional_formatting.add(area, FormulaRule(formula=[f'AND($B{FIRST_ROW}<>"",{tl}="")'], fill=RED, stopIfTrue=True))
    hdr = f"{D1}{HEAD_ROW}:{D31}{WD_ROW}"
    ws.conditional_formatting.add(hdr, FormulaRule(formula=[f'{D1}${FLAG_ROW}=0'], font=Font(name=FONT, color="A6A6A6")))
    jami = f"{L(C_JAMI)}{FIRST_ROW}:{L(C_JAMI)}{last_row}"
    ws.conditional_formatting.add(jami, FormulaRule(formula=[f'AND(ISNUMBER({L(C_JAMI)}{FIRST_ROW}),{L(C_JAMI)}{FIRST_ROW}<0)'], font=Font(name=FONT, bold=True, color="C00000")))

    dv = DataValidation(type="list", formula1='"✓,+,S,K"', allow_blank=True, showErrorMessage=True,
                        errorTitle="Noto'g'ri belgi", error="Faqat ✓, +, S, K yoki bo'sh.")
    dv.add(area)
    ws.add_data_validation(dv)
    rv = DataValidation(type="list", formula1='"ofis,sex"', allow_blank=True)
    rv.add(f"D{FIRST_ROW}:D{last_row}")
    ws.add_data_validation(rv)

    # --- o'lchamlar ---
    widths = {1: 4, 2: 30, 3: 17, 4: 7}
    for col, w in widths.items():
        ws.column_dimensions[L(col)].width = w
    for col in range(FIRST_DAY_COL, LAST_DAY_COL + 1):
        ws.column_dimensions[L(col)].width = 3.7
    for col in (C_BERILDI, C_SABABLI, C_BERILMADI):
        ws.column_dimensions[L(col)].width = 9
    for col in (C_BONUS, C_JARIMA, C_JAMI):
        ws.column_dimensions[L(col)].width = 12
    ws.row_dimensions[HEAD_ROW].height = 30
    ws.freeze_panes = ws.cell(FIRST_ROW, FIRST_DAY_COL)
    ws.page_setup.orientation = "landscape"
    ws.page_setup.paperSize = ws.PAPERSIZE_A4
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 0
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    ws.print_title_rows = f"{HEAD_ROW}:{WD_ROW}"

    # --- Kunlar varag'i ---
    k = wb.create_sheet("Kunlar")
    k["A1"] = "Bayram / dam olish kunlari"
    k["B1"] = "Qo'shimcha ish kunlari"
    k["A2"] = "(ish kuni bo'lsa ham hisobga olinmaydi)"
    k["B2"] = "(yakshanba bo'lsa ham hisobga olinadi)"
    for ref in ("A1", "B1"):
        k[ref].font = _f(True)
    for ref in ("A2", "B2"):
        k[ref].font = _f(italic=True, color="808080", size=9)
    for i, d in enumerate(sorted(holidays), start=3):
        k.cell(i, 1, d).number_format = "DD.MM.YYYY"
    for i, d in enumerate(sorted(extra_workdays), start=3):
        k.cell(i, 2, d).number_format = "DD.MM.YYYY"
    k.column_dimensions["A"].width = 34
    k.column_dimensions["B"].width = 34

    # --- botdan eksport bo'lsa: batafsil va hisobotlar ---
    if details is not None:
        b = wb.create_sheet("Batafsil")
        head = ["F.I.Sh.", "Lavozim", "Bo'lim", "Hisobga olingan kun", "Topshirdi (bonus)", "Topshirmadi",
                "shundan kech", "Sababli", "O'rtacha foiz", "Bonus", "Jarima", "Jami", "Izoh"]
        b.append(head)
        for row in details:
            b.append(row)
        for c in b[1]:
            c.font = _f(True, "FFFFFF")
            c.fill = HEAD_FILL
            c.alignment = Alignment(wrap_text=True, vertical="center", horizontal="center")
        for r in b.iter_rows(min_row=2):
            for c in r:
                c.font = _f()
                c.border = BORDER
                c.alignment = Alignment(wrap_text=True, vertical="top")
            for c in r[9:12]:
                c.number_format = MONEY
        for col, w in zip("ABCDEFGHIJKLM", (28, 16, 7, 10, 10, 11, 8, 8, 9, 11, 11, 11, 70)):
            b.column_dimensions[col].width = w
        b.freeze_panes = "B2"
    if reports is not None:
        h = wb.create_sheet("Hisobotlar")
        h.append(["Sana", "Vaqt", "F.I.Sh.", "Lavozim", "Foiz", "Holat", "Hisobot"])
        for row in reports:
            h.append(row)
        for c in h[1]:
            c.font = _f(True, "FFFFFF")
            c.fill = HEAD_FILL
        for r in h.iter_rows(min_row=2):
            r[0].number_format = "DD.MM.YYYY"
            for c in r:
                c.font = _f()
                c.alignment = Alignment(wrap_text=True, vertical="top")
        for col, w in zip("ABCDEFG", (11, 7, 26, 15, 6, 12, 90)):
            h.column_dimensions[col].width = w
        h.freeze_panes = "A2"
        h.auto_filter.ref = f"A1:G{max(1, len(reports) + 1)}"
    return wb
