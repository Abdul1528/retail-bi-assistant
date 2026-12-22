# Phase 8 — Automated analysis and interactive reports

## 1. Run a question in PyCharm

Use the project terminal with the Phase 3 Qwen 0.5B setup and the updated requirements.txt. Each command prints the location of an offline HTML file in reports.

~~~powershell
.\.venv\Scripts\python.exe assistant.py --report "Show monthly net sales in Germany in 2011"
.\.venv\Scripts\python.exe assistant.py --report "Show top 5 countries by net sales in 2011 excluding the UK"
.\.venv\Scripts\python.exe assistant.py --report "Show top 5 products by net sales"
~~~

In --chat, enter /report after a successful question. This reruns the active query using the saved filters. The --ask and --chat answers also include text findings. Open the HTML in a browser and hover over points, download the aggregate CSV or use Print / Save PDF. Each file includes Plotly so it can work offline. The exported reports include financial results and SQL and are excluded from Git.

## 2. Trace the data

Set a breakpoint in retail_query.parse. Local Qwen suggests a metric and Python validates it. An explicit metric takes priority if the model disagrees. The structured request carries the date range, market and grouping into the Phase 6 policy. MySQL computes the result. For merchandise rankings, StockCode is the grouping key so inconsistent descriptions cannot split a product. The query excludes the service codes and GIFT_ prefix listed in build_sql. Only the requested top 1–25 products are returned.

## 3. Calculate a change

In insights.analyse, inspect frame before display formatting. Financial amounts are Decimal values. A Pandas PeriodIndex represents calendar months, so the code can check whether two observations are adjacent. Subtract the earlier amount from the later amount, divide by the earlier amount and multiply by 100.

Germany fell from GBP 30,604.27 in October 2011 to GBP 25,987.01 in November. The difference is GBP −4,617.26 and the relative change is −15.09%. The December row is partial and excluded from growth and extremes. A dash means the change is unavailable. Missing intervening months and nonpositive baselines also suppress growth. Grouped results contain only months with eligible rows.

## 4. Interpret review flags

I chose an absolute change of 25% or more as a screening threshold. This flags both rises and falls. It is a heuristic, not a statistical test. In Germany, February, March, May, June and October passed the threshold. To investigate, rerun the same period with orders and cancellation value. The findings are based on arithmetic and templates. They cannot establish why buyers changed their behaviour.

## 5. Choose a chart and inspect its source

insights.chart creates a line chart for time, ranked horizontal bars for markets and products, and a single value for totals. An orange point marks partial December. The ranking compares the first two rows. Country and product totals can cover partial periods, so read the displayed date range. The product example spans the entire snapshot, including December 2010, while the country example covers only available 2011 dates.

## 6. Verify the analysis

~~~powershell
.\.venv\Scripts\python.exe -m unittest -v verify_phase8 verify_phase7 verify_phase6 verify_phase4 verify_phase2
~~~

The Phase 8 tests exercise missing and partial months, invalid baselines, the review threshold, product SQL and the total indicator. The existing suites include local Qwen and MySQL calls. For direct comparison expand MySQL query in each report.
