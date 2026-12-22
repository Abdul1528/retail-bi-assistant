"""Calculate findings on unrounded aggregates and export self-contained reports."""
from datetime import datetime
from decimal import Decimal, ROUND_HALF_UP
from html import escape
from pathlib import Path
from urllib.parse import quote

import pandas as pd

from retail_query import END


def display(value, metric):
    if metric == "orders":
        return f"{int(value):,}"
    rounded = Decimal(value).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return f"GBP {rounded:,.2f}"


def analyse(request, frame):
    metric = request.metric
    column = metric.replace(" ", "_")
    values = frame[column]
    label = metric.capitalize()
    if request.group == "total":
        return [f"{label} totalled {display(values.iloc[0], metric)}."], frame
    if request.group != "month":
        key = frame.columns[0]
        leader = frame.iloc[0][key]
        notes = [f"{leader} ranked first for {metric} at {display(values.iloc[0], metric)}."]
        if len(values) > 1:
            gap = values.iloc[0] - values.iloc[1]
            second = frame.iloc[1][key]
            notes.append(f"The gap to {second} was {display(gap, metric)}.")
            if metric == "cancellation value":
                notes.append("Compare cancellations with gross sales before prioritising a review.")
            else:
                notes.append("Compare the two leaders over another period to check whether the ranking holds.")
        return notes, frame

    data = frame.copy()
    months = pd.PeriodIndex(frame["month"], freq="M")
    partial = months == pd.Period(END, freq="M")
    data["coverage"] = ["Partial" if flag else "Full" for flag in partial]
    changes = ["-"] * len(data)
    flags = []
    for i in range(1, len(data)):
        prior = Decimal(str(values.iloc[i - 1]))
        if partial[i] or partial[i-1] or months[i] != months[i-1] + 1 or prior <= 0:
            continue
        change = (Decimal(str(values.iloc[i])) - prior) * 100 / prior
        changes[i] = f"{change:+.2f}%"
        if abs(change) >= 25:
            flags.append(str(months[i]))
    data["MoM"] = changes
    complete = data.loc[~partial]
    notes = []
    if not complete.empty:
        high = complete.loc[complete[column].idxmax()]
        low = complete.loc[complete[column].idxmin()]
        notes.append(f"Highest complete month: {high['month']} ({display(high[column], metric)}).")
        if len(complete) > 1:
            notes.append(f"Lowest complete month: {low['month']} ({display(low[column], metric)}).")
        last = len(complete) - 1
        if changes[last] != "-":
            notes.append(f"{label} changed {changes[last]} from {months[last-1]} to {months[last]}.")
    if partial.any():
        notes.append("December 2011 covers nine days and is excluded from growth and extremes.")
    if flags:
        notes.append("Review changes of at least 25% in " + ", ".join(flags) + ".")
        notes.append("Check order counts and cancellation values in those months before attributing a cause.")
    elif not any(item != "-" for item in changes):
        notes.append("Growth requires adjacent complete months and a positive starting value.")
    return notes, data


def figure_for(request, data):
    import plotly.graph_objects as go

    metric = request.metric
    amounts = data[metric.replace(" ", "_")].astype(float).tolist()
    unit = "" if metric == "orders" else " (GBP)"
    title = metric.capitalize() + unit
    figure = go.Figure()
    if request.group == "month":
        # Include missing months as gaps so a line cannot imply continuous observations.
        series = pd.Series(amounts, index=pd.PeriodIndex(data.month, freq="M"))
        series = series.reindex(pd.period_range(series.index.min(), series.index.max(), freq="M"))
        colours = ["#da7730" if str(m) == "2011-12" else "#08796d" for m in series.index]
        figure.add_scatter(x=series.index.astype(str).tolist(), y=series.tolist(),
                           mode="lines+markers", line_color="#08796d",
                           marker=dict(size=10, color=colours))
        figure.update_xaxes(type="category")
        figure.update_yaxes(title=title)
    elif request.group == "total":
        figure.add_indicator(mode="number", value=amounts[0], title={"text": title},
                             number={"valueformat": ",d" if metric == "orders" else ",.2f"})
    else:
        figure.add_bar(y=data.iloc[:, 0].astype(str).tolist(), x=amounts,
                       orientation="h", marker_color="#08796d")
        figure.update_yaxes(type="category", autorange="reversed", automargin=True)
        figure.update_xaxes(title=title)
        figure.update_layout(height=max(340, 32 * len(amounts) + 100))
    figure.update_layout(template="plotly_white", font=dict(family="Arial", color="#173449"),
                         margin=dict(t=25, b=55, l=75, r=25), showlegend=False)
    return figure


def chart(request, data):
    return figure_for(request, data).to_html(full_html=False, include_plotlyjs=True, config={"displaylogo": False})


def report_html(request, frame):
    from conversation import describe

    notes, data = analyse(request, frame)
    column = request.metric.replace(" ", "_")
    table = data.copy()
    table[column] = table[column].map(lambda value: display(value, request.metric))
    csv = quote(data.to_csv(index=False), safe="")
    items = "".join(f"<li>{escape(note)}</li>" for note in notes)
    scope = describe(request)
    if request.group == "product":
        scope += " | merchandise codes only"
    if request.end == END and request.group != "month":
        scope += " | December 2011 is partial"
    page = f"""<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{escape(scope)}</title><style>
body{{margin:4% auto;padding:0 5%;max-width:980px;font:16px/1.55 Arial;color:#173449}}
h1{{font-size:2.4rem;line-height:1.12;margin:12px 0}}b,a{{color:#08796d}}
nav{{display:flex;justify-content:space-between;flex-wrap:wrap;gap:12px}}
table{{width:100%;border-collapse:collapse}}th,td{{padding:8px;border-bottom:1px solid #cedcdd;text-align:right}}
th:first-child,td:first-child{{text-align:left}}pre{{white-space:pre-wrap}}section{{overflow:auto}}
@media print{{nav,details,.modebar{{display:none}}tr{{break-inside:avoid}}}}
</style><body><nav><b>RETAIL ANALYTICS</b>
<a download="retail-data.csv" href="data:text/csv;charset=utf-8,{csv}">Download CSV</a>
<button onclick="window.print()">Print / Save PDF</button></nav>
<h1>{escape(request.metric.capitalize())}</h1><p>{escape(scope)}</p>
<ul>{items}</ul>{chart(request,data)}
<section>{table.to_html(index=False,border=0)}</section>
<details><summary>{'SQLite query' if frame.attrs['sql'].startswith('-- SQLite') else 'MySQL query'}</summary><pre>{escape(frame.attrs['sql'])}</pre></details></body></html>"""
    return page


def export(request):
    from database import _read_frame

    page = report_html(request, _read_frame(request))
    column = request.metric.replace(" ", "_")
    folder = Path(__file__).with_name("reports")
    folder.mkdir(exist_ok=True)
    path = folder / f"{request.group}-{column}-{datetime.now():%Y%m%d-%H%M%S-%f}.html"
    path.write_text(page, encoding="utf-8")
    return path
