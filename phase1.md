# Phase 1 — Business questions and database exploration

Abdul Gafur Sheik · Project 6

## 1. Decide what a manager needs to know

A sales manager wants to know whether revenue fell in a particular market, how large the change was and whether fewer orders or higher cancellations contributed. A finance analyst needs to verify the numbers. Each answer should show the metric, period, currency, filters and SQL. The first release will cover sales, cancellations, orders and known buyers by time and market, with product breakdowns by StockCode.

The existing prototype uses separate monthly and country summaries. Neither file tells us how Germany performed in a specific month. The transaction table keeps the date and country on the same row, so we can answer that question directly.

## 2. Understand a row before counting it

One row in retail_lines represents one invoice line. A single invoice with three items can occupy three rows. Count distinct sale invoice numbers for orders, sum sale quantities for units and count distinct known sale customer IDs for buyers.

| Source | When to use it |
| --- | --- |
| retail_lines | Detailed comparisons across dates, countries and products. Apply the eligibility rules below. |
| v_sales | Eligible positive sales, order counts and buyer counts |
| v_cancellations | Eligible cancellation lines recorded in the selected period |
| v_monthly | Monthly totals across all retail markets |

Use StockCode for grouping and Description for display. There are 1,454 missing descriptions. Merchandise rankings should exclude service codes using the retail project's product rules. Aggregate sales and cancellations separately before combining totals to avoid multiplying rows.

## 3. Check coverage and eligibility

MySQL contains 541,909 lines from 1 December 2010 through 9 December 2011 across 38 countries. Treat December 2011 as partial. For a request about the latest complete month, use November 2011 and state the dates.

| Source classification | Included in revenue | Excluded |
| --- | ---: | ---: |
| Sales | 524,878 | 5,226 flagged repeats |
| Cancellations | 9,251 | 37 flagged repeats |
| Zero or negative price | 0 | 2,512 first occurrences and 5 flagged repeats |

These counts account for all 541,909 rows. Excluding later identical rows follows the existing retail convention. A genuine repeated purchase could look identical. The original rows remain available for review.

There are 135,080 source lines without a customer ID. Anonymous purchases contribute £1,754,901.91 in eligible gross sales. Keep those purchases in revenue and exclude missing IDs from distinct buyer counts.

## 4. Establish answers we can test

| Measure | Calculation | Verified result |
| --- | --- | ---: |
| Gross sales | Sum eligible sale amounts | £10,642,110.80 |
| Cancellation value | Reverse the sign of eligible cancellation amounts | £893,979.73 |
| Net sales | Gross less cancellation value | £9,748,131.07 |
| Orders | Distinct sale invoices | 19,960 |
| Known buyers | Distinct identified sale customers | 4,338 |
| Units sold | Sum eligible sale quantities | 5,572,420 |
| Average order value | Gross sales divided by orders | £533.17 |

The monthly view and the signed transaction lines both returned 9748131.0740 GBP. Keep full decimal precision until display. Cancellations count in the month recorded, even when the original sale occurred earlier.

## 5. Walk through one management question

**How did Germany perform in November 2011 compared with October?**

Filter Germany from 1 October inclusive to 1 December exclusive. This includes every time on 30 November. Group by calendar month, then compare the same measures in each period.

| Measure | October | November | Change |
| --- | ---: | ---: | ---: |
| Gross sales | £31,628.42 | £27,967.68 | −£3,660.74 |
| Cancellation value | £1,024.15 | £1,980.67 | +£956.52 |
| Net sales | £30,604.27 | £25,987.01 | −£4,617.26 |
| Orders | 58 | 68 | +10 |
| Average order value | £545.32 | £411.29 | −£134.03 |

Net sales fell by 15.09%. Orders increased while average gross spending per order fell. Higher cancellations added £956.52 to the decline. A product-level breakdown could show which items contributed most. The records alone cannot establish customer motivations.

## 6. Define expected assistant behaviour

| Example question | Expected response |
| --- | --- |
| What were total net sales? | Return £9,748,131.07 and the available dates. |
| How many customers bought something? | Report 4,338 identified buyers and disclose anonymous sales. |
| How were sales? | Ask for the period and whether the user means gross or net. |
| Compare December 2011 with November. | Flag partial coverage and offer the same first nine days of each month. |
| What was our profit? | Explain that costs are unavailable and offer revenue figures. |
| Why did customers spend less? | Quantify observed changes and distinguish hypotheses from measured facts. |

## Reproduce the exploration

Run the following in PowerShell from the assistant folder with the configured read-only MySQL login.

~~~powershell
Get-Content phase1.sql | mysql --login-path=retail_ai --database=retail_sales_analytics --batch
~~~

[SQL queries](phase1.sql) · [Captured MySQL output](phase1-results.txt)

Phase 2 will connect the Python application to these read-only sources and check its answers against the verified figures.

