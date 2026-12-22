# Phase 5 — Local retrieval with MiniLM and Qwen 0.5B

## 1. Ask a definition question

Open the PyCharm terminal at the project root. The current installation is ready. For a fresh Windows installation use the Phase 2 environment, install requirements.txt and run .\setup_model.ps1. The setup downloads the Qwen model, llama.cpp and the [quantized MiniLM encoder and tokenizer](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2).

~~~powershell
.\.venv\Scripts\python.exe assistant.py --knowledge "How do we measure customer retention?"
~~~

The answer explains how to group known buyers by their first purchase month. If 100 buyers first purchased in January and 28 of them purchased in March, March retention for that cohort is 28%. This illustration allows a buyer to skip February. The actual command returns the sourced definition. It does not calculate a live retention figure.

## 2. Inspect the knowledge source

[knowledge.md](knowledge.md) has 14 small sections based on the retail data dictionary, Phase 1 conventions and SQL fields. Each heading and its paragraph form one chunk. Keeping a definition together with its formula and exclusions prevents a search from separating important conditions from the answer.

## 3. Convert text to vectors

Follow Encoder.encode in [retrieval.py](retrieval.py). The tokenizer maps text to token IDs. MiniLM runs locally on two CPU threads and outputs one vector per token. The code averages those vectors and divides the result by its length. Each single input is unpadded. A section longer than 256 tokens needs splitting.

## 4. Save and search the index

retrieve stores 384-component float32 vectors in .local-llm/knowledge.sqlite. SQLite stores the title, source version and vector bytes. A changed glossary triggers a rebuild on the next search. The current glossary supplies the display text. To add a definition, add a unique level-two heading and one short paragraph and rerun the tests.

The expression query @ vector computes cosine similarity because both vectors have unit length. NumPy compares all 14 chunks. At this scale a full scan keeps setup small. The score measures similarity, not probability of correctness.

## 5. Provide the best passages to Qwen

For the retention question MiniLM scored Customer retention 0.622 and Repeat customer rate about 0.42. The first describes a cohort over time. The second describes how many buyers ordered twice in a period. They answer different questions.

explain places both passages in a prompt. generate in [local_model.py](local_model.py) invokes Qwen 0.5B on the CPU. The model generates A, B or X. X means neither passage answers the question. Python can override A or B when the question names one section explicitly. This handles close concepts such as net and gross revenue. Python returns the selected paragraph verbatim with its heading and cosine score. This is extractive RAG.

## 6. Know when to abstain

The assistant declines a top score below 0.40, a selected passage below 0.40 or a selected passage more than 0.10 behind the top score. These are provisional rules. Related but unsupported questions can still retrieve a plausible passage. Ask about one definition at a time.

## 7. Test both workflows

~~~powershell
.\.venv\Scripts\python.exe assistant.py --knowledge "How do we count orders?"
.\.venv\Scripts\python.exe assistant.py --knowledge "How do we calculate profit margin?"
.\.venv\Scripts\python.exe assistant.py --ask "Show monthly orders in Germany from October to November 2011"
.\.venv\Scripts\python.exe verify_phase5.py
.\.venv\Scripts\python.exe -m unittest verify_phase4 verify_phase2
~~~

The knowledge path uses local notes. The numeric path uses read-only MySQL. The seven knowledge checks cover six expected section titles with source labels and one unrelated question. They test these examples, not general accuracy.
