# Retail knowledge base

## Net sales
Net revenue is gross sales less the value of cancellations recorded in the period. Sum signed amount in retail_lines for sale and cancellation rows with duplicate_flag = 0. A cancellation reduces revenue when recorded, even if the purchase occurred earlier.

## Gross sales
Gross revenue is sales before deducting cancellations. Sum amount in v_sales, including anonymous purchases and positive charges.

## Cancellation value
Cancellation value measures the amount of cancelled purchases. Reverse the sign of SUM(amount) in v_cancellations so the total is positive. A negative quantity alone does not establish a cancellation.

## Order count
Count unique sales invoices with COUNT(DISTINCT InvoiceNo) in v_sales. One invoice can have several product lines. Counting rows would overstate the number of orders.

## Average order value
Average order value (AOV) measures how much customers spend per order on average. Divide SUM(amount) by COUNT(DISTINCT InvoiceNo) in v_sales. The numerator uses gross sales.

## Known customers
Count distinct identified buyers with COUNT(DISTINCT CustomerID) in v_sales. Missing customer IDs are excluded from customer counts. Anonymous sales still contribute to revenue.

## Customer retention
Cohort retention measures the share of an original group of buyers who return in a later calendar month. Group known CustomerID values in v_sales by their first observed purchase month. Divide distinct returning buyers in the target month by the original cohort size. Buyers can skip months. An unobserved future month is undefined.

## Repeat customer rate
The repeat purchase rate is the share of known customers who placed at least two distinct orders in the selected period. Group v_sales by nonmissing CustomerID and count distinct InvoiceNo values per buyer.

## Churn
Customer churn means no purchase during the next 60 days for a known buyer active in the preceding 180 days. Use CustomerID and InvoiceDate from v_sales. Only label a buyer when the entire follow-up period is observable.

## Profit margin
Profit and profit margin require cost data. This retail dataset has sale prices and quantities but lacks product costs. Net sales alone cannot establish profitability.

## Date coverage
The retail snapshot covers 1 December 2010 through 9 December 2011. December 2011 is incomplete. November 2011 is the latest complete calendar month.

## Duplicate records
Flagged duplicate rows are later exact repeats of the original eight transaction fields. Use duplicate_flag = 0 for the reporting convention. Identical purchases can be genuine, so the source retains flagged rows.

## Product identity
Group products by StockCode in retail_lines. Use Description for display because the description can vary or be missing for the same product code.

## Monthly reporting
The v_monthly view provides sales_month, gross_sales, cancellation_value, net_sales and orders across all countries. For country-specific monthly results use retail_lines with Country and InvoiceDate and the metric eligibility rules.
