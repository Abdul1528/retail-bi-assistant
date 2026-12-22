# What was total net sales?

Gross sales less cancellations recorded during the period. The source pipeline excludes flagged repeats from these measures.

Source coverage spans 2010-12 through 2011-12. Partial months include 2011-12.

| Net sales (GBP) |
| --- |
| 9,748,131.07 |

~~~sql
SELECT SUM(net_sales) AS total FROM monthly
~~~

# Show monthly gross sales

Value of eligible sale lines before cancellations. The source pipeline excludes flagged repeats from these measures.

Source coverage spans 2010-12 through 2011-12. Partial months include 2011-12.

| Month | Gross sales (GBP) | Partial month |
| --- | --- | --- |
| 2010-12 | 821,452.73 | False |
| 2011-01 | 689,811.61 | False |
| 2011-02 | 522,545.56 | False |
| 2011-03 | 716,215.26 | False |
| 2011-04 | 536,968.49 | False |
| 2011-05 | 769,296.61 | False |
| 2011-06 | 760,547.01 | False |
| 2011-07 | 718,076.12 | False |
| 2011-08 | 757,841.38 | False |
| 2011-09 | 1,056,435.19 | False |
| 2011-10 | 1,151,263.73 | False |
| 2011-11 | 1,503,866.78 | False |
| 2011-12 | 637,790.33 | True |

~~~sql
SELECT month, gross_sales AS value, partial_month FROM monthly ORDER BY month
~~~

# Show top 5 countries by net sales

Gross sales less cancellations recorded during the period. The source pipeline excludes flagged repeats from these measures.

Source coverage spans 2010-12 through 2011-12. Partial months include 2011-12.

| Country | Net sales (GBP) |
| --- | --- |
| United Kingdom | 8,189,252.30 |
| Netherlands | 284,661.54 |
| EIRE | 262,993.38 |
| Germany | 221,509.47 |
| France | 197,317.11 |

~~~sql
SELECT country, net_sales AS value FROM markets ORDER BY value DESC, country LIMIT ?
~~~

Bound parameters `(5,)`

