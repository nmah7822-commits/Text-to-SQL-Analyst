"""Turns a plain-English question into a safe SQL query and runs it.

Flow: question -> LLM writes SQLite SQL -> safety check -> read-only run.
If the query fails, the error is sent back to the model once for a fix.
"""
import os
import re
import sqlite3
import time
from datetime import date
from pathlib import Path

import pandas as pd

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:  # python-dotenv is optional on hosted platforms
    pass

from database import DB_PATH, create_database

# A small, fast model keeps answers quick. Override with GROQ_MODEL in .env.
MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-20b")
MAX_ROWS = 500

FORBIDDEN = re.compile(
    r"\b(insert|update|delete|drop|alter|create|replace|truncate|attach|detach|"
    r"pragma|vacuum|reindex|grant|revoke)\b",
    re.IGNORECASE,
)


class CannotAnswer(Exception):
    """The question cannot be answered from the available tables."""


class UnsafeSQL(Exception):
    """The generated query is not a plain read-only SELECT."""


class QueryError(Exception):
    """The query still failed after one automatic fix."""


# ---------- database access ----------

def get_connection():
    """Open the database in read-only mode, so nothing can be changed."""
    create_database()
    uri = Path(DB_PATH).resolve().as_uri() + "?mode=ro"
    return sqlite3.connect(uri, uri=True)


def get_schema_info():
    """Return {table: {"columns": [(name, type)], "rows": count}} for the UI."""
    con = get_connection()
    cur = con.cursor()
    names = [r[0] for r in cur.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name")]
    info = {}
    for t in names:
        cols = [(c[1], c[2]) for c in cur.execute(f"PRAGMA table_info({t})")]
        count = cur.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
        info[t] = {"columns": cols, "rows": count}
    con.close()
    return info


def get_schema_text():
    """Schema plus real example values, so the model uses exact spellings."""
    info = get_schema_info()
    lines = [f"{t}({', '.join(f'{n} {ty}' for n, ty in d['columns'])})" for t, d in info.items()]
    con = get_connection()
    cur = con.cursor()

    def values(sql):
        return ", ".join(str(r[0]) for r in cur.execute(sql))

    lines.append("Values in orders.status: " + values("SELECT DISTINCT status FROM orders"))
    lines.append("Values in orders.payment_method: " + values("SELECT DISTINCT payment_method FROM orders"))
    lines.append("Values in products.category: " + values("SELECT DISTINCT category FROM products"))
    lines.append("Values in customers.city: " + values("SELECT DISTINCT city FROM customers"))
    lo, hi = cur.execute("SELECT MIN(order_date), MAX(order_date) FROM orders").fetchone()
    lines.append(f"orders.order_date runs from {lo} to {hi} (format YYYY-MM-DD)")
    con.close()
    return "\n".join(lines)


# ---------- LLM ----------

SYSTEM_PROMPT = """You are an expert SQLite analyst for an online store in Pakistan.
Write ONE SQLite SELECT query that answers the user's question.

Rules:
- Return only the SQL. No explanation, no markdown, no comments.
- Use only the tables and columns in the schema below.
- Money is in Pakistani rupees (Rs.). Revenue means SUM(total_amount) of orders with status 'Delivered', unless the user says otherwise.
- Dates are text in YYYY-MM-DD. Use strftime('%Y-%m', order_date) for months. Today is {today}.
- Give columns short, readable aliases (for example product, revenue, orders).
- Sort results sensibly. Use LIMIT for "top" questions.
- If the question cannot be answered from this schema, return exactly: CANNOT_ANSWER

Schema:
{schema}
"""

_client = None


def _get_client():
    global _client
    if _client is None:
        from groq import Groq
        key = os.getenv("GROQ_API_KEY")
        if not key:
            raise RuntimeError("GROQ_API_KEY is missing. Add it to your .env file or Streamlit secrets.")
        _client = Groq(api_key=key)
    return _client


def _call_llm(messages):
    client = _get_client()
    kwargs = dict(model=MODEL, messages=messages, temperature=0, max_completion_tokens=1500)
    try:
        # "low" reasoning effort makes gpt-oss models much faster.
        resp = client.chat.completions.create(reasoning_effort="low", **kwargs)
    except Exception as e:
        if "reasoning" not in str(e).lower():
            raise
        resp = client.chat.completions.create(**kwargs)
    return resp.choices[0].message.content or ""


def clean_sql(text):
    text = text.strip()
    text = re.sub(r"^```(?:sql)?", "", text, flags=re.IGNORECASE).strip()
    text = re.sub(r"```$", "", text).strip()
    return text.rstrip(";").strip()


def generate_sql(question, schema, previous_sql=None, error=None):
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT.format(today=date.today().isoformat(), schema=schema)},
        {"role": "user", "content": question},
    ]
    if previous_sql and error:
        messages.append({"role": "assistant", "content": previous_sql})
        messages.append({"role": "user", "content": f"That query failed with this error: {error}\nReturn a corrected SQL query only."})
    return clean_sql(_call_llm(messages))


# ---------- safety and execution ----------

def validate_sql(sql):
    if sql.strip().upper() == "CANNOT_ANSWER":
        raise CannotAnswer()
    if not re.match(r"^\s*(select|with)\b", sql, re.IGNORECASE):
        raise UnsafeSQL("Only SELECT queries are allowed.")
    if ";" in sql or "--" in sql or "/*" in sql:
        raise UnsafeSQL("Multiple statements and comments are not allowed.")
    if FORBIDDEN.search(sql):
        raise UnsafeSQL("This query tries to change data, which is not allowed.")


def run_query(sql):
    con = get_connection()
    try:
        return pd.read_sql_query(f"SELECT * FROM ({sql}) LIMIT {MAX_ROWS}", con)
    finally:
        con.close()


def answer_question(question):
    """Return {"sql": str, "df": DataFrame, "seconds": float}."""
    start = time.perf_counter()
    schema = get_schema_text()
    sql = generate_sql(question, schema)
    for attempt in range(2):
        validate_sql(sql)
        try:
            df = run_query(sql)
            return {"sql": sql, "df": df, "seconds": time.perf_counter() - start}
        except Exception as e:
            if attempt == 1:
                raise QueryError(str(e))
            sql = generate_sql(question, schema, previous_sql=sql, error=str(e))