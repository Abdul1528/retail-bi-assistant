# Phase 2 — From a question to a MySQL result

## 1. Run the working example

Open this folder in PyCharm with .venv\Scripts\python.exe as the Python interpreter. In the project terminal run the following command.

~~~powershell
.\.venv\Scripts\python.exe assistant.py --mysql "What was total net sales?"
~~~

The result is £9,748,131.07. The printed SQL lets you check the source in Workbench. Follow the functions below in order to see how Python gets that figure.

## 2. Identify the question in assistant.py

main() reads the two command-line inputs. The --mysql flag calls mysql_answer(). The --source option selects the earlier CSV workflow. The parser requires exactly one mode.

parse_question() converts the question to lowercase, collapses extra spaces and removes a trailing question mark. A regular expression matches a supported question. For this example, the three return values are "total", "net sales" and None. None means there is no ranking limit. MEASURES translates "net sales" to the column name net_sales.

mysql_answer() chooses the totals report. The question text stays in Python. Only the predefined report SQL goes to MySQL.

## 3. Retrieve the right level of detail in database.py

| Report | Source | Reason |
| --- | --- | --- |
| totals | v_monthly | Sum 13 monthly amounts for the full period |
| sales | v_sales | Count distinct invoices and buyers across the whole period |
| monthly | v_monthly | Keep the months separate and in order |
| markets | retail_lines | Group eligible sales and cancellations by country |
| germany | retail_lines | Filter one market and two complete months before grouping |

For example, a buyer purchasing in two months counts once in the full-period customer count. Adding monthly customer counts would count that buyer twice.

## 4. Connect using the existing login

fetch_report(name) looks up the report in REPORTS. subprocess.run starts the installed mysql client once per request. It uses the retail_ai login path and retail_sales_analytics database. The client retrieves the saved credentials locally. The account has SELECT and SHOW VIEW permissions on this database.

The --batch option returns tab-separated rows. capture_output=True keeps the output in memory. check=True signals a failed command. The client allows five seconds to connect and Python allows 45 seconds for the command. DatabaseError explains missing client, timeout and MySQL failures. If the client is missing, check PATH in PyCharm. For a connection failure, check the local server and the configured login path.

## 5. Inspect a DataFrame in the PyCharm Python console

~~~python
from database import fetch_report
from decimal import Decimal

df = fetch_report("germany")
print(df)
print(df.dtypes)
october, november = df["net_sales"]
change = november - october
print(change, round(change / october * Decimal("100"), 2))
~~~

BytesIO exposes the returned bytes as a file-like object. Pandas reads the tab-separated fields into a DataFrame, a table with named columns. The initial values are strings so that financial values can go directly into Decimal. Counts become integers. Pandas may show the Decimal columns as object. Check type(october) to inspect the actual value.

The two rows are in chronological order. The difference is −£4,617.26 and the percentage change is −15.09%. The denominator is October because it is the starting month. The console exercise calculates the change. The command-line report displays the two underlying rows.

## 6. Format the answer

For total net sales, MySQL returns gross sales, cancellation value and net sales in one row. Python selects the net_sales column. The underlying value is 9748131.0740. A display copy rounds to two decimal places and adds thousands separators. Market rankings use sort_values and head in Pandas after MySQL groups the lines by market.

## 7. Try each report and check the results

~~~powershell
.\.venv\Scripts\python.exe assistant.py --mysql "Show sales overview"
.\.venv\Scripts\python.exe assistant.py --mysql "Show monthly orders"
.\.venv\Scripts\python.exe assistant.py --mysql "Show top 5 countries by net sales"
.\.venv\Scripts\python.exe assistant.py --mysql "Show Germany comparison"
.\.venv\Scripts\python.exe verify_phase2.py
~~~

All six checks passed on the original snapshot. Five use live MySQL for totals, sales, months, Germany and ranking. One simulates failures and checks that an unsupported question stops before database execution. The expected figures and displayed coverage refer to 1 December 2010 through 9 December 2011. Recheck both when refreshing the dataset.

The two special commands use fixed wording. Germany covers October and November 2011. Interpreting arbitrary paraphrases and selecting flexible filters are future work.
