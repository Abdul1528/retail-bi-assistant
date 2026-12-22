# Phase 7 — Conversational memory with Qwen 2.5 0.5B

## 1. Start a conversation

From the PyCharm project terminal run the following command.

~~~powershell
.\.venv\Scripts\python.exe assistant.py --chat
~~~

Enter each question at the You> prompt. Keep this terminal session open between turns.

~~~text
Show me the top five countries by revenue in 2011
net
Exclude the United Kingdom
Now show Germany's monthly performance
What about France?
From October to November 2011
/context
Use orders
/reset
/exit
~~~

## 2. Trace what the assistant remembers

| Turn | What changes | Why |
| --- | --- | --- |
| Ranking by revenue | The question waits for net or gross | The distinction affects cancellation treatment |
| net | Qwen classifies net revenue and Python creates the top-five report | The first successful report becomes the active context |
| Exclude the United Kingdom | Keep the limit, metric and dates. Add the exclusion | MySQL reranks the remaining markets |
| Germany's monthly performance | Change to monthly, include Germany, clear the exclusion and limit | A five-row limit would hide months |
| What about France? | Replace Germany with France | Preserve the same basis for comparison |
| From October to November 2011 | Change only the date range | The end boundary is 1 December exclusive |
| Use orders | Reclassify the metric and count distinct invoices | Country and dates remain active |

The live net sales example covered 1 January through 9 December 2011. The UK led with GBP 7,514,636.44. After exclusion the Netherlands led with GBP 275,877.06. France recorded GBP 25,017.64 in October and GBP 30,638.12 in November. December data ends on the ninth.

## 3. Follow the code in PyCharm

1. In assistant.py, main() delegates --chat to chat(). That function creates a Conversation once before reading input in a loop. Creating it inside the loop would forget the report at each turn.
2. In conversation.py, set a breakpoint inside Conversation.reply(). current stores one successful Request. pending holds a short unresolved ranking question when the metric needs clarification. /context shows the successful report. /reset clears both. /help lists example language.
3. In follow_up(), inspect previous and the result of dataclasses.replace(). It creates a copy of the frozen Request with selected fields changed. Changing only a country reuses the earlier Qwen prediction. The printed prediction belongs to the active metric.
4. A fresh question falls back to retail_query.parse(). It starts from the dataset defaults and calls Qwen for the metric. Use an explicit follow-up such as "Use orders" when changing only the metric. A full question such as "Show total orders" starts a new report.
5. answer_request() sends each candidate through Phase 6 validation and MySQL. Only after a successful result does reply() assign self.current = candidate. If the query fails, /context still shows the previous successful report.

## 4. Understand scope and test it

The memory lives in the running Python process. Exiting clears it. The existing database audit log continues recording report events. The chat supports specific follow-up patterns, one market filter and one active report. Use --knowledge separately for glossary questions. Repeating the whole conversation in the model prompt would consume the 512-token context budget.

~~~powershell
.\.venv\Scripts\python.exe -m unittest -v verify_phase7 verify_phase6 verify_phase4 verify_phase2
~~~

The six offline memory tests simulate the model and database so they can check state changes directly. The earlier suites include real Qwen and MySQL calls.
