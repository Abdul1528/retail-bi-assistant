# Phase 12 | Retail BI portfolio

[Try the live Retail BI Assistant](https://cloudapppy-9wsqdutbrmv6gdzujtevjj.streamlit.app/) · [Open the interactive case study](portfolio.html) in a browser. The saved report works offline without Python or a database. The underlying assistant runs locally on the configured Windows laptop.

## Business question

Why did November 2011 net sales increase? October net sales were £1,069,368.23 and November reached £1,456,145.80. The difference was £386,777.57 or 36.2%. Gross sales rose £352,603.05 and recorded cancellations fell £34,174.52. The numbers explain the arithmetic. They cannot establish why demand changed. A useful next analysis would compare orders and revenue per order across markets.

## How the report works

1. **Check the evidence.** In build_portfolio.py, load() verifies the question sequence against the Phase 10 scenario definitions. benchmark() reads the two ten-question CSVs. Comparing the labels prevents mismatched questions from appearing side by side.
2. **Run the assistant.** parse() sends the metric wording to the local Qwen 2.5 0.5B classifier. The explicit phrase map selects net sales. Python builds the monthly plan. _read_frame() runs the checked aggregate query through the retail_ai account.
3. **Reconcile the answer.** fetch_report("monthly") reads the existing monthly summary. The builder compares all 12 monthly results and the full snapshot total before writing. Both paths share the database. Phase 10 separately checked 16 report turns against a Python CSV calculator.
4. **Calculate the change.** Subtract October from November for gross sales. Subtract November cancellations from October cancellations because lower cancellations increase net sales. Sum those changes and divide by October net sales to express the increase as a percentage. Decimal preserves precision until display.
5. **Render the report.** Each bar width is 100 times its value divided by the largest value for that metric. HTML details elements let readers open additional charts and the escaped SQL. Template.substitute inserts the results into portfolio.template.html. The narrative is specific to this retail snapshot.
6. **Test the output.** The saved report was checked in Edge at 360 and 1280 pixels. All three charts and the SQL panel opened. The model results are saved benchmarks. Only the monthly query is run again during the build.

## Rebuild on the configured laptop

~~~powershell
.\.venv\Scripts\python.exe score_phase10.py
.\.venv\Scripts\python.exe build_portfolio.py
Start-Process .\portfolio.html
~~~

The build needs the Python environment, verified Qwen assets, evaluation files and read-only MySQL setup described in the project README.
