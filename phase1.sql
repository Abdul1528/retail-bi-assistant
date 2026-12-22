-- Phase 1. Read-only exploration of retail_sales_analytics.
SHOW FULL TABLES;
DESCRIBE retail_lines;

-- 1. Coverage and missing identifiers across all source lines.
SELECT COUNT(*) AS source_lines, MIN(InvoiceDate) AS first_record,
       MAX(InvoiceDate) AS last_record, COUNT(DISTINCT Country) AS countries,
       SUM(CustomerID IS NULL) AS missing_customer,
       SUM(Description IS NULL) AS missing_description
FROM retail_lines;

-- 2. Separate repeat flags from transaction classification.
SELECT transaction_type, duplicate_flag, COUNT(*) AS line_count
FROM retail_lines
GROUP BY transaction_type, duplicate_flag
ORDER BY transaction_type, duplicate_flag;

-- 3. Count invoices and known buyers at the correct level.
SELECT COUNT(*) AS sale_lines, COUNT(DISTINCT InvoiceNo) AS orders,
       COUNT(DISTINCT CustomerID) AS known_buyers,
       SUM(Quantity) AS units, SUM(amount) AS gross_sales,
       SUM(CASE WHEN CustomerID IS NULL THEN amount ELSE 0 END) AS anonymous_sales,
       ROUND(SUM(amount) / COUNT(DISTINCT InvoiceNo), 2) AS average_order_value
FROM v_sales;

-- 4. Compare the monthly view with the signed amounts from eligible lines.
SELECT * FROM v_monthly ORDER BY sales_month;
SELECT SUM(gross_sales) AS gross_sales, SUM(cancellation_value) AS cancellations,
       SUM(net_sales) AS net_sales FROM v_monthly;
SELECT SUM(amount) AS net_from_lines FROM retail_lines
WHERE duplicate_flag = 0 AND transaction_type IN ('sale', 'cancellation');

-- 5. Explain the Germany comparison using two complete calendar months.
SELECT DATE_FORMAT(InvoiceDate, '%Y-%m') AS sales_month,
       SUM(CASE WHEN transaction_type = 'sale' THEN amount ELSE 0 END) AS gross_sales,
       -SUM(CASE WHEN transaction_type = 'cancellation' THEN amount ELSE 0 END) AS cancellations,
       SUM(amount) AS net_sales,
       COUNT(DISTINCT CASE WHEN transaction_type = 'sale' THEN InvoiceNo END) AS orders
FROM retail_lines
WHERE duplicate_flag = 0 AND transaction_type IN ('sale', 'cancellation')
  AND Country = 'Germany' AND InvoiceDate >= '2011-10-01' AND InvoiceDate < '2011-12-01'
GROUP BY sales_month ORDER BY sales_month;
