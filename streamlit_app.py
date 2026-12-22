"""Local retail dashboard and conversational reports."""
from functools import partial
import sqlite3
import os

import streamlit as st

from conversation import Conversation, describe
CLOUD = os.environ.get("RETAIL_SNAPSHOT") == "1"
if CLOUD:
    from cloud_reports import read_snapshot as _read_frame
    from cloud_runtime import capacity, prepare
else:
    from database import _read_frame
from insights import analyse, display, figure_for, report_html
from retail_query import END, FIRST, Request

st.set_page_config(page_title="Retail intelligence | Sales assistant", page_icon=":material/insights:")


@st.cache_data(ttl=300, max_entries=1)
def overview():
    return _read_frame("monthly")


def clear_chat():
    st.session_state.dialogue = Conversation()
    st.session_state.history = []


def render_report(request, frame, key):
    notes, data = analyse(request, frame)
    st.caption(describe(request))
    if request.end == END and request.group != "month":
        st.caption("December 2011 covers only the first nine days.")
    if request.group == "product":
        st.caption("Merchandise only, grouped by product code.")
    if request.metric != request.prediction:
        st.caption(f"Used your explicit metric. Qwen suggested {request.prediction}.")
    if request.group == "total":
        st.metric(request.metric.capitalize(), display(data.iloc[0, 0], request.metric), border=True)
    else:
        st.markdown("  \n".join(notes))
        figure = figure_for(request, data)
        if request.group == "month":
            figure.update_layout(height=310)
        st.plotly_chart(figure, key=f"plot-{key}", alt=f"{describe(request)}. {notes[0]}")
    with st.expander("View data and SQL"):
        st.dataframe(data, hide_index=True, alt=describe(request))
        st.code(frame.attrs["sql"], language="sql")
    with st.container(horizontal=True):
        st.download_button("HTML report", partial(report_html, request, frame),
                           "retail-report.html", "text/html", key=f"html-{key}",
                           on_click="ignore", icon=":material/download:")
        st.download_button("CSV data", data.to_csv(index=False), "retail-data.csv", "text/csv",
                           key=f"csv-{key}", on_click="ignore", icon=":material/table_view:")


def respond(question, glossary, session):
    if not CLOUD:
        return answer(question, glossary, session)
    if not capacity.acquire(blocking=False):
        return "The model is serving another request. Please try again shortly."
    try:
        try:
            prepare(glossary)
        except Exception:
            return "Model setup failed. Retry shortly. The sales overview is still available in New chat."
        return answer(question, glossary, session)
    finally:
        capacity.release()


def answer(question, glossary, session):
    if glossary:
        from retrieval import explain
        return explain(question)
    if question.strip().startswith("/"):
        return "Use New chat to reset, or download the report below an answer."
    request = session.prepare(question)
    if isinstance(request, str):
        return request
    frame = _read_frame(request)
    session.current = request
    return request, frame


def show_answer(answer, key):
    if isinstance(answer, str):
        body, _, source = answer.partition("\n\nSource: ")
        st.text(body)
        if source:
            st.caption(f"Source · {source}")
    else:
        render_report(*answer, key)


if "dialogue" not in st.session_state:
    clear_chat()
session = st.session_state.dialogue
history = st.session_state.history

with st.sidebar:
    st.header("Retail intelligence")
    st.button("New chat", key="reset", on_click=clear_chat, icon=":material/add:", width="stretch")
    mode = st.segmented_control("Question type", ["Sales", "Glossary"], default="Sales",
                                selection_mode="single", required=True, key="mode")
    glossary = mode == "Glossary"
    st.subheader("Try a question")
    examples = (["How do we measure customer retention?", "What is average order value?",
                 "How do we calculate profit margin?"] if glossary else
                ["Show monthly net sales in Germany in 2011", "Top 5 products by net sales",
                 "Top 5 countries by net revenue in 2011 excluding the UK"])
    picked = None
    for index, example in enumerate(examples):
        if st.button(example, key=f"{mode}-{index}", width="stretch"):
            picked = example
    context = st.empty()
    st.divider()
    st.caption("Qwen 2.5 · 0.5B · CPU")
    if CLOUD:
        st.caption("Public demo · Monthly aggregates · The first question downloads verified model files.")
        st.markdown("[UCI Online Retail](https://doi.org/10.24432/C5BW33) · Chen (2015) · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)")
    st.caption("History lasts for this browser session.")

st.title("Retail sales assistant")
st.caption("1 Dec 2010 – 9 Dec 2011 · GBP · December 2011 is partial")
prompt = st.chat_input("Ask about a retail definition" if glossary else "Ask about sales, orders or cancellations",
                       key="question", max_chars=180, submit_mode="disable")
question = picked or prompt
if not history and not question:
    if glossary:
        st.subheader("Explore business definitions")
        st.write("Ask about a metric to see its calculation and the matching section of the retail glossary.")
    else:
        try:
            with st.spinner("Loading monthly sales…"):
                monthly = overview()
            for card, field in zip(st.columns(3), ("net_sales", "gross_sales", "cancellation_value")):
                card.metric(field.replace("_", " ").capitalize(),
                            f"£{monthly[field].sum():,.2f}", border=True)
            st.subheader("Monthly net sales")
            summary = Request("net sales", "month", FIRST, END, None, False, None, "net sales")
            render_report(summary, monthly[["month", "net_sales"]], "overview")
        except (RuntimeError, ValueError, OSError) as error:
            st.error(str(error))
            st.button("Retry overview", key="retry")

for index, (user_text, response) in enumerate(history):
    with st.chat_message("user"):
        st.text(user_text)
    with st.chat_message("assistant", avatar=":material/insights:"):
        show_answer(response, index)

if question:
    with st.chat_message("user"):
        st.text(question)
    with st.chat_message("assistant", avatar=":material/insights:"):
        try:
            with st.spinner("Searching the glossary…" if glossary else "Preparing your report…", show_time=True):
                response = respond(question, glossary, session)
            show_answer(response, len(history))
        except (ValueError, RuntimeError, OSError, ArithmeticError, sqlite3.Error) as error:
            response = "Report unavailable. Please try another question." if CLOUD and not isinstance(error, ValueError) else str(error)
            st.error(response)
        history.append((question, response))
        if CLOUD:
            del history[:-10]
if session.current:
    context.caption("Active report · " + describe(session.current))
