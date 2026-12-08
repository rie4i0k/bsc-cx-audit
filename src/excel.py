"""Excel version of the audit.

Sheets: Read Me, Settings, Reviews, Test Orders, Issue Rates, Heatmap, Test Order KPIs.

Tags are written as 1/0 cells in Reviews (blue = editable). Everything else is a
live Excel formula, so re-tagging a review in Excel updates the issue rates,
the heatmap and the hand-off table straight away.

    python -m src.excel        # writes excel/BSC_Customer_Dropoff_Audit_SYNTHETIC_SAMPLE.xlsx
"""
from __future__ import annotations

import io
from pathlib import Path

import pandas as pd
from openpyxl import Workbook
from openpyxl.formatting.rule import ColorScaleRule, FormulaRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.worksheet import Worksheet

from src.analyse import ROOT, SAMPLE_ORDERS, SAMPLE_REVIEWS, load_orders, load_reviews, load_settings
from src.classify import ALL_TAGS, ISSUE_TYPES, apply_overrides, classify_reviews, load_rules
from src.ui import DISCLAIMER

OUT_PATH = ROOT / "excel" / "BSC_Customer_Dropoff_Audit_SYNTHETIC_SAMPLE.xlsx"

INPUT = Font(name="Calibri", color="0000FF")
BOLD = Font(name="Calibri", bold=True, color="141414")
HEAD = Font(name="Calibri", bold=True, color="FFFFFF")
TITLE = Font(name="Georgia", bold=True, size=16, color="141414")
MUTED = Font(name="Calibri", italic=True, color="5C574F")
HEAD_FILL = PatternFill("solid", fgColor="141414")
INPUT_FILL = PatternFill("solid", fgColor="FBF7EE")
LOW_FILL = PatternFill("solid", fgColor="EFEAE2")
THIN = Border(bottom=Side(style="thin", color="D9D4CC"))
PCT = "0%"


def _header(ws: Worksheet, row: int, labels: list[str]) -> None:
    for i, text in enumerate(labels, start=1):
        c = ws.cell(row=row, column=i, value=text)
        c.font, c.fill = HEAD, HEAD_FILL
        c.alignment = Alignment(wrap_text=True, vertical="center")
    ws.row_dimensions[row].height = 30


def _widths(ws: Worksheet, widths: list[int]) -> None:
    for i, w in enumerate(widths, start=1):
        ws.column_dimensions[get_column_letter(i)].width = w


def build_workbook(reviews: pd.DataFrame, orders: pd.DataFrame, synthetic: bool = True,
                   overrides: dict | None = None) -> bytes:
    settings = load_settings()
    labels = load_rules()["labels"]
    tagged = apply_overrides(classify_reviews(reviews), overrides)
    wb = Workbook()

    # ------------------------------------------------------------ Read Me
    rm = wb.active
    rm.title = "Read Me"
    lines = [
        ("BSC Customer Drop-off Audit", TITLE),
        ("BSC Growth Lab · " + DISCLAIMER, MUTED),
        ("", None),
        ("SYNTHETIC SAMPLE DATA: the reviews and test orders in this file are invented to demonstrate the method. "
         "They are not findings about Bombay Shaving Company." if synthetic else
         "Built from hand-collected public reviews and test orders.", BOLD),
        ("", None),
        ("The question", BOLD),
        ("How can BSC turn more first-time buyers into repeat customers? This workbook finds where first-time "
         "buyers drop off, by product category and sales channel.", None),
        ("", None),
        ("How the sheets work", BOLD),
        ("Reviews: one row per public review. The 1/0 columns are issue tags set by keyword rules "
         "(config/issue_keywords.yaml in the repo). They are blue because you can edit them: change a 0 to 1 to "
         "re-tag a review by hand, and every other sheet updates.", None),
        ("Test Orders: one row per test order placed and tracked by hand.", None),
        ("Issue Rates: issue rate = reviews in a category × channel that mention the issue ÷ all reviews in "
         "that cell. This is the hand-off table for the Repeat Customer Value Model.", None),
        ("Heatmap: share of reviews with at least one issue, by category × channel. Darker = worse.", None),
        ("Test Order KPIs: on-time delivery, order accuracy, support response time and resolution rate.", None),
        ("Settings: the low-sample threshold. Cells with fewer data points are flagged 'low sample'.", None),
        ("", None),
        ("Colour key: blue text = input you can change · black = formula · grey row = low sample.", None),
        ("", None),
        ("Limitations: small samples; public reviews over-represent unhappy customers, so rates are best compared "
         "with each other rather than read as true incidence; keyword tagging misses sarcasm and negation.", None),
    ]
    for i, (text, font) in enumerate(lines, start=1):
        c = rm.cell(row=i, column=1, value=text)
        if font:
            c.font = font
        c.alignment = Alignment(wrap_text=True, vertical="top")
    rm.column_dimensions["A"].width = 120

    # ------------------------------------------------------------ Settings
    st_ = wb.create_sheet("Settings")
    st_["A1"], st_["A1"].font = "Settings", TITLE
    st_["A3"], st_["B3"] = "Low-sample threshold (data points)", int(settings["min_sample_size"])
    st_["B3"].font, st_["B3"].fill = INPUT, INPUT_FILL
    _widths(st_, [40, 12])
    MIN = "Settings!$B$3"

    # ------------------------------------------------------------ Reviews
    rv = wb.create_sheet("Reviews")
    base_cols = ["review_id", "platform", "product_name", "product_category", "channel_type", "rating",
                 "review_date", "review_text"]
    tag_cols = ALL_TAGS
    _header(rv, 1, ["Review ID", "Platform", "Product", "Category", "Channel", "Rating", "Date", "Review text"]
            + [labels[t] for t in tag_cols] + ["Any issue", "Needs manual review"])
    n = len(tagged)
    first_tag = len(base_cols) + 1
    for r, (_, row) in enumerate(tagged.iterrows(), start=2):
        for j, col in enumerate(base_cols, start=1):
            v = row[col]
            if col == "review_date":
                v = None if pd.isna(v) else v.date()
            elif col == "rating":
                v = None if pd.isna(v) else int(v)
            rv.cell(row=r, column=j, value=v)
        rv.cell(row=r, column=8).alignment = Alignment(wrap_text=True, vertical="top")
        for k, t in enumerate(tag_cols):
            c = rv.cell(row=r, column=first_tag + k, value=int(row[t]))
            c.font, c.fill = INPUT, INPUT_FILL
            c.alignment = Alignment(horizontal="center")
        lo = get_column_letter(first_tag)
        hi = get_column_letter(first_tag + len(ISSUE_TYPES) - 1)
        pos = get_column_letter(first_tag + len(ISSUE_TYPES))
        any_col = first_tag + len(tag_cols)
        rv.cell(row=r, column=any_col, value=f"=IF(SUM({lo}{r}:{hi}{r})>0,1,0)").alignment = \
            Alignment(horizontal="center")
        rv.cell(row=r, column=any_col + 1,
                value=f'=IF(SUM({lo}{r}:{pos}{r})=0,"Yes","")').alignment = Alignment(horizontal="center")
        rv.cell(row=r, column=7).number_format = "yyyy-mm-dd"
    _widths(rv, [9, 11, 26, 18, 15, 7, 11, 60] + [12] * len(tag_cols) + [9, 12])
    rv.freeze_panes = "B2"
    last = n + 1
    rng = lambda col: f"Reviews!${col}$2:${col}${last}"  # noqa: E731
    CAT, CHAN = rng("D"), rng("E")
    tag_letter = {t: get_column_letter(first_tag + k) for k, t in enumerate(tag_cols)}
    any_letter = get_column_letter(first_tag + len(tag_cols))

    # ------------------------------------------------------------ Issue Rates (hand-off)
    ir = wb.create_sheet("Issue Rates")
    _header(ir, 1, ["product_category", "channel_type", "issue_type", "issue_rate", "sample_size", "low_sample_flag"])
    cells = tagged[["product_category", "channel_type"]].drop_duplicates() \
        .sort_values(["product_category", "channel_type"]).values.tolist()
    r = 2
    for cat, ch in cells:
        for t in ISSUE_TYPES:
            ir.cell(row=r, column=1, value=cat)
            ir.cell(row=r, column=2, value=ch)
            ir.cell(row=r, column=3, value=t)
            ir.cell(row=r, column=5, value=f"=COUNTIFS({CAT},A{r},{CHAN},B{r})")
            c = ir.cell(row=r, column=4,
                        value=f"=IF(E{r}>0,SUMIFS({rng(tag_letter[t])},{CAT},A{r},{CHAN},B{r})/E{r},0)")
            c.number_format = "0.0%"
            ir.cell(row=r, column=6, value=f"=E{r}<{MIN}")
            r += 1
    ir_last = r - 1
    ir.conditional_formatting.add(f"A2:F{ir_last}", FormulaRule(formula=["$F2=TRUE"], fill=LOW_FILL))
    ir.cell(row=r + 1, column=1, value="Same columns as outputs/issue_rates.csv. Grey rows = low sample. "
            "Save this sheet as CSV to feed the Repeat Customer Value Model.").font = MUTED
    _widths(ir, [22, 18, 24, 12, 12, 16])
    ir.freeze_panes = "A2"

    # ------------------------------------------------------------ Heatmap
    hm = wb.create_sheet("Heatmap")
    hm["A1"], hm["A1"].font = "Where first-time buyers drop off", TITLE
    hm["A2"] = "Share of reviews mentioning at least one issue. Darker = worse. n = number of reviews; " \
               "* = low sample."
    hm["A2"].font = MUTED
    cats = sorted(tagged["product_category"].unique())
    chans = sorted(tagged["channel_type"].unique())
    hm.cell(row=4, column=1, value="Category \\ Channel").font = BOLD
    for j, ch in enumerate(chans, start=2):
        c = hm.cell(row=4, column=j, value=ch)
        c.font, c.fill = HEAD, HEAD_FILL
        c2 = hm.cell(row=4, column=len(chans) + j, value=f"n · {ch}")
        c2.font = MUTED
    for i, cat in enumerate(cats, start=5):
        hm.cell(row=i, column=1, value=cat).font = BOLD
        for j, ch in enumerate(chans, start=2):
            ncell = f"COUNTIFS({CAT},$A{i},{CHAN},{get_column_letter(j)}$4)"
            c = hm.cell(row=i, column=j,
                        value=f'=IF({ncell}=0,"",SUMIFS({rng(any_letter)},{CAT},$A{i},{CHAN},{get_column_letter(j)}$4)/{ncell})')
            c.number_format = PCT
            c.alignment = Alignment(horizontal="center")
            nc = hm.cell(row=i, column=len(chans) + j,
                         value=f'=IF({ncell}=0,"",{ncell}&IF({ncell}<{MIN},"*",""))')
            nc.font, nc.alignment = MUTED, Alignment(horizontal="center")
    end = get_column_letter(len(chans) + 1)
    hm.conditional_formatting.add(f"B5:{end}{4 + len(cats)}", ColorScaleRule(
        start_type="num", start_value=0, start_color="F7F4EF",
        mid_type="percentile", mid_value=50, mid_color="B08D57",
        end_type="max", end_color="5A4528"))
    _widths(hm, [22] + [16] * len(chans) + [4] + [14] * len(chans))

    # Issue totals (bar-style summary)
    top = 6 + len(cats)
    hm.cell(row=top, column=1, value="Which problems come up most").font = BOLD
    hm.cell(row=top + 1, column=1, value="Issue").font = BOLD
    hm.cell(row=top + 1, column=2, value="Reviews").font = BOLD
    hm.cell(row=top + 1, column=3, value="Share").font = BOLD
    for k, t in enumerate(ISSUE_TYPES, start=top + 2):
        hm.cell(row=k, column=1, value=labels[t])
        hm.cell(row=k, column=2, value=f"=SUM({rng(tag_letter[t])})")
        c = hm.cell(row=k, column=3, value=f"=IF(COUNTA({rng('A')})=0,0,B{k}/COUNTA({rng('A')}))")
        c.number_format = PCT
    from openpyxl.formatting.rule import DataBarRule
    hm.conditional_formatting.add(f"C{top + 2}:C{top + 1 + len(ISSUE_TYPES)}",
                                  DataBarRule(start_type="num", start_value=0, end_type="max", color="2F5D62"))

    # ------------------------------------------------------------ Test Orders
    to = wb.create_sheet("Test Orders")
    ocols = ["order_id", "order_date", "channel_type", "platform", "product_name", "product_category",
             "promised_delivery_days", "actual_delivery_days", "correct_item", "complete_order", "packaging_ok",
             "support_contacted", "support_response_hours", "issue_resolved", "notes"]
    _header(to, 1, ["Order ID", "Date", "Channel", "Platform", "Product", "Category", "Promised days",
                    "Actual days", "Correct item", "Complete", "Packaging OK", "Support contacted",
                    "Support response (h)", "Resolved", "Notes", "On time"])
    yn = lambda v: "" if pd.isna(v) else ("Y" if v else "N")  # noqa: E731
    for r, (_, row) in enumerate(orders.iterrows(), start=2):
        for j, col in enumerate(ocols, start=1):
            v = row[col]
            if col == "order_date":
                v = None if pd.isna(v) else v.date()
            elif col in ("correct_item", "complete_order", "packaging_ok", "support_contacted", "issue_resolved"):
                v = yn(v)
            elif col in ("promised_delivery_days", "actual_delivery_days", "support_response_hours"):
                v = None if pd.isna(v) else float(v)
            elif pd.isna(v):
                v = None
            c = to.cell(row=r, column=j, value=v)
            c.font = INPUT
        to.cell(row=r, column=2).number_format = "yyyy-mm-dd"
        to.cell(row=r, column=16, value=f'=IF(H{r}<=G{r},"Y","N")')
    n_o = len(orders)
    _widths(to, [9, 11, 15, 11, 26, 18, 10, 10, 9, 9, 10, 10, 11, 9, 20, 8])
    to.freeze_panes = "B2"
    ol = n_o + 1
    orng = lambda col: f"'Test Orders'!${col}$2:${col}${ol}"  # noqa: E731

    # ------------------------------------------------------------ Test Order KPIs
    kp = wb.create_sheet("Test Order KPIs")
    kp["A1"], kp["A1"].font = "Test order KPIs", TITLE
    _header(kp, 3, ["Channel", "Orders", "On-time delivery", "Order accuracy", "Packaging OK",
                    "Avg support response (h)", "Issues resolved", "Low sample"])
    groups = sorted(orders["channel_type"].unique()) + ["All channels"]
    for i, g in enumerate(groups, start=4):
        crit = '"*"' if g == "All channels" else f"A{i}"
        kp.cell(row=i, column=1, value=g).font = BOLD
        kp.cell(row=i, column=2, value=f"=COUNTIFS({orng('C')},{crit})")
        f = {
            3: f'=IF(B{i}=0,"",COUNTIFS({orng("C")},{crit},{orng("P")},"Y")/B{i})',
            4: f'=IF(B{i}=0,"",COUNTIFS({orng("C")},{crit},{orng("I")},"Y",{orng("J")},"Y")/B{i})',
            5: f'=IF(B{i}=0,"",COUNTIFS({orng("C")},{crit},{orng("K")},"Y")/B{i})',
            6: f'=IFERROR(AVERAGEIFS({orng("M")},{orng("C")},{crit},{orng("L")},"Y"),"–")',
            7: f'=IFERROR(COUNTIFS({orng("C")},{crit},{orng("L")},"Y",{orng("N")},"Y")/'
               f'COUNTIFS({orng("C")},{crit},{orng("L")},"Y"),"–")',
            8: f'=IF(B{i}<{MIN},"Yes","")',
        }
        for col, formula in f.items():
            c = kp.cell(row=i, column=col, value=formula)
            if col in (3, 4, 5, 7):
                c.number_format = PCT
            if col == 6:
                c.number_format = "0.0"
    for c in kp[3 + len(groups)]:
        c.font = BOLD
    kp.cell(row=5 + len(groups), column=1,
            value="On time = delivered on or before the promised day. Accuracy = correct item AND complete.").font = MUTED
    _widths(kp, [18, 9, 14, 14, 13, 16, 13, 11])

    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def main() -> None:
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_bytes(build_workbook(load_reviews(SAMPLE_REVIEWS), load_orders(SAMPLE_ORDERS), synthetic=True))
    print(f"Wrote {OUT_PATH.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
