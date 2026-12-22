# Retail BI Assistant

**Explore retail sales in plain English, inspect the SQL and check the business definitions behind each metric.**

[**Open the live Streamlit app**](https://cloudapppy-9wsqdutbrmv6gdzujtevjj.streamlit.app/) · [Case study](phase12.md) · [Evaluation](phase10.md) · [Cloud architecture](phase13.md) · [FastAPI](phase11.md)

A sales manager can ask for monthly net sales in Germany, switch to France in a follow-up and download the result. The assistant uses **Qwen 2.5 0.5B Instruct** for short language decisions. Python validates report plans and SQL calculates the figures.

## A business question

**Why did net sales rise 36.2% in November 2011?**

| All markets · GBP | October | November | Change |
|---|---:|---:|---:|
| Gross sales | 1,151,263.73 | 1,503,866.78 | +352,603.05 |
| Cancellations | 81,895.50 | 47,720.98 | −34,174.52 |
| **Net sales** | **1,069,368.23** | **1,456,145.80** | **+386,777.57** |

Higher gross sales account for 91.2% of the increase. Lower recorded cancellations explain the balance. A next step would be to compare order volume and average order value by market. December 2011 covers nine days, so the growth calculation excludes it.

Download [portfolio.html](portfolio.html) and open it locally for interactive monthly charts and the executed MySQL query.

## Try the assistant

| Mode | Ask | What to inspect |
|---|---|---|
| Sales | Show monthly net sales in Germany in 2011 | Monthly chart, dates, data and query |
| Follow-up | What about France? | Only the country changes |
| Sales | Top 5 products by net sales | Merchandise ranking by stock code |
| Glossary | How is net sales worked out? | Definition and source |
| Glossary | Can we determine profitability from net revenue? | Why cost data matters |

## How it works

~~~mermaid
flowchart LR
    A[Streamlit] --> B{Mode}
    B -->|Sales| C[Qwen metric prediction + Python rules]
    C --> D[Validated report plan]
    D --> E[SQLite aggregates or local MySQL]
    E --> F[Plotly chart and downloads]
    B -->|Glossary| G[MiniLM semantic search]
    G --> H[Qwen passage selection]
    H --> I[Sourced definition or clarification]
~~~

The model chooses a label or passage. Explicit metric names take priority over predictions. Sales queries use approved templates. Streamlit retains the last successful report for follow-ups. The optional local API accepts single questions.

## Run the demo without MySQL

Use Python 3.13 on Linux x86-64 or Windows x64. Create and activate a virtual environment, then install the pinned dependencies.

~~~bash
python -m venv .venv
# Linux
source .venv/bin/activate
# Windows PowerShell instead
# .\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
~~~

On Windows, run `./setup_model.ps1` in PowerShell before asking questions. Linux downloads the verified CPU runtime and weights on demand. The overview can load before inference assets arrive. The first AI question requires internet access and can take longer than subsequent requests.

~~~bash
python -m streamlit run cloud_app.py
~~~

The demo reads [monthly aggregates](retail.csv.gz) on the server. It needs no database credentials or paid model API. Do not enter personal or confidential information in a public demo.

For the original MySQL edition, configure the read-only retail_ai login and the [retail schema](phase1.md), install the [model assets](phase3.md), then run `python -m streamlit run streamlit_app.py`. See [deployment and testing](phase13.md) for environment differences.

## Evidence and limitations

| Test | Result |
|---|---|
| Model selection · same 10 prompts | Both models scored 7/10 raw. 0.5B averaged 3.41 s and 514 MiB peak vs 7.64 s and 1,656 MiB for 1.5B |
| Intent · separate 20 prompts | 15/20 raw, 16/20 after checks |
| Reporting | 54 rows matched across 16 curated turns including eight follow-ups |
| Unsupported requests | 10/10 rejected or clarified |
| Glossary | 17/18 initially, 18/18 after a correction on the same cases |

These are local benchmarks on a specific snapshot. They do not predict accuracy on unseen questions or cloud latency. The [snapshot tests](verify_phase13.py) isolate the storage layer by substituting classifier labels. The CI smoke test separately exercises actual model inference on Linux pushes.

~~~bash
python -m unittest -v verify_phase13
python score_phase10.py
~~~

## Project guide

| Area | Documentation |
|---|---|
| Data and baseline | [Exploration](phase1.md) · [Python and MySQL](phase2.md) |
| Language and retrieval | [Qwen](phase3.md) · [Report plans](phase4.md) · [RAG](phase5.md) |
| Application | [SQL policy](phase6.md) · [Memory](phase7.md) · [Insights](phase8.md) · [Streamlit](phase9.md) |
| Verification and delivery | [Evaluation](phase10.md) · [API](phase11.md) · [Portfolio](phase12.md) · [Deployment](phase13.md) |

## Data and attribution

Chen, D. (2015). [Online Retail](https://doi.org/10.24432/C5BW33). UCI Machine Learning Repository, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The [retail processing project](https://github.com/Abdul1528/retail-sales-analytics) classifies transactions and flags duplicates. This project aggregates eligible sales and cancellations from 541,909 source lines across 38 countries. The public snapshot omits invoice numbers, customer IDs and descriptions.

Model files are downloaded separately from [Qwen GGUF](https://huggingface.co/bartowski/Qwen2.5-0.5B-Instruct-GGUF) and [MiniLM](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2). The [llama.cpp](https://github.com/ggml-org/llama.cpp) runtime and third-party assets retain their own licenses.

**Abdul Gafur Sheik** · Retail analytics and applied AI
