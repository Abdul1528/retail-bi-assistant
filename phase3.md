# Phase 3 — Running Qwen on the Dell Inspiron 3505

## 1. Choose a model that fits

This laptop has a Ryzen 5 3450U with four cores and eight threads, integrated Radeon graphics, 8 GiB installed RAM and 5.89 GiB usable by Windows. Available physical memory varied between 445 and 636 MiB during inspection. The C drive had about 61 GiB free. Working memory is the constraint.

I chose Qwen2.5-0.5B-Instruct in Q4_K_M GGUF format. Quantization stores many weights at reduced precision to save memory. The weights occupy 397,808,192 bytes, about 379 MiB. The program also needs memory for calculations and context. Windows can page data to disk under pressure, so response time varies.

## 2. Run the assistant in the PyCharm terminal

~~~powershell
.\.venv\Scripts\python.exe assistant.py --local "How many orders did we receive?"
~~~

The local copies are already installed. To reproduce the installation on Windows x64, run .\setup_model.ps1 from the project folder. It downloads and checks the hashes of the [Qwen GGUF file](https://huggingface.co/bartowski/Qwen2.5-0.5B-Instruct-GGUF) and [llama.cpp b13580](https://github.com/ggml-org/llama.cpp/releases/tag/b13580). The model and runtime reside under .local-llm, excluded from Git. The existing retail_ai login and local MySQL service supply the figures.

## 3. Follow one question in the debugger

1. Start at local_answer in assistant.py. It calls classify in local_model.py. The model process receives the question and short examples. Database rows stay in MySQL and Python.
2. The system message provides labelled examples. These examples guide the current response without changing model weights. The user message contains the question. Tokens are the small units of text processed by the model.
3. Python launches llama-completion.exe with three CPU threads, zero GPU layers and room for 512 tokens. The model predicts a continuation. A grammar restricts it to net, gross, orders, cancel or other. Temperature zero selects the most likely permitted token at each step. A valid label can still be wrong.
4. LABELS translates the output to a business term. interpret checks for supporting words and rejects common unsupported filters. For example, profit margin needs cost data and cannot be inferred from net revenue. These simple checks have limited language coverage.
5. For an accepted orders prediction, Python calls mysql_answer("total orders"). MySQL counts distinct eligible sales invoices. Pandas prepares the answer and the CLI shows the SQL. A rejected prediction returns a clarification before any query.
6. The model exits after each question to release memory. This adds startup time. The --mysql and --source options still work independently.

## 4. Evaluate the classifier

~~~powershell
.\.venv\Scripts\python.exe evaluate_model.py
~~~

Read phase3-results.txt from left to right as question, expected answer, raw prediction, checked decision and elapsed seconds. Timings include starting the model and exclude MySQL. This is a small development set used to design the checks. A separate unseen set is needed for general accuracy estimates.

Try "What were sales before cancellations?" and then "Show total gross revenue". Both ask for gross sales. The model can misread the first sentence. The assistant asks for clarification on disagreement. Use --mysql "Show total gross sales" to request that figure directly.

This version handles four full-period totals. Dates, individual countries and arbitrary SQL generation are outside this local mode.
