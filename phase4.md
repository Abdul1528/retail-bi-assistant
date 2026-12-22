# Phase 4 — From a retail question to SQL

## Run the example

In the PyCharm terminal, from the project folder, use the local Python environment. The existing Qwen 0.5B model and retail_ai MySQL login are required.

~~~powershell
.\.venv\Scripts\python.exe assistant.py --ask "Show me the top five countries by net revenue between January and June 2011, excluding the United Kingdom."
~~~

## 1. Find the meaning of the question

In [assistant.py](assistant.py), main() sends --ask questions to answer_question() in [retail_query.py](retail_query.py). The first job is to identify which details affect the result. Running the all-time ranking and then removing the UK would give us the wrong period and could leave only four countries.

## 2. Turn wording into fields

Set a breakpoint at the return statement in parse(). Lowercasing and normalising spaces let the same rules work with different capitalisation. Regular expressions capture the country filter, period and ranking. The frozen Request data class keeps the choices together so the SQL builder can use them without reading the original sentence again.

| Wording | Field | Meaning |
| --- | --- | --- |
| top five | limit = 5 | Keep the first five rows after sorting |
| countries | group = country | One result per country |
| net revenue | metric = net sales | Include signed sales and cancellations |
| January through June 2011 | start = 2011-01-01, end = 2011-07-01 | Include every timestamp in June |
| excluding the United Kingdom | exclude = True, country = United Kingdom | Remove UK lines before calculating totals |

## 3. Check the model's interpretation

classify() in [local_model.py](local_model.py) loads model.gguf, the 0.5B model. It sees only the metric phrase. For this example it selected net sales. PHRASES maps explicit terms to business definitions. An exact mapping takes precedence if the prediction differs, and the answer shows the override.

For a paraphrase such as "How many orders did we receive?", the model prediction must agree with interpret(). Unrecognised wording requests clarification. The small model can misclassify questions, so a fixed vocabulary narrows the phrases it can handle.

## 4. Construct the statement

build_sql() selects the aggregate and eligible transaction types together. Net sales uses signed amounts, so a £100 sale and a −£15 cancellation give £85. Gross sales includes sale lines only. Cancellation value reverses the sign of cancellation amounts. Order counts use distinct sale invoice numbers.

~~~sql
SELECT Country AS market, COALESCE(SUM(amount), 0) AS net_sales
FROM retail_lines
WHERE duplicate_flag = 0 AND transaction_type IN ('sale', 'cancellation')
  AND InvoiceDate >= '2011-01-01' AND InvoiceDate < '2011-07-01'
  AND Country <> 'United Kingdom'
GROUP BY Country ORDER BY net_sales DESC, Country ASC
LIMIT 5
~~~

WHERE removes ineligible lines. GROUP BY creates one group per country. SUM calculates each total. COALESCE provides zero for a null aggregate. ORDER BY puts the largest totals first and resolves ties alphabetically. LIMIT runs last. A grouped report lists only groups with eligible transactions.

Dates come from Python date objects, market names from the retail snapshot's 38 labels, and ranking limits from integers between 1 and 25. No raw question or model-generated SQL is passed to the client.

## 5. Execute and inspect the result

_read_frame() in [database.py](database.py) uses the read-only retail_ai account. Pandas receives the result and Decimal preserves monetary precision until display. Compare these values with a direct MySQL query.

| Market | Net sales in GBP |
| --- | ---: |
| Netherlands | 130,965.29 |
| EIRE | 95,645.95 |
| Germany | 90,132.18 |
| Australia | 79,827.15 |
| France | 78,160.04 |

## 6. Change one part at a time

~~~powershell
.\.venv\Scripts\python.exe assistant.py --ask "Show monthly net sales in Germany from October to November 2011"
.\.venv\Scripts\python.exe assistant.py --ask "How many orders did we receive?"
.\.venv\Scripts\python.exe assistant.py --ask "Show top 3 markets by gross sales in March 2011"
.\.venv\Scripts\python.exe -m unittest -v verify_phase4 verify_phase2
~~~

Germany should return £30,604.27 and £25,987.01. The full-period count should be 19,960. Compare the printed WHERE and GROUP BY clauses. Try "Show sales" to see why the assistant asks for a metric.

Use full English month names. The data runs from 1 December 2010 through 9 December 2011. The assistant flags the partial final month. Supported requests use one metric, at most one included or excluded market, and totals, monthly groups or country groups. Free-form conversations, product analysis, profit and arbitrary date ranges remain outside this mode.
