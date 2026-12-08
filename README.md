# BSC Customer Drop-off Audit

**Where do first-time buyers have a bad experience? This project finds out, by product and by sales channel.**

[![Live demo](https://img.shields.io/badge/live%20demo-open%20the%20app-2F5D62?style=for-the-badge)](https://bsc-cx-audit.streamlit.app)
&nbsp; [![Download the Excel workbook](https://img.shields.io/badge/download-Excel%20workbook-B08D57?style=for-the-badge)](https://github.com/rie4i0k/bsc-cx-audit/raw/main/excel/BSC_Customer_Dropoff_Audit_SYNTHETIC_SAMPLE.xlsx)
&nbsp; [![Part 2: Repeat Customer Value Model](https://img.shields.io/badge/part%202-Repeat%20Customer%20Value%20Model-2F5D62?style=for-the-badge)](https://github.com/rie4i0k/bsc-repeat-model)

> Independent portfolio project by Riya R Kamath. Not affiliated with or endorsed by Bombay Shaving Company. Uses public information and synthetic sample data.

> **SYNTHETIC SAMPLE DATA.** The reviews and orders in this project are made up to show how the method works. None of the numbers are real findings about Bombay Shaving Company.

---

## In one minute

**The question.** How can BSC turn more first-time buyers into repeat customers?

**Why it matters.** BSC's parent company grew revenue 139% to ₹634.7 Cr in FY26 and spent ₹158 Cr on advertising. Every customer who comes back on their own is one less customer that has to be won through paid ads. But a first order that arrives late, arrives wrong, or ends in a frustrating support chat makes a second order less likely.

**What this project does.** It reads what buyers say in public reviews, and what happens when you place test orders, and shows **which problems happen most, for which products, on which channels** (marketplaces, quick commerce, the brand's own website).

**What happens next.** The results feed [Part 2, the Repeat Customer Value Model](https://github.com/rie4i0k/bsc-repeat-model), which works out what each problem costs in rupees and which fix to do first.

---

## How to explore it, step by step

You can use the **live app** (click the button at the top, nothing to install) or the **Excel workbook** (same results, as a spreadsheet).

### In the live app

**Step 1. Open the app** at [bsc-cx-audit.streamlit.app](https://bsc-cx-audit.streamlit.app).
If nobody has used it for a while it shows a "wake up" button. Click it and wait about 30 seconds.

**Step 2. Read the Overview tab.** It states the question and shows four headline numbers: how many reviews were read, the average star rating, how often test orders arrived on time, and how often they arrived correct and complete.

![Overview tab](docs/overview.png)

**Step 3. Open "Where customers drop off".** This is the main result.
- The **heatmap** is a grid of products (rows) × sales channels (columns). **Darker squares = more buyers had a problem there.**
- Each square shows the percentage and *n*, the number of reviews behind it. Squares marked **"low sample"** have fewer than 20 reviews, so treat them as a hint, not a conclusion.
- Use the drop-down to look at one problem at a time (for example, only late deliveries).
- The **bar chart** below ranks the problems from most to least common.

![Where customers drop off](docs/dropoff.png)

**Step 4. Open "Review explorer"** to see the reviews behind the numbers. Each review shows the problems it was tagged with. You can search (try "refund"), and if a tag looks wrong you can **change it in the "Manual tags (override)" column**. The charts update straight away.

![Review explorer](docs/explorer.png)

**Step 5. Open "Test orders"** to see results from orders placed and tracked by hand: on-time delivery, order accuracy, how long support took to reply, and how often problems got solved. A chart compares the delivery time promised with the time it actually took, for each channel.

**Step 6. Open "Export".** Here you can download the results file (`issue_rates.csv`) that Part 2 uses, the Excel workbook, and blank templates for collecting real data.

**Optional: use the sidebar on the left** to filter by platform (Amazon, Flipkart and so on), product, channel or date. Every tab updates.

### In the Excel workbook

[Download it here](https://github.com/rie4i0k/bsc-cx-audit/raw/main/excel/BSC_Customer_Dropoff_Audit_SYNTHETIC_SAMPLE.xlsx). It opens in Excel, Google Sheets or Numbers. Go through the tabs in this order:

| Step | Sheet | What you'll find |
|---|---|---|
| 1 | **Read Me** | What the workbook is and how the sheets connect. |
| 2 | **Heatmap** | The main result: the same product × channel grid, colour-coded. |
| 3 | **Issue Rates** | Every number behind the heatmap. Grey rows have too few reviews to be reliable. |
| 4 | **Reviews** | Every review, with a 1 or 0 for each problem. **Blue cells are editable**: change a 0 to a 1 and every sheet recalculates. |
| 5 | **Test Order KPIs** | On-time, accuracy, support response time and resolution rate, by channel. |

---

## How it works, step by step

**Step 1. Collect the data by hand.**
Public reviews are copied from Amazon, Flipkart, Nykaa, the brand's website and others into a simple spreadsheet. Test orders are placed and tracked: when they arrived, whether the right item came, and how support responded. No automated scraping is used, because marketplaces don't allow it.

**Step 2. Tag each review with the problems it mentions.**
Each review is checked against a plain list of keywords (for example, "late", "delayed" or "took a week" means *delivery delay*). There are six problem types:

| Problem | Example words that trigger it |
|---|---|
| Delivery delay | late, delayed, took a week, never arrived |
| Wrong or missing item | wrong item, missing, empty box |
| Product quality | broke, stopped working, leaked, blunt |
| Warranty or support | customer care, no response, warranty |
| Refund or return | refund, return, replacement |
| Pricing or value | overpriced, too expensive, not worth |

A review can have more than one tag. Reviews that match nothing are flagged for a person to check. The full word list is in [`config/issue_keywords.yaml`](config/issue_keywords.yaml), so anyone can see exactly why a review was tagged.

**Step 3. Count, for each product and channel.**
> *Example:* 20 reviews of razors bought on marketplaces. 4 of them mention late delivery.
> **Issue rate = 4 ÷ 20 = 20%** of razor buyers on marketplaces mention a delivery delay.

This is repeated for every product × channel × problem.

**Step 4. Flag small samples.** Any square based on fewer than 20 reviews is marked *low sample*. Four reviews out of five sounds alarming, but five reviews isn't enough to be sure.

**Step 5. Hand the results to Part 2.** The rates are saved as `outputs/issue_rates.csv`. The [value model](https://github.com/rie4i0k/bsc-repeat-model) reads this file directly from GitHub and turns each rate into a rupee cost.

---

## How the two projects connect

```mermaid
flowchart LR
    A["1. This audit<br/>finds where buyers drop off"] -->|issue_rates.csv| B["2. Value model<br/>puts a ₹ cost on each problem"]
    B -->|ranked list of fixes| C["3. Fix the<br/>top problem"]
    C --> D["4. Run the<br/>audit again"]
    D -->|new issue_rates.csv| B
```

After a fix, the audit is run again and the value model compares before and after, to show how much value the fix recovered.

---

## What to keep in mind

- **Small samples.** A few reviews per square can swing a percentage a lot, so low-sample squares are clearly marked.
- **Reviews lean negative.** Unhappy customers write more reviews, so these rates overstate how often problems really happen. They're best used to compare squares with each other. Part 2 corrects for this with an adjustable factor.
- **Keyword tagging is simple.** It can miss sarcasm or phrases it hasn't been given. That's why manual re-tagging exists.
- **Sample data is made up.** Product names are generic on purpose.

---

## For technical readers

<details>
<summary><b>Run it on your own computer</b></summary>

Needs Python 3.11.

```bash
pip install -r requirements.txt
streamlit run app.py          # the app
python -m pytest              # 22 tests
python -m src.analyse         # rebuild outputs/issue_rates.csv
python -m src.excel           # rebuild the Excel workbook
```
</details>

<details>
<summary><b>Use it with real data</b></summary>

1. Download the two templates (Export tab, or [`data/templates/`](data/templates/)).
2. Fill them in from public reviews and your own test orders. Save them in `data/real/`; that folder is never uploaded to GitHub.
3. In the app's sidebar choose **Upload my CSVs**.
4. In **Review explorer**, tick *Needs manual review only* and fix any wrong tags.
5. Download `issue_rates.csv` from the Export tab and upload it to the value model. To publish it for the model to read automatically, replace `outputs/issue_rates.csv` and set `"data_source": "real"` in `outputs/issue_rates_meta.json`.
</details>

<details>
<summary><b>Formulas used</b></summary>

- Issue rate = reviews in a product × channel cell tagged with the problem ÷ all reviews in that cell.
- Low sample = fewer than 20 data points (set in [`config/settings.yaml`](config/settings.yaml)).
- On-time % = test orders delivered on or before the promised day ÷ all test orders.
- Order accuracy % = orders with the correct item **and** complete ÷ all test orders.
- Support response = average hours to first reply, for orders where support was contacted.
- Resolution % = support cases marked resolved ÷ support cases.

The Excel workbook uses the same formulas as live Excel formulas, and the tests check that both give identical results.
</details>

<details>
<summary><b>What's in each folder</b></summary>

```
app.py                      the web app
src/classify.py             keyword tagging and manual overrides
src/analyse.py              issue rates and test-order KPIs
src/excel.py                builds the Excel workbook
src/ui.py                   shared look and feel
config/issue_keywords.yaml  the keyword lists (edit freely)
config/settings.yaml        low-sample threshold and links
data/templates/             blank spreadsheets for collecting data
data/sample/                SYNTHETIC sample data
outputs/                    issue_rates.csv, the file Part 2 reads
excel/                      the Excel workbook
tests/                      automated tests
```
</details>

---

## About me

Built by **Riya R Kamath**, BBA (Finance), Manipal Academy of Higher Education. [linkedin.com/in/riyarkamath](https://linkedin.com/in/riyarkamath)

Licensed under the [MIT License](LICENSE).
