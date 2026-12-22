# Phase 9 — The interactive retail assistant

## 1. Launch the app

Double-click Open Retail Assistant.cmd in this directory. Keep the command window open during use. The browser connects to http://127.0.0.1:8509. Press Ctrl+C in the window to stop the local service. The installed environment includes Streamlit 1.68.0. For a fresh installation use the earlier setup instructions, install requirements.txt and configure the read-only retail_ai MySQL login.

## 2. Understand the opening dashboard

In streamlit_app.py, overview() calls the Phase 6 read-only monthly report. Three cards sum net sales, gross sales and cancellations. The chart displays monthly net sales. The data spans 1 December 2010 to 9 December 2011. The December 2011 point is partial, so the analysis skips that month when comparing complete months. The aggregate overview cache lasts five minutes. New chat resets the conversation independently of that cache.

## 3. Trace a sales question in PyCharm

Choose Sales and select the Germany example. In respond(), session.prepare() resolves the metric, date range and country. Qwen 2.5 0.5B classifies the metric phrase. Python validates the interpretation and _read_frame() applies the report policy before MySQL executes the query. The returned DataFrame carries the executed SQL in its attrs dictionary. The active request changes only after a successful query.

Type "What about France?" in the bottom input. The country changes while monthly net sales and the 2011 dates carry over. A country-only change reuses the existing prediction. The highest complete month should change from October in Germany (GBP 30,604.27) to November in France (GBP 30,638.12).

## 4. Inspect the evidence

render_report() calls analyse() on the unrounded frame. figure_for() builds a Plotly figure. Hover for values or expand View data and SQL to inspect the rows and executed query. The HTML and CSV buttons use that same snapshot. partial(report_html, request, frame) delays creating the large standalone file until you download it. The HTML file includes Plotly and can be opened offline.

## 5. Retrieve a definition

Switch Question type to Glossary and ask "How do we measure customer retention?" MiniLM ranks the glossary passages and Qwen selects a candidate. The response includes a section name and similarity score. Switch back to Sales to continue the France report. The glossary has its own retrieval path and keeps your active filters.

## 6. Understand session state

Streamlit reruns the script after an interaction. st.session_state stores one Conversation and the displayed history in the active session. Earlier answers are redrawn from their saved results. New chat clears both. A browser reload can start a fresh session. This version has no persistent chat archive. Phase 6 database audit events stay on disk.

## 7. Check a failure

In Sales try "Show top 30 countries by orders". The ranking limit is 25. Ask for five instead. If a database error appears, check that the local MySQL server is running and the saved login works. For model errors check the Phase 3 setup. Glossary questions need the Phase 5 MiniLM files.

## 8. Reproduce the local checks

~~~powershell
.\.venv\Scripts\python.exe -m unittest verify_phase7 verify_phase8 verify_phase6
.\.venv\Scripts\python.exe -m streamlit run streamlit_app.py --server.address=127.0.0.1 --server.port=8509
~~~

Use the launch command as an alternative to double-clicking. Run only one instance on port 8509.
