"""One last successful request per terminal conversation."""
from dataclasses import dataclass, replace
from datetime import timedelta
import re

from retail_query import MARKETS, PHRASES, Request, answer_request, extract_period, parse

HELP = """Start with 'Show top 5 countries by net revenue in 2011'.
Follow up with 'Exclude the UK', 'Show Germany's monthly performance',
'What about France?', 'From October to November 2011' or 'Use orders'.
Commands: /context, /report, /reset, /help, /exit."""


def describe(request):
    if request is None:
        return "No active report."
    scope = "all markets"
    if request.country:
        scope = f"excluding {request.country}" if request.exclude else request.country
    group = {"product": "by product", "month": "monthly", "country": "by country", "total": "total"}[request.group]
    if request.limit:
        category = "products" if request.group == "product" else "countries"
        group = f"top {request.limit} {category}"
    last = request.end - timedelta(days=1)
    return f"{request.metric} | {group} | {scope} | {request.start} to {last}"


def follow_up(text, previous):
    if text in {"all markets", "all countries", "remove country filter"}:
        return replace(previous, country=None, exclude=False)
    if text in {"monthly", "by month", "show monthly performance", "break it down by month"}:
        return replace(previous, group="month", limit=None)
    if text in {"by country", "break it down by country"}:
        return replace(previous, group="country", limit=None, country=None, exclude=False)
    if text in {"total", "show total"}:
        return replace(previous, group="total", limit=None)
    monthly = re.fullmatch(r"(?:show )?(.+)'s monthly performance|(?:show )?monthly performance (?:in|for) (.+)", text)
    country = re.fullmatch(r"(exclude|excluding|what about|only|in|for) (?:the )?(.+)", text)
    if monthly:
        name = monthly[1] or monthly[2]
        if name not in MARKETS:
            raise ValueError("Choose a known retail market.")
        return replace(previous, country=MARKETS[name], exclude=False, group="month", limit=None)
    if country and country[2] in MARKETS:
        excluded = country[1] in {"exclude", "excluding"}
        if excluded and previous.country and not previous.exclude:
            raise ValueError("Use 'all markets' before excluding a country from a single-market report.")
        if excluded:
            return replace(previous, country=MARKETS[country[2]], exclude=True)
        if previous.group == "product":
            return replace(previous, country=MARKETS[country[2]], exclude=False)
        group = "total" if previous.group == "country" else previous.group
        return replace(previous, country=MARKETS[country[2]], exclude=False, group=group, limit=None)
    if text.startswith(("from ", "between ", "in ", "for ", "what about ")):
        period = text.replace("what about ", "in ", 1)
        rest, start, end = extract_period("report " + period)
        if rest == "report":
            return replace(previous, start=start, end=end)
    metric = re.fullmatch(r"(?:use|switch to|what about) (.+)", text)
    if metric and metric[1] in PHRASES:
        change = parse(metric[1])
        return replace(previous, metric=change.metric, prediction=change.prediction)
    return None


@dataclass
class Conversation:
    current: Request | None = None
    pending: str | None = None

    def prepare(self, question):
        text = " ".join(question.lower().replace("\u2019", "'").split()).rstrip("?.")
        if text == "/reset":
            self.current = None
            self.pending = None
            return "Report context cleared."
        if text == "/context":
            return describe(self.current)
        if text == "/report":
            if self.current is None:
                return "Ask a report question first."
            from insights import export
            return str(export(self.current))
        if text == "/help":
            return HELP
        text = text.removeprefix("now ")
        if self.pending and text in {"net", "gross", "net sales", "gross sales", "net revenue", "gross revenue"}:
            text = self.pending.replace("revenue", text.split()[0] + " revenue", 1)
        self.pending = None
        if len(text) <= 180 and re.search(r"\bby revenue(?: |$)", text):
            self.pending = text
            return "Do you mean net or gross revenue? Reply 'net' or 'gross'."
        candidate = follow_up(text, self.current) if self.current else None
        if candidate is None:
            candidate = parse(text)
        return candidate

    def reply(self, question):
        candidate = self.prepare(question)
        if isinstance(candidate, str):
            return candidate
        result = answer_request(candidate)
        self.current = candidate
        return describe(candidate) + "\n" + result


def chat(initial=None):
    session = Conversation()
    print(HELP)
    while True:
        try:
            question = initial if initial is not None else input("You> ")
            initial = None
            if question.strip().lower() in {"/exit", "exit", "quit"}:
                return
            if question.strip():
                print(session.reply(question))
        except (EOFError, KeyboardInterrupt):
            return
        except (ValueError, RuntimeError, OSError, ArithmeticError) as error:
            print(error)
            print("Current report:", describe(session.current))
