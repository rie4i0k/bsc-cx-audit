# BSC Customer Drop-off Audit

**Finds where first-time buyers of an Indian D2C grooming brand have a bad experience, by product category and sales channel, using public reviews and test orders.**

[![Live demo](https://img.shields.io/badge/live%20demo-open%20the%20app-2F5D62?style=for-the-badge)](https://bsc-cx-audit.streamlit.app)
&nbsp; [![Download the Excel workbook](https://img.shields.io/badge/download-Excel%20workbook-B08D57?style=for-the-badge)](https://github.com/rie4i0k/bsc-cx-audit/raw/main/excel/BSC_Customer_Dropoff_Audit_SYNTHETIC_SAMPLE.xlsx)
&nbsp; [![Companion project: Repeat Customer Value Model](https://img.shields.io/badge/companion-Repeat%20Customer%20Value%20Model-2F5D62?style=for-the-badge)](https://github.com/rie4i0k/bsc-repeat-model)

> Independent portfolio project by Riya R Kamath. Not affiliated with or endorsed by Bombay Shaving Company. Uses public information and synthetic sample data.

> **SYNTHETIC SAMPLE DATA.** The data bundled in this repo is invented so the app runs out of the box. None of the numbers in the app or screenshots are findings about Bombay Shaving Company.

---

## 1. The business question

**How can BSC turn more first-time buyers into repeat customers?**

BSC's parent company grew revenue 139% to ₹634.7 Cr in FY26 and spent ₹158 Cr on advertising. At that scale, every customer who comes back on their own is one fewer customer to win through paid media, so repeat purchase is one of the most valuable levers a D2C brand has. A first order that arrives late, arrives wrong, or leads to a frustrating support chat makes a second order less likely. This audit finds **where** those first experiences go wrong, so effort can go to the right product category and channel.

## 2. How the two projects connect

This is the first half of a closed loop. The audit measures where buyers drop off. The [**Repeat Customer Value Model**](https://github.com/rie4i0k/bsc-repeat-model) ([live app](https://bsc-repeat-model.streamlit.app)) puts a rupee value on each drop-off point and ranks what to fix first. After a fix, the audit is run again to measure the change.

```mermaid
flowchart LR
    A["Customer Drop-off Audit<br/>(this repo)"] -->|issue_rates.csv| B["Repeat Customer<br/>Value Model"]
    B -->|ranked fixes| C["Fix the top<br/>drop-off point"]
    C --> D["Re-audit"]
    D -->|new issue_rates.csv| B
```

The hand-off file is [`outputs/issue_rates.csv`](outputs/issue_rates.csv). The value model reads it straight from this repo on GitHub.

## 3. The Excel workbook (start here)

**[Download the audit workbook](https://github.com/rie4i0k/bsc-cx-audit/raw/main/excel/BSC_Customer_Dropoff_Audit_SYNTHETIC_SAMPLE.xlsx)** (`excel/BSC_Customer_Dropoff_Audit_SYNTHETIC_SAMPLE.xlsx`). No install needed; it opens in Excel, Google Sheets or Numbers.

| Sheet | What it holds |
|---|---|
| **Read Me** | The question, how the sheets connect, colour key and limitations. |
| **Reviews** | Every review with 1/0 issue tags in blue. Change a tag to re-classify a review by hand; every other sheet updates. |
| **Issue Rates** | Issue rate for each category × channel × issue, sample size and a low-sample flag, all formulas. Same columns as the hand-off file for the value model. |
| **Heatmap** | Share of reviews with at least one issue, by category × channel, colour-coded, plus the most common problems. |
| **Test Orders** / **Test Order KPIs** | Test-order log and on-time delivery, order accuracy, support response time and resolution rate by channel. |
| **Settings** | The low-sample threshold (20 by default). |

The test suite recalculates the workbook and checks every issue rate and KPI matches the Python analysis exactly, with no formula errors.

## 4. The interactive app

| Tab | What you see |
|---|---|
| **Overview** | The business question, headline numbers (reviews analysed, average rating, on-time delivery, order accuracy) and how to read the page. |
| **Where customers drop off** | A heatmap of issue rate by product category × channel, with low-sample cells marked, and a ranked bar chart of the most common problems. |
| **Review explorer** | Every review with its tags. Search, filter, and re-tag any review by hand; the charts and export update straight away. |
| **Test orders** | On-time delivery, order accuracy, support response time and resolution rate from test orders, plus promised vs actual delivery time by channel. |
| **Export** | Download `issue_rates.csv` for the value model, plus blank templates for collecting real data. |

The same analysis also runs as an interactive web app: **[open the live app](https://bsc-cx-audit.streamlit.app)** (no sign-in needed; if it has been idle it takes about 30 seconds to wake up). The sidebar switches between the sample data and your own CSVs, and filters by platform, category, channel and date.

![Overview tab](docs/overview.png)
![Where customers drop off](docs/dropoff.png)
![Review explorer with manual re-tagging](docs/explorer.png)

## 5. Method, in plain English

1. **Collect.** Public reviews are copied by hand into [`data/templates/reviews_template.csv`](data/templates/reviews_template.csv), and test orders are logged in [`data/templates/test_orders_template.csv`](data/templates/test_orders_template.csv). No web scraping: marketplaces prohibit it.
2. **Tag.** Each review is matched against keyword lists in [`config/issue_keywords.yaml`](config/issue_keywords.yaml) and tagged with any of six problems (delivery delay, wrong or missing item, product quality, warranty or support, refund or return, pricing or value) or as positive. A review can have several tags. Reviews that match nothing are flagged for a manual look. The rules are deliberately simple so anyone can check why a review got a tag.
3. **Measure.** *Issue rate* = reviews in a category × channel cell that mention a problem ÷ all reviews in that cell.
4. **Flag thin data.** Any cell with fewer than 20 data points is marked *low sample* (threshold set in [`config/settings.yaml`](config/settings.yaml)).
5. **Test orders.** On-time % = orders delivered on or before the promised day. Accuracy % = orders with the correct item **and** complete. Support response = average hours to first reply. Resolution % = support cases marked resolved.

## 6. Using it with real data

1. Download the two templates (Export tab, or from `data/templates/`).
2. Fill them in by hand from public reviews and your own test orders. Keep them in `data/real/`, which git ignores, so nothing is published by accident.
3. In the app, choose **Upload my CSVs** in the sidebar, or rebuild the workbook from your files (`src/excel.py`).
4. Read the **Review explorer** for reviews flagged *needs manual review* and fix any wrong tags.
5. Download `issue_rates.csv` from the Export tab and upload it to the value model. To publish it for the model to read automatically, replace `outputs/issue_rates.csv` and set `"data_source": "real"` in `outputs/issue_rates_meta.json`.

Run it locally (Python 3.11):

```bash
pip install -r requirements.txt
streamlit run app.py
```

```bash
python -m pytest          # tests
python -m src.analyse     # rebuild outputs/issue_rates.csv from the sample data
python -m src.excel       # rebuild the Excel workbook
```

## 7. Limitations

- **Small samples.** A handful of reviews per cell can swing a rate a lot. Low-sample cells are flagged and should be treated as leads, not conclusions.
- **Public reviews skew negative.** Unhappy customers are more likely to write a review, so issue rates overstate how often problems happen. They are most useful for comparing cells with each other. The value model applies an editable *review bias adjustment* for this reason.
- **Keyword tagging is blunt.** It misses sarcasm, negation and Hinglish phrasing it has not been told about. The manual override exists for this.
- **Synthetic sample data.** Everything bundled in this repo is invented to demonstrate the method. Product names are generic placeholders on purpose.
- **Snapshot in time.** Results describe the period the reviews were collected in.

## 8. Project structure

```
app.py                     Streamlit app
src/classify.py            keyword tagging + manual overrides
src/analyse.py             issue rates, KPIs, writes outputs/issue_rates.csv
src/excel.py               Excel version of the audit (live formulas)
src/ui.py                  shared look and feel
excel/                     the Excel workbook (built from the synthetic sample)
config/issue_keywords.yaml keyword rules (edit freely)
config/settings.yaml       low-sample threshold, links
data/templates/            blank CSVs for hand collection
data/sample/               SYNTHETIC sample data
outputs/                   issue_rates.csv hand-off file (+ metadata)
scripts/make_sample_data.py regenerates the synthetic sample
tests/                     pytest suite
```

## About me

Built by **Riya R Kamath**, BBA (Finance), Manipal Academy of Higher Education. [linkedin.com/in/riyarkamath](https://linkedin.com/in/riyarkamath)

Licensed under the [MIT License](LICENSE).
