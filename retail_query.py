"""Phase 4. Compile a supported retail question into a single aggregate query."""
from calendar import month_name
from dataclasses import dataclass
from datetime import date
from decimal import Decimal, ROUND_HALF_UP
import re

from local_model import classify, interpret

COUNTRIES = """United Kingdom|France|Australia|Netherlands|Germany|Norway|EIRE|Switzerland|Spain|Poland|Portugal|Italy|Belgium|Lithuania|Japan|Iceland|Channel Islands|Denmark|Cyprus|Sweden|Austria|Israel|Finland|Bahrain|Greece|Hong Kong|Singapore|Lebanon|United Arab Emirates|Saudi Arabia|Czech Republic|Canada|Unspecified|Brazil|USA|European Community|Malta|RSA"""
MARKETS: dict[str, str] = {name.lower(): name for name in COUNTRIES.split("|")}
MARKETS.update({"uk": "United Kingdom", "us": "USA"})
MONTHS = {name.lower(): i for i, name in enumerate(month_name) if i}
FIRST = date(2010, 12, 1)
END = date(2011, 12, 10)
METRICS = {
    "net sales": ("SUM(amount)", "transaction_type IN ('sale', 'cancellation')"),
    "gross sales": ("SUM(amount)", "transaction_type = 'sale'"),
    "orders": ("COUNT(DISTINCT InvoiceNo)", "transaction_type = 'sale'"),
    "cancellation value": ("-SUM(amount)", "transaction_type = 'cancellation'"),
}
PHRASES = {
    "net sales": "net sales", "net revenue": "net sales", "sales after cancellations": "net sales",
    "what revenue remained after cancellations": "net sales",
    "gross sales": "gross sales", "gross revenue": "gross sales", "sales before cancellations": "gross sales",
    "orders": "orders", "order count": "orders", "number of orders": "orders", "invoices": "orders",
    "cancellation value": "cancellation value", "value of cancelled orders": "cancellation value",
}
NUMBERS = dict(zip("one two three four five six seven eight nine ten".split(), range(1, 11)))
HELP = ("Please specify net sales, gross sales, orders or cancellation value. "
        "Try 'Show monthly net sales in Germany from October to November 2011'.")


@dataclass(frozen=True)
class Request:
    metric: str
    group: str
    start: date
    end: date
    country: str | None
    exclude: bool
    limit: int | None
    prediction: str


def period(first, year, last, final_year):
    if first not in MONTHS or last and last not in MONTHS:
        raise ValueError("Use full English month names.")
    start = date(int(year or final_year), MONTHS[first], 1)
    month = MONTHS[last or first]
    finish = date(int(final_year or year), month, 1)
    if not FIRST <= start <= finish < END:
        raise ValueError("Choose consecutive months within December 2010 to December 2011.")
    stop = date(finish.year + month // 12, month % 12 + 1, 1)
    return start, min(stop, END)


def extract_period(text):
    start, end = FIRST, END
    span = re.search(r" (?:between|from) ([a-z]+)(?: (\d{4}))? (?:and|to|through) ([a-z]+) (\d{4})$", text)
    single = re.search(r" (?:in|for) ([a-z]+) (\d{4})$", text)
    year = re.search(r" (?:in|for) (2010|2011)$", text)
    if year:
        start = max(FIRST, date(int(year[1]), 1, 1))
        end = min(END, date(int(year[1]) + 1, 1, 1))
        text = text[:year.start()]
    elif span:
        start, end = period(*span.groups())
        text = text[:span.start()]
    elif single:
        start, end = period(single[1], single[2], None, None)
        text = text[:single.start()]

    return text, start, end


def parse(question):
    text = " ".join(question.lower().split()).rstrip("?.").replace(", ", " ")
    text = re.sub(r"^(?:please )?(?:show me |show |give me |what were |what was |list )?(?:the )?", "", text)
    country = None
    exclude = False
    market_pattern = "|".join(map(re.escape, sorted(MARKETS, key=len, reverse=True)))
    markets = list(re.finditer(rf"\b(in|for|excluding|except) (?:the )?({market_pattern})\b", text))
    if len(markets) > 1:
        raise ValueError("Please specify only one market filter.")
    if markets:
        match = markets[0]
        country = MARKETS[match[2]]
        exclude = match[1] in {"excluding", "except"}
        text = (text[:match.start()] + text[match.end():]).strip().replace("  ", " ")

    text, start, end = extract_period(text)
    limit = None
    ranking = re.fullmatch(r"top (\w+) (countries|markets|products) by (.+)", text)
    if ranking:
        size, category, phrase = ranking.groups()
        group = "product" if category == "products" else "country" 
        limit = int(size) if size.isdecimal() else NUMBERS.get(size)
        if not limit or limit > 25 or (group == "country" and country and not exclude):
            raise ValueError("Choose 1 to 25 markets and omit single-country inclusion filters.")
    else:
        match = re.fullmatch(r"(?:(total|monthly) )?(.+?)(?: by (month|country))?", text)
        if not match or (match[1] and match[3]):
            raise ValueError(HELP)
        phrase = match[2]
        group = match[3] or ("month" if match[1] == "monthly" else "total")
    if phrase == "what is the value of cancelled orders":
        phrase = "value of cancelled orders"
    metric = PHRASES.get(phrase)
    if metric is None:
        # Only short, unfiltered paraphrases can reach the model fallback.
        vocabulary = set("how many much did we receive earn generate make get count the our was were is recorded placed received money lost to from after before cancellations cancelled orders invoices revenue sales net gross".split())
        if not phrase.split() or not set(phrase.split()) <= vocabulary:
            raise ValueError(HELP)
        prediction = classify(phrase)
        metric = interpret(phrase, prediction)
        if metric == "clarify":
            raise ValueError(HELP)
    else:
        prediction = classify(phrase)
    return Request(metric, group, start, end, country, exclude, limit, prediction)


def build_sql(request):
    aggregate, eligible = METRICS[request.metric]
    column = request.metric.replace(" ", "_")
    dimension = {"total": "", "month": "DATE_FORMAT(InvoiceDate, '%Y-%m') AS month, ",
                 "product": "StockCode AS product, ", "country": "Country AS market, "}[request.group]
    lines = [f"SELECT {dimension}COALESCE({aggregate}, 0) AS {column}", "FROM retail_lines",
             f"WHERE duplicate_flag = 0 AND {eligible}",
             f"  AND InvoiceDate >= '{request.start}' AND InvoiceDate < '{request.end}'"]
    if request.country:
        market = MARKETS[request.country.lower()]
        operator = "<>" if request.exclude else "="
        lines.append(f"  AND Country {operator} '{market}'")
    if request.group == "product":
        lines.extend([
            "  AND UPPER(StockCode) NOT IN ('POST','DOT','M','C2','BANK CHARGES','AMAZONFEE','S','B')",
            "  AND LEFT(UPPER(StockCode), 5) <> 'GIFT_'",
        ])
    if request.group == "month":
        lines.append("GROUP BY month ORDER BY month")
    elif request.group in {"country", "product"}:
        key = "StockCode" if request.group == "product" else "Country"
        lines.append(f"GROUP BY {key} ORDER BY {column} DESC, {key} ASC")
        if request.limit is not None:
            if type(request.limit) is not int or not 1 <= request.limit <= 25:
                raise ValueError("Invalid rank limit.")
            lines.append(f"LIMIT {request.limit}")
    return "\n".join(lines)


def answer_question(question):
    return answer_request(parse(question))


def answer_request(request):
    from database import _read_frame

    frame = _read_frame(request)
    sql = frame.attrs["sql"]
    column = request.metric.replace(" ", "_")
    notes = [f"Qwen predicted {request.prediction}. Selected metric: {request.metric}."]
    if request.prediction != request.metric:
        notes.append("The explicit wording overrode the model prediction.")
    if request.end == END:
        notes.append("December 2011 includes only the first nine days.")
    from insights import analyse
    findings, _ = analyse(request, frame)
    notes.extend(findings)
    if request.metric != "orders":
        frame[column] = frame[column].map(
            lambda x: f"{x.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP):,.2f}"
        )
        frame.rename(columns={column: column + "_GBP"}, inplace=True)
    return "\n".join([*notes, frame.to_string(index=False), "", "SQL", sql])

