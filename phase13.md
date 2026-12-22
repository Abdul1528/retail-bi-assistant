# Phase 13 · GitHub and Streamlit Community Cloud

## 1. Separate development files from the release

Git tracks source, documentation, aggregate data and reproducible checks. The ignore rules exclude local settings, database files, downloaded weights, virtual environments, generated reports, private study material and temporary results. Review the staged file list and diff before each release. Never commit credentials.

## 2. Build a portable dataset

[build_snapshot.py](build_snapshot.py) reads the processed retail CSV from the original project. To rebuild, run the following in the project directory with the actual path to the processed file.

~~~bash
python build_snapshot.py path/to/retail_lines.csv
~~~

The script drops flagged duplicates and retains eligible sales and cancellations. It checks that each eligible sale invoice belongs to one month and market. It counts orders separately for each product and for the whole market. An invoice containing multiple products must count only once in market totals.

The compressed CSV stores month, market, product, gross, cancelled and orders. An empty product represents the complete market including services. Populated codes represent merchandise. Monetary amounts use integer units of 0.0001 GBP to avoid floating-point rounding. The build checks the full net amount of £9,748,131.0740.

## 3. Run the same reports without credentials

[cloud_app.py](cloud_app.py) launches the shared Streamlit interface in snapshot mode in its own process. [cloud_reports.py](cloud_reports.py) creates an indexed temporary SQLite database once per worker, opens it read-only for reports and uses placeholders for filter values. It runs the shared report plan checks and its own SQLite templates. The local MySQL path retains SQLGlot validation. The snapshot supports the app’s month-based filters. It cannot answer daily or individual-customer questions.

## 4. Keep the model out of Git

[cloud_runtime.py](cloud_runtime.py) retrieves the same Qwen 2.5 0.5B Q4_K_M model and the Linux x86-64 llama.cpp release. MiniLM and the tokenizer load on the first glossary request. The installer checks SHA-256 digests before use. Windows uses setup_model.ps1 for its executable. A process lock allows one cloud question at a time. The overview loads independently of inference. A restarted worker may need to download assets again.

## 5. Test what changed

Run python -m unittest -v verify_phase13. The tests compare the 13-month overview and 54 ordered result rows from 16 turns with saved MySQL outputs. They substitute classifier predictions so they exercise database equivalence separately. Push checks additionally run the real model on Linux. Review the [workflow](.github/workflows/checks.yml) and its logs before claiming hosted inference works.

## 6. Deploy

In [Streamlit Community Cloud](https://share.streamlit.io/), select the GitHub repository, branch main and entry point cloud_app.py. Under Advanced settings choose Python 3.13. No secrets are needed. Keep the local FastAPI service and MySQL server private.

Verify the overview total, Germany monthly sales, a France follow-up, HTML and CSV exports and a sourced definition. If the first model download fails, check the deployment logs, outbound connectivity and worker memory. The public snapshot is static. Rebuild and repeat the checks before updating it.

See the [official deployment guide](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/deploy).
