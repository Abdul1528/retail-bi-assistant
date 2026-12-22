# Phase 11 | A local retail API

An API lets another program ask the assistant a question without operating the Streamlit interface. The two interfaces share the Python reporting logic. Each HTTP request needs a complete question. Use Streamlit for conversational follow-ups.

## Try a report

When stopped, double-click Open Retail API.cmd from the project folder. Close that terminal with Ctrl+C to stop it. Run only one copy. Open http://127.0.0.1:8011/docs and expand POST /reports. Click Try it out, paste the body below and click Execute. Swagger's interface may require internet access for its JavaScript. PowerShell works locally.

~~~json
{"question":"Show total net sales"}
~~~

~~~powershell
$base = 'http://127.0.0.1:8011'
Invoke-RestMethod "$base/health"
Invoke-RestMethod "$base/reports" -Method Post -ContentType application/json -Body '{"question":"Show total net sales"}' | ConvertTo-Json
Invoke-RestMethod "$base/glossary" -Method Post -ContentType application/json -Body '{"question":"How is net sales worked out?"}'
~~~

## Follow the code

1. Uvicorn listens on the laptop. FastAPI matches the HTTP method and path to a function in api.py. GET /health checks whether the process responds. It does not run the model or contact MySQL.
2. POST carries the question as JSON. Pydantic constructs Question and rejects blank text, extra fields, commands, model delimiters and questions longer than 180 characters. A validation failure returns HTTP 422.
3. The capacity dependency takes a lock before processing and releases it in finally, even on failure. One worker protects limited RAM. A second simultaneous API question gets 429. Streamlit has a separate process so avoid running both workloads simultaneously.
4. For reports, retail_query.parse extracts dates, country, ranking and metric. local_model.classify runs Qwen2.5-0.5B-Instruct locally. Explicit metric mappings take priority. For supported paraphrases Python checks the prediction against the wording.
5. database._read_frame uses the Phase 6 SQL checks and read-only MySQL account. MySQL calculates the totals. The Report schema returns the interpreted scope and rows. Decimal amounts travel as strings to retain precision. The original snapshot returns 9748131.0740 GBP for 1 December 2010 through 9 December 2011. The final month is partial.
6. For glossary questions, retrieval.explain retrieves two passages using MiniLM and asks Qwen to select a passage or abstain. partition separates the source from the answer. A missing match returns a fallback with a null source.
7. Unexpected service errors return 503 without exposing local paths. Run the tests below to check input handling, contention, errors, real model responses, the snapshot total and SQL policy.

~~~powershell
.\.venv\Scripts\python.exe -m unittest -v verify_phase11 verify_phase6
~~~

## Container preparation (untested)

The Windows defaults still use setup_model.ps1 assets and the retail_ai login path. The Dockerfile builds a Linux CPU executable and selects it via RETAIL_LLAMA. RETAIL_MYSQL_FILE points to a runtime MySQL option file. The build context excludes credentials, logs, data and model weights. Docker was unavailable on the laptop.

On a Docker host with a reachable read-only retail database, supply a private client option file outside the repository with a [client] section containing host, user and password. The container must be able to read it as UID 10001. The host Windows login path cannot be used inside Linux. Avoid exposing MySQL publicly. Set RETAIL_CNF in PowerShell to the absolute path of that file. From the project directory run the following with Docker Desktop in Linux container mode.

~~~powershell
docker build -t retail-api .
docker run --rm -p 127.0.0.1:8011:8011 --mount "type=bind,src=$env:RETAIL_CNF,dst=/run/secrets/mysql.cnf,readonly" --mount "type=bind,src=$PWD/.local-llm/model.gguf,dst=/app/.local-llm/model.gguf,readonly" --mount "type=bind,src=$PWD/.local-llm/minilm.onnx,dst=/app/.local-llm/minilm.onnx,readonly" --mount "type=bind,src=$PWD/.local-llm/tokenizer.json,dst=/app/.local-llm/tokenizer.json,readonly" retail-api
~~~

Stop the native API before using the same port. Repeat the three requests above to verify the container. The SQLite index and audit log are ephemeral in this example. Keep this unauthenticated service on localhost.
