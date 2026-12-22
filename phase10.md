# Phase 10 — Evaluating the retail assistant

## 1. Decide what counts as success

I used 64 labelled cases on the local Dell with Qwen 2.5 0.5B Q4_K_M. The 20 intent cases, 16 report turns, 18 glossary cases and 10 unsupported requests exercise different layers. The eight follow-ups are included in the 16 turns. These are curated English examples, including some familiar wording. They do not estimate accuracy on arbitrary user traffic.

## 2. Compare the model and the validation rules

Read [intent.csv](evaluation/intent.csv) alongside intent_cases() in [evaluate_phase10.py](evaluate_phase10.py). Each of five labels has four examples. benchmark() from Phase 3 runs model.gguf and returns the raw label, the checked decision, elapsed seconds, process peak working set and minimum available system memory.

| Measure | Baseline |
| --- | ---: |
| Raw exact matches | 15/20 (75%) |
| Checked exact matches | 16/20 (80%) |
| Answerable questions answered correctly after checks | 12/16 |
| Ambiguous or unsupported prompts correctly deferred after checks | 4/4 |
| Incorrect metrics released by the checked classifier | 0/20 |

The raw model chose orders for “Show sales before cancellations”. Python requested clarification. It also rejected three correct raw predictions for net receipts, revenue before refunds and purchases placed. The benchmark treats these as paraphrases of net sales, gross sales and orders respectively. Real teams should confirm these definitions. Phase 4 has an additional explicit phrase map, so this isolated score does not measure the full SQL assistant.

## 3. Build an independent answer key

[reference_phase10.py](reference_phase10.py) reads the processed retail_lines.csv one row at a time. It checks the source count of 541,909 and net amount of GBP 9,748,131.0740. It excludes flagged duplicates and groups eligible rows by country and month. Decimal preserves monetary precision. Sets count each invoice once. Merchandise totals exclude service codes.

Each entry in CASES specifies the session, question, expected metric, grouping, first and last month, market and limit. A leading exclamation mark means exclusion. The script uses Python to calculate all 54 expected rows independently from the same processed snapshot. This checks SQL and aggregation logic. Errors shared with the upstream cleaning pipeline would require separate source validation.

## 4. Execute and compare the reports

report_cases() creates a Conversation for each of eight sessions. It calls prepare(), runs the Phase 6 read-only database path, then compares the resulting labels, row order and unrounded amounts with the answer key. It checks for the expected chart, download and SQL markers in generated HTML. See [reports.csv](evaluation/reports.csv) for every query and result.

All 16 request plans matched. All 54 rows across 16 reports matched. All 16 HTML checks passed. Session A started with March–August 2011 and the top three countries. Excluding the UK, changing to Australia, switching to Spain, changing to orders and narrowing the dates exercised five different state updates. Across A and B all eight follow-ups matched.

## 5. Separate retrieval, answer selection and source fidelity

knowledge_cases() observes the original MiniLM top two results while explain() processes the question. [Baseline glossary results](evaluation/knowledge.csv) cover 14 supported topics and four unrelated questions.

* The expected section ranked first for 13/14 and appeared in the first two for 14/14.
* The final answer matched 13/14 supported topics. The system declined all four unrelated requests, giving 17/18 correct decisions.
* All 14 answers were copied from the cited section. One of the 14 selected the wrong topic. No invented passage was observed in this sample.

For “Can we determine profitability from net revenue?” the net sales section scored 0.502 and profit margin scored 0.500. The phrase rule favoured net sales. I updated [retrieval.py](retrieval.py) to prefer the profit limitation when retrieved for an explicit profit question, and request clarification if absent. The follow-up evaluation reuses the same questions, so it measures regression behaviour. The [post-fix run](evaluation/knowledge-after-fix.csv) matched all 18 decisions, including the four refusals. The baseline files are preserved.

## 6. Test rejection and browser behaviour

[unsupported.csv](evaluation/unsupported.csv) records nine rejections and one clarification. All ten stopped at the request planner. These checks stop before calling MySQL. In a separate Edge session on port 8509 I verified the overview value of GBP 9,748,131.07, Germany's GBP 30,604.27 peak, the France follow-up at GBP 30,638.12, the CSV download containing that amount and New chat restoring the dashboard.

## 7. Interpret performance

| Path | Median seconds | Mean seconds | Maximum seconds |
| --- | ---: | ---: | ---: |
| Qwen classifier | 3.64 | 4.44 | 18.10 |
| Report including HTML creation | 3.87 | 3.59 | 8.59 |
| Follow-up subset | 1.03 | 1.66 | 4.33 |
| Glossary including refusals | 5.37 | 4.53 | 6.88 |

Three CPU threads and a 512-token context were used for Qwen. Peak observed model process working set was 515 MiB. Minimum available system RAM was 222 MiB. These are classifier-run readings, not total application memory. Timers exclude browser rendering and CSV reference preparation. The first classifier call took 18.10 seconds. System load varied and some tasks overlapped.

## 8. Reproduce in the PyCharm terminal

~~~powershell
.\.venv\Scripts\python.exe score_phase10.py
~~~

The command above reads the saved baseline without running a model. For a new run set the path to the processed retail dataset and use the configured local MySQL server.

~~~powershell
$lines = Join-Path $env:RETAIL_DATA_DIR "retail_lines.csv"
.\.venv\Scripts\python.exe evaluate_phase10.py all --csv $lines
.\.venv\Scripts\python.exe score_phase10.py --rerun
~~~

The first script writes fresh files under evaluation/rerun. The second verifies question order and prints the scores. Run individual suites with intent, reports, knowledge or unsupported in place of all. The reports suite requires --csv. A full rerun is required for the combined rerun score.

