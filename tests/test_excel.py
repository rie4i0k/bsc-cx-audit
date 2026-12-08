import io

import pytest
from openpyxl import load_workbook

from src.analyse import SAMPLE_ORDERS, SAMPLE_REVIEWS, build_issue_rates, load_orders, load_reviews, order_kpis
from src.excel import build_workbook

REVIEWS, ORDERS = load_reviews(SAMPLE_REVIEWS), load_orders(SAMPLE_ORDERS)
XLSX = build_workbook(REVIEWS, ORDERS, synthetic=True)


def test_sheets_and_live_formulas():
    wb = load_workbook(io.BytesIO(XLSX))
    assert wb.sheetnames == ["Read Me", "Settings", "Reviews", "Issue Rates", "Heatmap", "Test Orders",
                             "Test Order KPIs"]
    assert wb["Issue Rates"]["D2"].value.startswith("=IF(")
    assert wb["Test Order KPIs"]["C4"].value.startswith("=IF(")
    assert wb["Reviews"]["I2"].font.color.rgb.endswith("0000FF")  # tags are blue, editable inputs


@pytest.mark.slow
def test_recalculated_workbook_matches_python(tmp_path):
    formulas = pytest.importorskip("formulas")
    p = tmp_path / "a.xlsx"
    p.write_bytes(XLSX)
    sol = formulas.ExcelModel().loads(str(p)).finish().calculate()

    def get(sheet, cell):
        for k, v in sol.items():
            if k.upper().endswith(f"{sheet.upper()}'!{cell}"):
                return v.value[0][0]
        raise KeyError(cell)

    for v in sol.values():
        val = getattr(v, "value", None)
        if hasattr(val, "ravel"):
            assert not any(str(x).startswith("#") for x in val.ravel())
    rates = build_issue_rates(REVIEWS)
    for i, row in rates.iterrows():
        assert get("Issue Rates", f"D{i + 2}") == pytest.approx(row.issue_rate, abs=1e-4)
        assert get("Issue Rates", f"E{i + 2}") == row.sample_size
    k = order_kpis(ORDERS)
    last = 4 + ORDERS["channel_type"].nunique()  # "All channels" row
    assert get("Test Order KPIs", f"C{last}") == pytest.approx(k["on_time_pct"])
    assert get("Test Order KPIs", f"D{last}") == pytest.approx(k["accuracy_pct"])
    assert get("Test Order KPIs", f"F{last}") == pytest.approx(k["avg_support_hours"])
