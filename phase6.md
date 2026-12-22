# Phase 6 — Controlling MySQL reports

## 1. Follow one request

Run this in the project terminal using the local Qwen 2.5 0.5B environment.

~~~powershell
.\.venv\Scripts\python.exe assistant.py --ask "Show top 5 countries by net revenue between January and June 2011, excluding the UK"
~~~

Qwen classifies the metric phrase. Phase 4 parsing extracts a country grouping, an exclusion and the half-open date interval from 1 January to 1 July. The model can misclassify a phrase, so Python gives explicit metric names priority. A structurally valid report can still answer the wrong business question. Check the metric and dates in the displayed SQL.

## 2. Inspect the boundary in database.py

Set a breakpoint in _read_frame. For --ask the argument is a Request. For --local and --mysql the database receives a key such as sales. It accepts only registered report names or structured requests. The separate --knowledge and CSV paths use local files and SQLite.

compile_request in report_policy.py checks the metric, grouping, dates, market and ranking size before calling build_sql. Together they constrain the SQL to combinations supported by the retail application.

## 3. Read the syntax tree

SQLGlot parses the internal SQL using the MySQL dialect. check_structure walks the tree, the structured representation of the query. A table node identifies a source. A column node identifies a field. Its ancestors tell us how it is used.

For example, COUNT(DISTINCT CustomerID) produces a buyer count. The identifier is beneath DISTINCT and COUNT. A direct projection of CustomerID would fail this check, even under an innocent alias. The market reports count invoice numbers inside conditional expressions.

Only retail_lines, v_sales and v_monthly are needed for these reports. The policy checks fields by source, functions, output names and one SELECT with one source. The complexity bounds are 2,000 SQL characters and 120 syntax nodes. These are application defaults for this query set. The structural checks assume the internal builder and templates are trusted. Keep arbitrary SQL outside this interface.

## 4. Bound execution

bound_report adds a MySQL MAX_EXECUTION_TIME hint of 30,000 milliseconds. It keeps smaller existing limits such as LIMIT 5 and adds LIMIT 50 when missing. This covers 38 markets and 13 monthly groups in the current snapshot. A larger future dataset could hit the cap. LIMIT restricts returned rows, while aggregation may still scan the entire source.

The client allows five seconds to connect and Python waits up to 45 seconds for the client. These controls apply to database work. Local model inference has its own timeout. The configured retail_ai account has SELECT and SHOW VIEW privileges on the retail schema. Application restrictions apply to requests passing through this code.

## 5. Check output and review events

_read_frame compares returned column names and row count with the approved shape. The DataFrame carries the executed SQL in attrs so the assistant can display the bounded statement. The example returned five markets led by the Netherlands at GBP 130,965.29.

~~~powershell
Get-Content query-audit.jsonl -Tail 5
~~~

Each database attempt records UTC time, report category, status, row count and elapsed milliseconds. The application omits prompts, raw SQL, returned values, credentials and exception text. A filtered report is labelled filtered. A zero row count on a failure means zero rows released. Requests rejected before reaching the database boundary have no database event. The log is local, Git-ignored and editable.

## 6. Reproduce the checks

~~~powershell
.\.venv\Scripts\python.exe -m unittest -v verify_phase6 verify_phase4 verify_phase2
~~~

Five offline Phase 6 tests check report limits, all metric/group combinations, rejected SQL structures, blocked requests and response validation with audit logging. The suite also runs seven Phase 4 and six Phase 2 tests against the original snapshot, including live Qwen and MySQL paths. The offline cases use a temporary log and mocked client. These checks do not measure the actual timing of server cancellation.
