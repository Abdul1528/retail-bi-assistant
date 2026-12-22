"""Single-turn HTTP interface for the local retail assistant."""
from decimal import Decimal
from threading import Lock

from fastapi import Depends, FastAPI, HTTPException
from fastapi.exceptions import RequestValidationError
from pydantic import BaseModel, ConfigDict, Field, field_validator

from conversation import describe
from database import _read_frame
from retail_query import parse

app = FastAPI(title="Retail BI Assistant", version="1.0")
busy = Lock()


class Question(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    question: str = Field(min_length=1, max_length=180)

    @field_validator("question")
    @classmethod
    def validate_text(cls, value: str):
        if value.startswith("/") or "<|" in value or "\x00" in value:
            raise ValueError("Enter a plain retail question.")
        return value


class Report(BaseModel):
    scope: str
    rows: list[dict[str, str | int]] = Field(description="Monetary values are exact GBP decimal strings.")


class Definition(BaseModel):
    answer: str
    source: str | None


def capacity():
    if not busy.acquire(blocking=False):
        raise HTTPException(429, "Assistant busy. Try again shortly.", headers={"Retry-After": "5"})
    try:
        yield
    except (HTTPException, RequestValidationError):
        raise
    except Exception as exc:
        raise HTTPException(503, "Local assistant unavailable. Check model and database setup.") from exc
    finally:
        busy.release()


@app.get("/health")
def health():
    """Process liveness only."""
    return {"status": "ok"}


@app.post("/reports", dependencies=[Depends(capacity)])
def report(body: Question) -> Report:
    """Ask one complete sales question, e.g. Show total net sales."""
    try:
        request = parse(body.question)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    frame = _read_frame(request)
    rows = [{key: str(value) if isinstance(value, Decimal) else value
             for key, value in row.items()} for row in frame.to_dict("records")]
    return Report(scope=describe(request), rows=rows)


@app.post("/glossary", dependencies=[Depends(capacity)])
def glossary(body: Question) -> Definition:
    """Look up a retail definition, e.g. How is net sales worked out?"""
    from retrieval import explain
    answer, _, source = explain(body.question).partition("\n\nSource: ")
    return Definition(answer=answer, source=source or None)
