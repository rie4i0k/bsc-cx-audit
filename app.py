"""BSC Customer Drop-off Audit — Streamlit app.

Run locally:  streamlit run app.py
"""
from __future__ import annotations

import hashlib
import html
import json
from datetime import date

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from src import ui
from src.analyse import (
    SAMPLE_ORDERS, SAMPLE_REVIEWS, ROOT, DataError, any_issue_matrix, issue_rates,
    issue_share_overall, load_orders, load_reviews, load_settings, order_kpis,
    order_kpis_by, review_kpis,
)
from src.excel import build_workbook
from src.classify import ALL_TAGS, ISSUE_TYPES, apply_overrides, classify_reviews, load_rules

st.set_page_config(page_title="BSC Customer Drop-off Audit", page_icon="◆", layout="wide",
                   initial_sidebar_state="auto")
ui.inject_css()
ui.register_plotly_template()

SETTINGS = load_settings()
MIN_N = int(SETTINGS["min_sample_size"])
LINKS = SETTINGS["links"]
LABELS = load_rules()["labels"]
NO_ISSUE = "no_issue"
TAG_LABEL = {**LABELS, NO_ISSUE: "No issue"}


def pct(x: float, digits: int = 0) -> str:
    return "–" if pd.isna(x) else f"{x * 100:.{digits}f}%"


@st.cache_data(show_spinner=False)
def _classify(reviews: pd.DataFrame) -> pd.DataFrame:
    return classify_reviews(reviews)


@st.cache_data(show_spinner=False)
def _read_sample() -> tuple[pd.DataFrame, pd.DataFrame]:
    return load_reviews(SAMPLE_REVIEWS), load_orders(SAMPLE_ORDERS)


if "overrides" not in st.session_state:
    st.session_state.overrides = {}

ui.header("Customer Drop-off Audit")

# ------------------------------------------------------------------ sidebar
with st.sidebar:
    st.markdown("### Data")
    source = st.radio("Data source", ["Sample data", "Upload my CSVs"], index=0,
                      help="Sample data is synthetic. Upload hand-collected public reviews to run a real audit.")
    reviews_raw = orders_raw = None
    using_sample = source == "Sample data"
    if using_sample:
        reviews_raw, orders_raw = _read_sample()
    else:
        up_r = st.file_uploader("Reviews CSV", type="csv", key="up_reviews")
        up_o = st.file_uploader("Test orders CSV (optional)", type="csv", key="up_orders")
        st.caption("Use the templates in the Export tab so the columns match.")
        try:
            if up_r is not None:
                reviews_raw = load_reviews(up_r)
            if up_o is not None:
                orders_raw = load_orders(up_o)
        except DataError as e:
            st.error(str(e))
        except Exception as e:  # malformed CSV
            st.error(f"Could not read that file: {e}")

if reviews_raw is None:
    ui.lede("How can BSC turn more first-time buyers into repeat customers?")
    ui.note("Upload a reviews CSV in the sidebar to start, or switch back to <b>Sample data</b>. "
            "Templates are available below.")
    c1, c2 = st.columns(2)
    c1.download_button("Reviews template", (ROOT / "data/templates/reviews_template.csv").read_bytes(),
                       "reviews_template.csv", "text/csv")
    c2.download_button("Test orders template", (ROOT / "data/templates/test_orders_template.csv").read_bytes(),
                       "test_orders_template.csv", "text/csv")
    st.stop()

if orders_raw is None:
    orders_raw = pd.DataFrame(columns=load_orders(SAMPLE_ORDERS).columns)

with st.sidebar:
    st.markdown("### Filters")

    def _opts(col: str) -> list[str]:
        vals = set(reviews_raw[col].dropna().astype(str))
        if len(orders_raw):
            vals |= set(orders_raw[col].dropna().astype(str))
        return sorted(vals)

    f_platform = st.multiselect("Platform", _opts("platform"), placeholder="All platforms")
    f_category = st.multiselect("Product category", _opts("product_category"), placeholder="All categories")
    f_channel = st.multiselect("Channel", _opts("channel_type"), placeholder="All channels")
    all_dates = pd.concat([reviews_raw["review_date"],
                           orders_raw["order_date"] if len(orders_raw) else pd.Series(dtype="datetime64[ns]")]).dropna()
    d_min = all_dates.min().date() if len(all_dates) else date(2026, 1, 1)
    d_max = all_dates.max().date() if len(all_dates) else date.today()
    d_range = st.date_input("Date range", (d_min, d_max), min_value=d_min, max_value=d_max)
    if st.session_state.overrides:
        st.markdown("### Manual tags")
        st.caption(f"{len(st.session_state.overrides)} review(s) re-tagged by hand.")
        if st.button("Clear all manual tags"):
            st.session_state.overrides = {}
            st.rerun()


def _filter(df: pd.DataFrame, date_col: str) -> pd.DataFrame:
    if df.empty:
        return df
    m = pd.Series(True, index=df.index)
    if f_platform:
        m &= df["platform"].isin(f_platform)
    if f_category:
        m &= df["product_category"].isin(f_category)
    if f_channel:
        m &= df["channel_type"].isin(f_channel)
    if isinstance(d_range, (tuple, list)) and len(d_range) == 2:
        lo, hi = pd.Timestamp(d_range[0]), pd.Timestamp(d_range[1])
        m &= df[date_col].between(lo, hi) | df[date_col].isna()
    return df[m]


tagged_all = apply_overrides(_classify(reviews_raw), st.session_state.overrides)
tagged = _filter(tagged_all, "review_date")
orders = _filter(orders_raw, "order_date")
rates = issue_rates(tagged, min_sample=MIN_N)
rk = review_kpis(tagged)
ok = order_kpis(orders)

if using_sample:
    ui.synthetic_banner()

tabs = st.tabs(["Overview", "Where customers drop off", "Review explorer", "Test orders", "Export"])

# ------------------------------------------------------------------ 1 Overview
with tabs[0]:
    ui.label("The business question")
    ui.lede("How can BSC turn more first-time buyers into repeat customers? "
            "This audit finds where first-time buyers drop off.")
    ui.body("BSC's parent company grew revenue 139% to ₹634.7 Cr in FY26 and spent ₹158 Cr on advertising. "
            "Every customer who comes back on their own is one less customer that has to be found through paid "
            "media. Reading what buyers say in public reviews, and placing test orders, shows which moments "
            "in the first purchase most often go wrong, by product category and sales channel.")
    ui.label("At a glance")
    ui.kpi_row([
        ui.kpi("Reviews analysed", f"{rk['reviews']:,}", f"{rk['needs_manual_review']} need a manual look"),
        ui.kpi("Average rating", "–" if pd.isna(rk["avg_rating"]) else f"{rk['avg_rating']:.2f} / 5",
               f"{pct(rk['any_issue_share'])} mention at least one issue"),
        ui.kpi("On-time delivery", pct(ok["on_time_pct"]), f"{ok['orders']} test orders"),
        ui.kpi("Order accuracy", pct(ok["accuracy_pct"]), "correct and complete"),
    ])
    ui.label("How to read this")
    ui.note(
        "<b>1.</b> Each review is tagged with the problems it mentions (late delivery, wrong item, quality, "
        "support, refunds, price) using keyword rules anyone can read in <code>config/issue_keywords.yaml</code>.<br>"
        "<b>2.</b> <b>Issue rate</b> = share of reviews in a product category and channel that mention a problem. "
        "Higher means more first-time buyers are likely to have a bad first experience there.<br>"
        f"<b>3.</b> Cells with fewer than {MIN_N} reviews are marked <i>low sample</i>: treat them as a lead to "
        "check, not a conclusion.<br>"
        "<b>4.</b> The Export tab hands the issue rates to the <b>Repeat Customer Value Model</b>, which puts a "
        "rupee value on each drop-off point and ranks what to fix first. After a fix, this audit is run again to "
        "measure the change.")

# ------------------------------------------------------------------ 2 Drop-off
with tabs[1]:
    ui.label("Where customers drop off")
    if tagged.empty:
        st.info("No reviews match the current filters.")
    else:
        choice = st.selectbox("Issue shown in the heatmap", ["Any issue"] + ISSUE_TYPES,
                              format_func=lambda k: TAG_LABEL.get(k, k))
        if choice == "Any issue":
            cell = any_issue_matrix(tagged, MIN_N).rename(columns={"any_issue_rate": "rate"})
        else:
            cell = rates[rates["issue_type"] == choice].rename(columns={"issue_rate": "rate"})
        cats = sorted(cell["product_category"].unique())
        chans = sorted(cell["channel_type"].unique())
        z = cell.pivot(index="product_category", columns="channel_type", values="rate").reindex(index=cats, columns=chans)
        n = cell.pivot(index="product_category", columns="channel_type", values="sample_size").reindex(index=cats, columns=chans)
        zmax = max(0.05, float(z.max().max()))
        fig = go.Figure(go.Heatmap(
            z=z.values, x=chans, y=cats, colorscale=ui.HEATMAP_SCALE, zmin=0, zmax=zmax, xgap=3, ygap=3,
            hoverongaps=False, customdata=n.values,
            hovertemplate="%{y} · %{x}<br>Issue rate %{z:.0%}<br>Reviews %{customdata}<extra></extra>",
            colorbar=dict(title=dict(text="Issue rate", side="right"), tickformat=".0%", outlinewidth=0, thickness=12),
        ))
        for i, c in enumerate(cats):
            for j, ch in enumerate(chans):
                v, nn = z.iat[i, j], n.iat[i, j]
                if pd.isna(v):
                    continue
                low = nn < MIN_N
                txt = f"<b>{v:.0%}</b><br>n={int(nn)}" + (" · low sample" if low else "")
                fig.add_annotation(x=ch, y=c, text=txt, showarrow=False,
                                   font=dict(size=12, color=ui.CHARCOAL), bgcolor="rgba(255,255,255,0.92)",
                                   borderpad=4)
        fig.update_layout(height=120 + 70 * len(cats), xaxis=dict(side="top", showgrid=False),
                          yaxis=dict(showgrid=False, autorange="reversed"), margin=dict(l=10, r=10, t=30, b=10))
        ui.show_chart(fig, key="heatmap")
        st.caption(f"Darker = more reviews in that cell mention the issue. Cells marked “low sample” have fewer "
                   f"than {MIN_N} reviews. Empty cells have no reviews.")

        ui.label("Which problems come up most")
        share = issue_share_overall(tagged)
        share["label"] = share["issue_type"].map(TAG_LABEL)
        colours = [ui.BRASS if i == 0 else ui.TEAL for i in range(len(share))]
        bar = go.Figure(go.Bar(
            x=share["share"], y=share["label"], orientation="h", marker_color=colours,
            text=[f"{s:.0%}  ({r})" for s, r in zip(share["share"], share["reviews"])], textposition="outside",
            hovertemplate="%{y}: %{x:.0%} of reviews<extra></extra>", cliponaxis=False,
        ))
        bar.update_layout(height=320, xaxis=dict(tickformat=".0%", range=[0, max(0.05, share["share"].max()) * 1.3]),
                          yaxis=dict(autorange="reversed", showgrid=False))
        ui.show_chart(bar, key="issue_bar")
        top = share.iloc[0]
        st.caption(f"Share of the {len(tagged)} filtered reviews mentioning each problem. "
                   f"Most common: {TAG_LABEL[top['issue_type']].lower()} ({top['share']:.0%}). "
                   "One review can mention several problems.")

# ------------------------------------------------------------------ 3 Explorer
with tabs[2]:
    ui.label("Review explorer")
    st.markdown("<div style='margin-bottom:.4rem'>" + "".join(
        ui.pills([TAG_LABEL[t]], "good" if t == "positive" else "issue") for t in ALL_TAGS) + "</div>",
        unsafe_allow_html=True)
    c1, c2, c3 = st.columns([2, 2, 1])
    q = c1.text_input("Search review text", placeholder="e.g. refund, blade, late")
    tag_filter = c2.multiselect("Has tag", ALL_TAGS, format_func=lambda k: TAG_LABEL[k], placeholder="Any tag")
    only_manual = c3.checkbox("Needs manual review only")
    view = tagged
    if q:
        view = view[view["review_text"].str.contains(q, case=False, regex=False)]
    if tag_filter:
        view = view[view["tags"].apply(lambda ts: any(t in ts for t in tag_filter))]
    if only_manual:
        view = view[view["needs_manual_review"]]

    ov = st.session_state.overrides
    table = pd.DataFrame({
        "review_id": view["review_id"].astype(str),
        "review_text": view["review_text"],
        "auto_tags": view["auto_tags"].apply(lambda ts: ", ".join(TAG_LABEL[t] for t in ts) or "— (needs manual review)"),
        "manual_tags": [list(ov[i]) if i in ov and ov[i] else ([NO_ISSUE] if i in ov else [])
                        for i in view["review_id"].astype(str)],
        "rating": view["rating"],
        "category": view["product_category"],
        "channel": view["channel_type"],
        "platform": view["platform"],
        "date": view["review_date"].dt.date,
    }).reset_index(drop=True)
    editor_key = "editor_" + hashlib.md5(
        (",".join(table["review_id"]) + json.dumps(ov, sort_keys=True)).encode()).hexdigest()[:10]
    edited = st.data_editor(
        table, key=editor_key, hide_index=True, num_rows="fixed", height=min(560, 38 + 35 * max(len(table), 1)),
        disabled=[c for c in table.columns if c != "manual_tags"],
        column_config={
            "review_id": st.column_config.TextColumn("ID", width="small", pinned=True),
            "category": st.column_config.TextColumn("Category"),
            "channel": st.column_config.TextColumn("Channel"),
            "platform": st.column_config.TextColumn("Platform"),
            "rating": st.column_config.NumberColumn("Rating", format="%d ★", width="small"),
            "date": st.column_config.DateColumn("Date", width="small"),
            "review_text": st.column_config.TextColumn("Review", width="large"),
            "auto_tags": st.column_config.TextColumn("Auto tags", width="medium"),
            "manual_tags": st.column_config.MultiselectColumn(
                "Manual tags (override)", options=ALL_TAGS + [NO_ISSUE], format_func=lambda k: TAG_LABEL[k],
                help="Pick tags to replace the automatic ones. Choose 'No issue' to clear all tags. "
                     "Leave empty to keep the automatic tags.", width="medium"),
        },
    )
    changed = False
    new_ov = dict(ov)
    for rid, tags in zip(edited["review_id"], edited["manual_tags"]):
        tags = list(tags) if isinstance(tags, (list, tuple)) else []
        if not tags:
            if rid in new_ov:
                new_ov.pop(rid)
                changed = True
            continue
        final = [] if NO_ISSUE in tags else [t for t in ALL_TAGS if t in tags]
        if new_ov.get(rid) != final:
            new_ov[rid] = final
            changed = True
    if changed:
        st.session_state.overrides = new_ov
        st.rerun()
    st.caption(f"Showing {len(table)} of {len(tagged)} reviews. Manual tags update every chart and the export. "
               "They are kept for this browser session only, so download the export to save your work.")

# ------------------------------------------------------------------ 4 Test orders
with tabs[3]:
    ui.label("Test orders")
    if orders.empty:
        st.info("No test orders loaded for the current filters. Upload a test orders CSV in the sidebar.")
    else:
        ui.kpi_row([
            ui.kpi("On-time delivery", pct(ok["on_time_pct"]), f"{ok['orders']} orders"),
            ui.kpi("Order accuracy", pct(ok["accuracy_pct"]), "correct and complete"),
            ui.kpi("Avg support response", "–" if pd.isna(ok["avg_support_hours"]) else f"{ok['avg_support_hours']:.0f} h",
                   f"{ok['support_cases']} support contacts"),
            ui.kpi("Issues resolved", pct(ok["resolution_pct"]), "of support contacts"),
        ])
        ui.label("Promised vs actual delivery time, by channel")
        g = orders.groupby("channel_type").agg(promised=("promised_delivery_days", "mean"),
                                               actual=("actual_delivery_days", "mean"),
                                               orders=("order_id", "count")).reset_index()
        fig = go.Figure([
            go.Bar(name="Promised", x=g["channel_type"], y=g["promised"], marker_color=ui.GREY,
                   marker_line=dict(color=ui.MUTED, width=1), text=g["promised"].round(1), textposition="outside"),
            go.Bar(name="Actual", x=g["channel_type"], y=g["actual"], marker_color=ui.TEAL,
                   text=g["actual"].round(1), textposition="outside"),
        ])
        fig.update_layout(barmode="group", height=360, yaxis_title="Average days", bargap=0.35,
                          legend=dict(orientation="h", y=1.12, x=0), yaxis=dict(rangemode="tozero"))
        fig.update_traces(cliponaxis=False)
        ui.show_chart(fig, key="delivery")
        ui.label("By channel")
        by = order_kpis_by(orders, "channel_type", MIN_N)
        st.dataframe(pd.DataFrame({
            "Channel": by["channel_type"], "Orders": by["orders"],
            "On-time": by["on_time_pct"].map(pct), "Accuracy": by["accuracy_pct"].map(pct),
            "Packaging OK": by["packaging_ok_pct"].map(pct),
            "Avg support (h)": by["avg_support_hours"].map(lambda v: "–" if pd.isna(v) else f"{v:.0f}"),
            "Low sample": by["low_sample_flag"].map({True: "Yes", False: ""}),
        }), hide_index=True)
        st.caption(f"Each channel has fewer than {MIN_N} test orders in the sample, so differences are indicative only.")

# ------------------------------------------------------------------ 5 Export
with tabs[4]:
    ui.label("Hand-off to the value model")
    ui.body("This file is the link between the two projects. It lists, for each product category and channel, "
            "the share of reviews that mention each problem, with the sample size behind it.")
    st.dataframe(rates.assign(issue_rate=rates["issue_rate"].map(lambda v: f"{v:.1%}")), hide_index=True, height=300)
    c1, c2 = st.columns(2)
    with c1:
        st.download_button("Download issue_rates.csv", rates.to_csv(index=False).encode(),
                           "issue_rates.csv", "text/csv", type="primary")
        if using_sample:
            st.caption("Built from synthetic sample data.")
    with c2:
        if LINKS.get("value_model_app_url"):
            st.link_button("Open the cost model →", LINKS["value_model_app_url"], type="primary")
        else:
            st.button("Open the cost model → (live link coming soon)", disabled=True)
            st.markdown(f"Code: [{LINKS['value_model_repo_url'].replace('https://', '')}]({LINKS['value_model_repo_url']})")
    ui.label("Excel version")
    ui.body("The whole audit as one Excel workbook: reviews with editable tags, issue rates, a heatmap and "
            "test-order KPIs, all as live formulas. Re-tag a review in Excel and every sheet updates.")
    st.download_button("Download Excel workbook", build_workbook(reviews_raw, orders_raw, using_sample,
                                                                 st.session_state.overrides),
                       "bsc_customer_dropoff_audit.xlsx",
                       "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    ui.label("Templates for collecting real data")
    t1, t2 = st.columns(2)
    t1.download_button("Reviews template", (ROOT / "data/templates/reviews_template.csv").read_bytes(),
                       "reviews_template.csv", "text/csv")
    t2.download_button("Test orders template", (ROOT / "data/templates/test_orders_template.csv").read_bytes(),
                       "test_orders_template.csv", "text/csv")

ui.footer(
    f"Method: keyword rules, issue rate = tagged reviews ÷ reviews in the cell; cells under {MIN_N} reviews flagged. "
    "Public reviews over-represent unhappy customers, so rates are best compared with each other, not read as "
    f"true incidence. · <a href='{html.escape(LINKS['this_repo_url'])}'>Source code</a>"
)
