"""
AskData — Multi-user AI Data Analytics
Upload CSV/Excel files, inspect their schema, ask questions in plain English,
generate safe read-only SQL with Groq, and explore results as tables and charts.

Run:
    streamlit run app.py

Environment:
    GROQ_API_KEY=your_groq_api_key
    GROQ_MODEL=openai/gpt-oss-20b   (optional)
"""

from __future__ import annotations

import io
import os
import random
import re
import sqlite3
import time
from datetime import date, timedelta
from typing import Any

import pandas as pd
import plotly.express as px
import streamlit as st
from dotenv import load_dotenv
from groq import Groq
import sqlglot
from sqlglot import exp

load_dotenv()

DEFAULT_MODEL = "openai/gpt-oss-20b"

# ---------------------------------------------------------------------
# PAGE + THEME
# ---------------------------------------------------------------------
st.set_page_config(
    page_title="AskData | AI Analytics",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

BG = "#F8F1E7"
INK = "#3B2D34"
MUTED = "#806F76"
PURPLE = "#8A6B78"
PURPLE_DARK = "#72515F"
BORDER = "#E8DCE0"
WHITE = "#FFFFFF"

st.markdown(
    f"""
    <style>
    @import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700;800&family=Manrope:wght@400;500;600;700;800&display=swap');
    html, body, [class*="css"], .stApp {{font-family:'DM Sans',sans-serif;color:{INK};}}
    .stApp {{background:radial-gradient(circle at 85% 0%,rgba(138,107,120,.13),transparent 28rem),{BG};}}
    #MainMenu,footer {{visibility:hidden;}}
    header[data-testid="stHeader"] {{background:transparent;}}
    .block-container {{max-width:1500px;padding:1.55rem 2.1rem 2.7rem;}}
    section[data-testid="stSidebar"] {{background:#F2E8E8;border-right:1px solid {BORDER};}}
    section[data-testid="stSidebar"] > div {{padding-top:1.2rem;}}
    .brand {{display:flex;align-items:center;gap:11px;padding:.45rem 0 1.35rem;}}
    .logo {{width:42px;height:42px;border-radius:14px;display:flex;align-items:center;justify-content:center;
        color:white;font-size:21px;font-weight:800;background:linear-gradient(135deg,#A98494,#72515F);
        box-shadow:0 7px 18px rgba(114,81,95,.22);}}
    .brand-name {{font-family:Manrope,sans-serif;font-weight:800;font-size:1.24rem;line-height:1.1;color:{INK};}}
    .brand-sub {{color:{MUTED};font-size:.68rem;margin-top:4px;}}
    .eyebrow {{color:{PURPLE_DARK};font-size:.68rem;font-weight:800;letter-spacing:1.7px;text-transform:uppercase;}}
    .hero-title {{font-family:Manrope,sans-serif;font-size:2.2rem;font-weight:800;letter-spacing:-1px;margin:.35rem 0;color:{INK};}}
    .muted {{color:{MUTED};font-size:.84rem;line-height:1.55;}}
    .panel-title {{font-family:Manrope,sans-serif;font-weight:800;font-size:1rem;color:{INK};}}
    .panel-sub {{font-size:.72rem;color:{MUTED};margin-top:4px;line-height:1.5;}}
    .kpi {{background:white;border:1px solid {BORDER};border-radius:16px;padding:1rem 1.05rem;min-height:112px;
        box-shadow:0 7px 22px rgba(70,45,56,.045);}}
    .kpi-label {{font-size:.7rem;font-weight:700;color:{MUTED};letter-spacing:.3px;}}
    .kpi-value {{font-family:Manrope,sans-serif;font-size:1.5rem;font-weight:800;color:{INK};margin-top:.45rem;}}
    .kpi-note {{font-size:.67rem;color:{MUTED};margin-top:3px;}}
    .insight {{background:linear-gradient(145deg,#F2E7EB,#EADCE2);border:1px solid #E2CDD5;border-radius:16px;padding:1rem;}}
    .insight-title {{font-family:Manrope,sans-serif;font-weight:800;color:#493640;font-size:1rem;}}
    .insight-text {{font-size:.78rem;line-height:1.55;color:#725B66;}}
    .stButton>button[kind="primary"],button[kind="primary"] {{
        background:linear-gradient(135deg,#A98494,#72515F)!important;border:0!important;color:white!important;
        border-radius:10px!important;font-weight:800!important;min-height:2.55rem;
        box-shadow:0 5px 13px rgba(114,81,95,.15);}}
    .stButton>button[kind="primary"] p {{color:white!important;}}
    .stButton>button {{border-radius:10px!important;}}
    div[data-testid="stVerticalBlockBorderWrapper"] {{background:rgba(255,255,255,.92);border:1px solid {BORDER};border-radius:17px;
        box-shadow:0 7px 24px rgba(70,45,56,.035);}}
    div[data-testid="stForm"] {{background:white;border:1px solid {BORDER};border-radius:14px;padding:.9rem;}}
    div[data-testid="stTabs"] button[aria-selected="true"] {{color:{PURPLE_DARK}!important;}}
    div[data-testid="stDataFrame"] {{border:1px solid {BORDER};border-radius:11px;overflow:hidden;}}
    .stDownloadButton button {{border-radius:10px;border:1px solid {BORDER};color:{PURPLE_DARK};background:white;}}
    .foot {{border-top:1px solid {BORDER};margin-top:2.2rem;padding-top:1rem;text-align:center;color:#9A858D;font-size:.68rem;}}
    div[data-testid="stFileUploader"] section {{background:#FCF9F7;border:1px dashed #CDB9C1;border-radius:13px;}}
    input,textarea {{border-radius:10px!important;}}
    @media(max-width:800px) {{.block-container{{padding-left:1rem;padding-right:1rem;}}.hero-title{{font-size:1.65rem;}}}}
    </style>
    """,
    unsafe_allow_html=True,
)

# ---------------------------------------------------------------------
# SESSION STATE — each browser session has its own in-memory database
# ---------------------------------------------------------------------
DEFAULTS = {
    "db_conn": None,
    "tables": {},
    "table_sources": {},
    "schema_text": "",
    "query_result": None,
    "history": [],
    "last_question": "",
    "groq_key_input": "",
    "pending_question": "",
}
for key, value in DEFAULTS.items():
    if key not in st.session_state:
        st.session_state[key] = value


# ---------------------------------------------------------------------
# FILE INGESTION
# ---------------------------------------------------------------------
def clean_identifier(value: str) -> str:
    """Convert a filename/sheet name to a safe SQLite identifier."""
    value = re.sub(r"[^A-Za-z0-9_]+", "_", str(value).strip().lower())
    value = re.sub(r"_+", "_", value).strip("_")
    if not value:
        value = "uploaded_data"
    if value[0].isdigit():
        value = f"table_{value}"
    return value[:55]


def unique_name(base: str, existing: set[str]) -> str:
    candidate = clean_identifier(base)
    index = 2
    while candidate in existing:
        candidate = f"{clean_identifier(base)[:48]}_{index}"
        index += 1
    existing.add(candidate)
    return candidate


def normalize_dataframe(df: pd.DataFrame) -> pd.DataFrame:
    """Normalize headers and remove completely empty rows/columns."""
    frame = df.copy()
    frame = frame.dropna(axis=0, how="all").dropna(axis=1, how="all")
    if frame.empty or len(frame.columns) == 0:
        raise ValueError("This sheet has no usable data.")
    used: set[str] = set()
    names = []
    for index, column in enumerate(frame.columns):
        base = clean_identifier(str(column)) or f"column_{index + 1}"
        name = base
        suffix = 2
        while name in used:
            name = f"{base}_{suffix}"
            suffix += 1
        used.add(name)
        names.append(name)
    frame.columns = names
    # SQLite handles pandas missing values; normalize mixed object values to strings.
    for col in frame.columns:
        if pd.api.types.is_datetime64_any_dtype(frame[col]):
            frame[col] = frame[col].astype("string")
    return frame.reset_index(drop=True)


def read_uploaded_file(uploaded_file) -> dict[str, pd.DataFrame]:
    name = uploaded_file.name
    extension = name.rsplit(".", 1)[-1].lower()
    raw = uploaded_file.getvalue()
    if extension == "csv":
        try:
            frame = pd.read_csv(io.BytesIO(raw), low_memory=False)
        except UnicodeDecodeError:
            frame = pd.read_csv(io.BytesIO(raw), encoding="latin-1", low_memory=False)
        return {clean_identifier(name.rsplit(".", 1)[0]): normalize_dataframe(frame)}
    if extension in {"xlsx", "xls"}:
        sheets = pd.read_excel(io.BytesIO(raw), sheet_name=None)
        parsed = {}
        for sheet_name, frame in sheets.items():
            table_base = f"{name.rsplit('.', 1)[0]}_{sheet_name}"
            parsed[clean_identifier(table_base)] = normalize_dataframe(frame)
        return parsed
    raise ValueError(f"Unsupported file type: .{extension}")


def build_database_from_frames(
    named_frames: list[tuple[str, str, pd.DataFrame]],
) -> tuple[sqlite3.Connection, dict, dict]:
    """Create a fresh isolated in-memory SQLite DB for this browser session.

    named_frames: list of (proposed_table_name, source_label, dataframe)
    """
    conn = sqlite3.connect(":memory:", check_same_thread=False)
    tables: dict[str, pd.DataFrame] = {}
    sources: dict[str, str] = {}
    used: set[str] = set()
    for proposed_name, source, frame in named_frames:
        table_name = unique_name(proposed_name, used)
        # Keep a copy in session state for preview and chart suggestions.
        tables[table_name] = frame
        sources[table_name] = source
        frame.to_sql(table_name, conn, if_exists="fail", index=False)
    if not tables:
        conn.close()
        raise ValueError("No usable CSV or Excel sheets were found.")
    conn.execute("PRAGMA query_only = ON")
    return conn, tables, sources


def build_database(uploaded_files) -> tuple[sqlite3.Connection, dict, dict]:
    named = []
    for uploaded in uploaded_files:
        for proposed_name, frame in read_uploaded_file(uploaded).items():
            named.append((proposed_name, uploaded.name, frame))
    return build_database_from_frames(named)


def make_sample_frame() -> pd.DataFrame:
    """Fictional online-store orders so the app can be tried without a file."""
    rnd = random.Random(7)
    products = [
        ("Lawn Suit", "Clothing", 4500), ("Cotton Kurta", "Clothing", 2200),
        ("Wireless Earbuds", "Electronics", 6500), ("Smart Watch", "Electronics", 12500),
        ("Bedsheet Set", "Home", 4200), ("Dinner Set", "Home", 8900),
        ("Face Serum", "Beauty", 2400), ("Perfume", "Beauty", 5500),
    ]
    cities = ["Lahore", "Karachi", "Islamabad", "Faisalabad", "Multan", "Peshawar"]
    statuses = ["Delivered"] * 78 + ["Pending"] * 10 + ["Cancelled"] * 7 + ["Returned"] * 5
    today = date.today()
    rows = []
    for order_id in range(1, 1201):
        product, category, price = rnd.choice(products)
        quantity = rnd.choice([1, 1, 1, 2, 2, 3])
        status = rnd.choice(statuses)
        gross = price * quantity
        delivered = status == "Delivered"
        rows.append({
            "order_id": order_id,
            "order_date": (today - timedelta(days=rnd.randint(0, 364))).isoformat(),
            "product": product,
            "category": category,
            "city": rnd.choice(cities),
            "status": status,
            "quantity": quantity,
            "revenue_pkr": gross if delivered else 0,
            "profit_pkr": round(gross * rnd.uniform(0.18, 0.35)) if delivered else 0,
            "loss_pkr": round(gross * 0.15) if status in ("Cancelled", "Returned") else 0,
        })
    return pd.DataFrame(rows)


def get_schema_description(conn: sqlite3.Connection) -> str:
    """Read table names, columns, SQLite types, and row counts."""
    table_rows = conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
    ).fetchall()
    descriptions = []
    for (table_name,) in table_rows:
        quoted = '"' + table_name.replace('"', '""') + '"'
        columns = conn.execute(f"PRAGMA table_info({quoted})").fetchall()
        count = conn.execute(f"SELECT COUNT(*) FROM {quoted}").fetchone()[0]
        column_lines = [
            f"  - {row[1]} ({row[2] or 'TEXT'})" for row in columns
        ]
        descriptions.append(
            f"TABLE {table_name} — {count} rows\n" + "\n".join(column_lines)
        )
    return "\n\n".join(descriptions)


def install_dataset(conn: sqlite3.Connection, tables: dict, sources: dict) -> None:
    """Replace the dataset of this browser session."""
    if st.session_state.db_conn:
        st.session_state.db_conn.close()
    st.session_state.db_conn = conn
    st.session_state.tables = tables
    st.session_state.table_sources = sources
    st.session_state.schema_text = get_schema_description(conn)
    st.session_state.query_result = None
    st.session_state.history = []


# ---------------------------------------------------------------------
# GROQ + SAFE SQL
# ---------------------------------------------------------------------
def get_api_key() -> str:
    key = st.session_state.get("groq_key_input", "").strip()
    if key:
        return key
    key = os.getenv("GROQ_API_KEY", "").strip()
    if key:
        return key
    try:
        return str(st.secrets.get("GROQ_API_KEY", "")).strip()
    except Exception:
        return ""


def get_groq_client() -> Groq:
    key = get_api_key()
    if not key:
        raise RuntimeError(
            "Groq API key is missing. Add GROQ_API_KEY to your .env file "
            "or to Streamlit Secrets."
        )
    return Groq(api_key=key)


def llm_chat(messages: list[dict], max_tokens: int = 1500, temperature: float = 0) -> str:
    """One fast chat call. Low reasoning effort keeps gpt-oss models quick."""
    client = get_groq_client()
    model = os.getenv("GROQ_MODEL", DEFAULT_MODEL)
    kwargs = dict(
        model=model,
        messages=messages,
        temperature=temperature,
        max_completion_tokens=max_tokens,
    )
    try:
        response = client.chat.completions.create(reasoning_effort="low", **kwargs)
    except Exception as exc:
        if "reasoning" not in str(exc).lower():
            raise
        response = client.chat.completions.create(**kwargs)
    return response.choices[0].message.content or ""


def extract_sql(text: str) -> str:
    """Extract SQL from plain output or a fenced SQL block."""
    match = re.search(r"```(?:sql)?\s*(.*?)```", text, flags=re.I | re.S)
    sql = match.group(1).strip() if match else text.strip()
    sql = re.sub(r"^\s*(sql\s*:)\s*", "", sql, flags=re.I)
    return sql.strip().rstrip(";").strip()


def validate_read_only_sql(sql: str) -> str:
    """Allow exactly one SELECT/CTE query; reject mutations and commands."""
    if not sql or len(sql) > 12000:
        raise ValueError("The generated SQL is empty or too long.")
    statements = sqlglot.parse(sql, read="sqlite")
    if len(statements) != 1 or statements[0] is None:
        raise ValueError("Only one SQL statement is allowed.")
    tree = statements[0]
    allowed_roots = (exp.Select, exp.Union, exp.Intersect, exp.Except)
    if not isinstance(tree, allowed_roots):
        raise ValueError("Only SELECT queries are allowed.")
    blocked_types = tuple(
        cls for cls in (
            getattr(exp, "Insert", None), getattr(exp, "Update", None),
            getattr(exp, "Delete", None), getattr(exp, "Create", None),
            getattr(exp, "Drop", None), getattr(exp, "Alter", None),
            getattr(exp, "Command", None), getattr(exp, "Copy", None),
            getattr(exp, "Merge", None), getattr(exp, "TruncateTable", None),
        ) if cls is not None
    )
    if blocked_types and any(isinstance(node, blocked_types) for node in tree.walk()):
        raise ValueError("A write or administrative SQL operation was blocked.")
    blocked_functions = {"load_extension", "readfile", "writefile", "fts3_tokenizer"}
    for node in tree.walk():
        if isinstance(node, exp.Func):
            function_name = node.sql_name().lower()
            if function_name in blocked_functions:
                raise ValueError(f"The SQL function '{function_name}' is not allowed.")
    return tree.sql(dialect="sqlite")


def sqlite_read_only_authorizer(action, arg1, arg2, database_name, trigger_name):
    """Second security layer: SQLite itself rejects every non-read action."""
    allowed = {
        sqlite3.SQLITE_SELECT,
        sqlite3.SQLITE_READ,
        sqlite3.SQLITE_FUNCTION,
        getattr(sqlite3, "SQLITE_RECURSIVE", -1),
    }
    # SQLite reports a function name in arg2 for SQLITE_FUNCTION.
    if action == sqlite3.SQLITE_FUNCTION:
        function_name = str(arg2 or arg1 or "").lower()
        if function_name in {"load_extension", "readfile", "writefile", "fts3_tokenizer"}:
            return sqlite3.SQLITE_DENY
    return sqlite3.SQLITE_OK if action in allowed else sqlite3.SQLITE_DENY


def generate_sql(question: str, schema_text: str) -> str:
    content = llm_chat(
        [
            {
                "role": "system",
                "content": (
                    "You are AskData, an expert SQLite analytics assistant. "
                    "Generate exactly one valid SQLite SELECT query for the user's question. "
                    "Use only the tables and columns in the supplied schema. "
                    "Never invent columns. Never write INSERT, UPDATE, DELETE, DROP, ALTER, "
                    "CREATE, PRAGMA, ATTACH, DETACH, or multiple statements. "
                    "Do not use SELECT * unless the user explicitly asks for all columns. "
                    "Use clear aliases. For top-N questions use ORDER BY and LIMIT. "
                    "Return SQL only, without markdown fences or explanations."
                ),
            },
            {
                "role": "user",
                "content": f"DATABASE SCHEMA:\n{schema_text}\n\nQUESTION:\n{question}",
            },
        ],
        max_tokens=1500,
    )
    return validate_read_only_sql(extract_sql(content))


def execute_sql(conn: sqlite3.Connection, sql: str) -> tuple[pd.DataFrame, float]:
    """Execute SQL with a SQLite authorizer, query timeout and result cap."""
    safe_sql = validate_read_only_sql(sql)
    started = time.perf_counter()
    conn.set_authorizer(sqlite_read_only_authorizer)
    conn.set_progress_handler(lambda: 1 if time.perf_counter() - started > 8 else 0, 10000)
    try:
        # The outer limit caps output size without changing the user's aggregation.
        wrapped = f"SELECT * FROM ({safe_sql}) AS askdata_limited_result LIMIT 1000"
        frame = pd.read_sql_query(wrapped, conn)
    finally:
        conn.set_progress_handler(None, 0)
        conn.set_authorizer(None)
    return frame, time.perf_counter() - started


def explain_results(question: str, df: pd.DataFrame) -> str:
    """Ask Groq for a concise explanation using only the returned result rows."""
    if df.empty:
        return "No rows matched this question. Try changing the date range or wording."
    sample = df.head(15).to_csv(index=False)
    text = llm_chat(
        [
            {
                "role": "system",
                "content": (
                    "Explain the SQL result in simple, concise business language. "
                    "Use only the supplied rows and columns. Do not invent causes, trends, "
                    "comparisons, or facts that are not present. Mention if the result is limited."
                ),
            },
            {
                "role": "user",
                "content": (
                    f"Question: {question}\nReturned row count: {len(df)}\n"
                    f"Result preview (CSV):\n{sample}\n\nSummarize in 2-4 sentences."
                ),
            },
        ],
        max_tokens=900,
        temperature=0.2,
    )
    return text.strip()


def answer_question(question: str) -> dict[str, Any]:
    if not st.session_state.db_conn or not st.session_state.schema_text:
        raise RuntimeError("Upload your CSV or Excel data first.")
    sql = generate_sql(question, st.session_state.schema_text)
    df, elapsed = execute_sql(st.session_state.db_conn, sql)
    try:
        explanation = explain_results(question, df)
    except Exception as exc:
        explanation = f"Results are ready. AI explanation was unavailable: {exc}"
    return {"sql": sql, "df": df, "seconds": elapsed, "explanation": explanation}


# ---------------------------------------------------------------------
# VISUAL HELPERS
# ---------------------------------------------------------------------
def numeric_columns(df: pd.DataFrame) -> list[str]:
    return [c for c in df.columns if pd.api.types.is_numeric_dtype(df[c])]


def format_number(value: Any) -> str:
    try:
        n = float(value)
        if abs(n) >= 1_000_000:
            return f"{n / 1_000_000:.2f}M"
        if abs(n) >= 1000:
            return f"{n / 1000:.1f}K"
        return f"{n:,.2f}" if not n.is_integer() else f"{n:,.0f}"
    except (TypeError, ValueError):
        return str(value)


def create_chart(df: pd.DataFrame):
    nums = numeric_columns(df)
    if df.empty or len(df.columns) < 2 or not nums:
        return None
    labels = [c for c in df.columns if c not in nums]
    x_col = labels[0] if labels else df.columns[0]
    y_col = nums[0] if nums[0] != x_col else (nums[1] if len(nums) > 1 else None)
    if y_col is None:
        return None
    view = df.head(35).copy()
    is_date = bool(re.search(r"date|month|year|week|day", x_col, re.I))
    if is_date:
        fig = px.line(view, x=x_col, y=y_col, markers=True)
        fig.update_traces(line=dict(color=PURPLE, width=3), marker=dict(color=PURPLE, size=7))
    else:
        fig = px.bar(view, x=x_col, y=y_col)
        fig.update_traces(marker_color=PURPLE, marker_line_width=0)
    fig.update_layout(
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="DM Sans", color=INK, size=11),
        margin=dict(l=8, r=8, t=12, b=8), height=300,
        xaxis_title=None, yaxis_title=None, showlegend=False,
    )
    fig.update_yaxes(gridcolor="#EEEEF5", zeroline=False)
    fig.update_xaxes(showgrid=False)
    return fig


def render_kpi(label: str, value: str, note: str, icon: str):
    st.markdown(
        f'<div class="kpi"><div style="display:flex;justify-content:space-between">'
        f'<div class="kpi-label">{label}</div><b style="color:{PURPLE}">{icon}</b></div>'
        f'<div class="kpi-value">{value}</div><div class="kpi-note">{note}</div></div>',
        unsafe_allow_html=True,
    )


# ---------------------------------------------------------------------
# ASKDATA — REVENUE ANALYTICS WORKSPACE
# ---------------------------------------------------------------------
st.markdown(
    """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700;800&family=Manrope:wght@400;500;600;700;800&display=swap');
    html, body, [class*="css"], .stApp {font-family:'DM Sans',sans-serif;color:#302B3A;}
    .stApp {background:#F7F6FC;}
    #MainMenu,footer {visibility:hidden;}
    header[data-testid="stHeader"] {background:transparent;}
    .block-container {max-width:1600px;padding:1.15rem 2rem 2.2rem;}
    section[data-testid="stSidebar"] {background:#F0EFF8;border-right:1px solid #E5E2F0;}
    section[data-testid="stSidebar"] > div {padding:.95rem .85rem;}
    .brand {display:flex;align-items:center;gap:10px;padding:.35rem .2rem 1rem;}
    .logo {width:38px;height:38px;border-radius:12px;display:flex;align-items:center;justify-content:center;
        color:#fff;font-size:20px;font-weight:800;background:linear-gradient(135deg,#9A87FF,#624CE6);}
    .brand-name {font-family:Manrope,sans-serif;font-weight:800;font-size:1.18rem;color:#29263A;line-height:1.1;}
    .brand-sub {font-size:.64rem;color:#9290A4;margin-top:4px;}
    .eyebrow {color:#7662E8;font-size:.64rem;font-weight:800;letter-spacing:1.5px;text-transform:uppercase;}
    .page-title {font-family:Manrope,sans-serif;font-size:1.85rem;font-weight:800;letter-spacing:-.8px;color:#29263A;margin:.2rem 0;}
    .page-sub {font-size:.77rem;color:#858398;line-height:1.5;}
    .panel-title {font-family:Manrope,sans-serif;font-size:.98rem;font-weight:800;color:#302D40;}
    .panel-sub {font-size:.68rem;color:#9290A4;margin-top:3px;line-height:1.45;}
    .kpi {background:#fff;border:1px solid #EAE8F2;border-radius:13px;padding:.85rem .9rem;min-height:100px;box-shadow:0 5px 18px rgba(47,40,80,.035);}
    .kpi-label {font-size:.65rem;font-weight:700;color:#858398;letter-spacing:.2px;}
    .kpi-value {font-family:Manrope,sans-serif;font-size:1.38rem;font-weight:800;color:#29263A;margin-top:.38rem;}
    .kpi-note {font-size:.62rem;color:#9290A4;margin-top:3px;}
    .soft-card {background:#fff;border:1px solid #EAE8F2;border-radius:14px;padding:1rem;box-shadow:0 5px 18px rgba(47,40,80,.025);}
    .insight-card {background:linear-gradient(135deg,#F0EDFF,#E8E4FF);border:1px solid #DDD7FF;border-radius:14px;padding:1rem;}
    .insight-heading {font-family:Manrope,sans-serif;font-size:.92rem;font-weight:800;color:#38315F;}
    .insight-copy {font-size:.72rem;color:#625C83;line-height:1.55;}
    .stButton>button[kind="primary"] {background:linear-gradient(135deg,#8C7AFF,#624CE6)!important;color:white!important;border:0!important;border-radius:9px!important;font-weight:700!important;}
    .stButton>button {border-radius:9px!important;border-color:#E4E1EF!important;font-size:.78rem!important;}
    .stButton>button[kind="primary"] p {color:white!important;}
    div[data-testid="stVerticalBlockBorderWrapper"] {background:#fff;border:1px solid #EAE8F2;border-radius:14px;box-shadow:0 5px 18px rgba(47,40,80,.025);}
    div[data-testid="stDataFrame"] {border:1px solid #EAE8F2;border-radius:10px;overflow:hidden;}
    div[data-testid="stFileUploader"] section {background:#FBFAFF;border:1px dashed #CFC8FF;border-radius:10px;padding:.45rem;}
    .stDownloadButton button {border-radius:9px;border:1px solid #E4E1EF;background:white;color:#6250D8;}
    .foot {border-top:1px solid #EAE8F2;margin-top:1.7rem;padding-top:.75rem;text-align:center;color:#A09DAF;font-size:.62rem;}
    @media(max-width:850px){.block-container{padding:.8rem 1rem 1.5rem}.page-title{font-size:1.5rem}}
    </style>
    <style>
    /* Sidebar lists (history, quick questions): left-aligned, full width */
    .st-key-hist_box button, .st-key-quick_box button {justify-content:flex-start;text-align:left;width:100%;font-weight:500;}
    .side-head {font-family:Manrope,sans-serif;font-size:.8rem;font-weight:800;color:#302D40;margin:1rem 0 .35rem;}
    .side-empty {font-size:.7rem;color:#9290A4;line-height:1.45;}
    .tbl-row {display:flex;justify-content:space-between;gap:8px;font-size:.74rem;padding:.28rem 0;border-bottom:1px solid #E5E2F0;}
    .tbl-row span:last-child {color:#9290A4;white-space:nowrap;}
    </style>
    """,
    unsafe_allow_html=True,
)

QUICK_QUESTIONS = [
    "Show total revenue by month",
    "Top 5 products by revenue",
    "Which city earns the most revenue?",
    "Count orders by status",
]


def queue_question(question: str) -> None:
    st.session_state.pending_question = question


def run_question(question: str) -> None:
    """Run one question and store the result (or a clear error) in session state."""
    try:
        result = answer_question(question)
        st.session_state.query_result = {"question": question, **result}
        others = [q for q in st.session_state.history if q != question]
        st.session_state.history = ([question] + others)[:10]
    except Exception as exc:
        st.session_state.query_result = {"question": question, "error": str(exc)}


def import_sidebar_files(files, button_key="sidebar_load"):
    if files and st.button("Load data", key=button_key, type="primary", width="stretch"):
        try:
            conn, tables, sources = build_database(files)
            install_dataset(conn, tables, sources)
            st.success(f"Loaded {len(tables)} table(s).")
            st.rerun()
        except Exception as exc:
            st.error(f"Upload failed: {exc}")


def find_column(columns, patterns):
    for pattern in patterns:
        for col in columns:
            if re.search(pattern, str(col), re.I):
                return col
    return None


def get_workspace_frame():
    if not st.session_state.tables:
        return None, None
    name = list(st.session_state.tables.keys())[0]
    return name, st.session_state.tables[name]


def money_label(value, currency=False):
    try:
        number = float(value)
        prefix = "Rs " if currency else ""
        if abs(number) >= 1_000_000:
            return f"{prefix}{number/1_000_000:,.2f}M"
        if abs(number) >= 1000:
            return f"{prefix}{number/1000:,.1f}K"
        return f"{prefix}{number:,.0f}"
    except Exception:
        return "—"


def get_business_columns(frame):
    cols = list(frame.columns)
    nums = numeric_columns(frame)
    revenue = find_column(nums, [r"revenue", r"sales", r"amount", r"total.?price", r"total.?sales", r"earning", r"income"])
    profit = find_column(nums, [r"profit", r"net.?income", r"margin"])
    loss = find_column(nums, [r"loss", r"refund", r"damage", r"cost"])
    date_col = find_column(cols, [r"date", r"month", r"created", r"order.?time", r"timestamp"])
    product = find_column(cols, [r"product", r"item", r"service"])
    category = find_column(cols, [r"category", r"type", r"segment"])
    region = find_column(cols, [r"city", r"region", r"country", r"location", r"state"])
    status = find_column(cols, [r"status", r"payment.?status", r"order.?status"])
    return {"revenue": revenue, "profit": profit, "loss": loss, "date": date_col,
            "product": product, "category": category, "region": region, "status": status}


def metric_total(frame, col):
    if not col:
        return None
    series = pd.to_numeric(frame[col], errors="coerce")
    return float(series.sum()) if series.notna().any() else None


def chart_theme(fig, height=280):
    fig.update_layout(
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="DM Sans", color="#6F6C80", size=10),
        margin=dict(l=8, r=8, t=16, b=8), height=height,
        legend=dict(orientation="h", y=1.12, x=0),
    )
    fig.update_yaxes(gridcolor="#EFEDF5", zeroline=False)
    fig.update_xaxes(showgrid=False)
    return fig


def show_kpi(col, label, value, note, icon, currency=False):
    with col:
        render_kpi(label, money_label(value, currency) if value is not None else "Not detected",
                   note, icon)


def render_result_panel():
    result = st.session_state.query_result
    if not result:
        return
    if result.get("error"):
        st.error(result["error"])
        return
    frame = result["df"]
    st.markdown("#### Analysis result")
    st.markdown(f"**{result.get('question', 'Your question')}**")
    st.markdown(result.get("explanation", ""))
    c1, c2, c3 = st.columns(3)
    with c1:
        render_kpi("ROWS RETURNED", f"{len(frame):,}", "Records in this answer", "▤")
    with c2:
        render_kpi("COLUMNS", str(len(frame.columns)), "Fields returned", "▦")
    with c3:
        render_kpi("QUERY TIME", f'{result.get("seconds", 0):.2f}s', "SQL execution time", "◷")
    chart = create_chart(frame)
    if chart is not None:
        st.plotly_chart(chart, width="stretch", config={"displayModeBar": False})
    with st.expander("View SQL"):
        st.code(result["sql"], language="sql")
    st.dataframe(frame, width="stretch", hide_index=True)
    st.download_button("Download result CSV", frame.to_csv(index=False).encode("utf-8-sig"),
                       "askdata_analysis.csv", "text/csv")


# ---------------------------------------------------------------------
# SIDEBAR — upload, history, loaded data, quick questions
# ---------------------------------------------------------------------
has_data = bool(st.session_state.tables)

with st.sidebar:
    st.markdown(
        '<div class="brand"><div class="logo">✦</div><div><div class="brand-name">AskData</div>'
        '<div class="brand-sub">AI Revenue Intelligence</div></div></div>',
        unsafe_allow_html=True,
    )
    with st.expander("＋  Upload your data", expanded=not has_data):
        st.caption("CSV / Excel · XLSX · XLS")
        sidebar_files = st.file_uploader(
            "Choose files", type=["csv", "xlsx", "xls"], accept_multiple_files=True,
            key="compact_sidebar_uploader", label_visibility="collapsed",
        )
        import_sidebar_files(sidebar_files)
        if st.button("Try sample data", key="load_sample", width="stretch"):
            frame = normalize_dataframe(make_sample_frame())
            conn, tables, sources = build_database_from_frames(
                [("sample_sales", "Sample data (fictional)", frame)]
            )
            install_dataset(conn, tables, sources)
            st.rerun()
        if has_data:
            st.caption(f"✓ {len(st.session_state.tables)} table(s) loaded")

    # History
    st.markdown('<div class="side-head">History</div>', unsafe_allow_html=True)
    with st.container(key="hist_box"):
        if st.session_state.history:
            for i, past in enumerate(st.session_state.history[:8]):
                label = past if len(past) <= 32 else past[:32] + "..."
                st.button(label, key=f"hist_{i}", help=past, on_click=queue_question,
                          args=(past,), disabled=not has_data)
        else:
            st.markdown('<div class="side-empty">Your questions will appear here.</div>',
                        unsafe_allow_html=True)

    # Loaded data
    st.markdown('<div class="side-head">Your data</div>', unsafe_allow_html=True)
    if has_data:
        for name, table in st.session_state.tables.items():
            st.markdown(
                f'<div class="tbl-row"><span>{name}</span><span>{len(table):,} rows</span></div>',
                unsafe_allow_html=True,
            )
        total_rows = sum(len(t) for t in st.session_state.tables.values())
        st.caption(f"{total_rows:,} rows in {len(st.session_state.tables)} table(s)")
    else:
        st.markdown('<div class="side-empty">No dataset loaded yet.</div>', unsafe_allow_html=True)

    # Quick questions
    st.markdown('<div class="side-head">Quick questions</div>', unsafe_allow_html=True)
    with st.container(key="quick_box"):
        for i, quick in enumerate(QUICK_QUESTIONS):
            st.button(quick, key=f"quick_{i}", on_click=queue_question, args=(quick,),
                      disabled=not has_data)

    # Clear data
    st.markdown("---")
    if st.button("Clear uploaded data", key="clear_data", width="stretch", disabled=not has_data):
        if st.session_state.db_conn:
            st.session_state.db_conn.close()
        st.session_state.db_conn = None
        st.session_state.tables = {}
        st.session_state.table_sources = {}
        st.session_state.schema_text = ""
        st.session_state.query_result = None
        st.session_state.history = []
        st.rerun()

# ---------------------------------------------------------------------
# MAIN PAGE — header
# ---------------------------------------------------------------------
head_left, head_right = st.columns([4, 1])
with head_left:
    st.markdown('<div class="eyebrow">ASKDATA  /  ANALYTICS WORKSPACE</div>', unsafe_allow_html=True)
    st.markdown('<div class="page-title">Revenue Analytics</div>', unsafe_allow_html=True)
    st.markdown('<div class="page-sub">Understand your business performance with answers grounded in your uploaded data.</div>', unsafe_allow_html=True)
with head_right:
    st.write("")
    if has_data:
        st.markdown(f'<div class="page-sub" style="text-align:right">● {len(st.session_state.tables)} dataset table(s) active</div>', unsafe_allow_html=True)

frame_name, frame = get_workspace_frame()
cols = get_business_columns(frame) if frame is not None else {}

# ---------------------------------------------------------------------
# DASHBOARD — LIVE METRICS FROM USER DATA
# ---------------------------------------------------------------------
if frame is None:
    st.info("Upload a CSV or Excel file using the upload section in the left sidebar, or click Try sample data. The dashboard will calculate metrics from your own data.")
    st.markdown("### What you will see after upload")
    a, b, c, d = st.columns(4)
    with a:
        render_kpi("TOTAL REVENUE", "—", "Calculated from your revenue/sales column", "↗")
    with b:
        render_kpi("NET PROFIT", "—", "Calculated when profit data exists", "＋")
    with c:
        render_kpi("TOTAL LOSS", "—", "Calculated when loss/cost data exists", "↓")
    with d:
        render_kpi("ORDERS / RECORDS", "—", "Based on uploaded rows", "▤")
else:
    revenue = metric_total(frame, cols["revenue"])
    profit = metric_total(frame, cols["profit"])
    loss = metric_total(frame, cols["loss"])
    currency = bool(cols["revenue"] and re.search(r"pkr|rs|rupee", cols["revenue"], re.I))
    orders_col = find_column(frame.columns, [r"order.?id", r"transaction.?id", r"invoice.?id"])
    records = frame[orders_col].nunique() if orders_col else len(frame)
    k1, k2, k3, k4 = st.columns(4, gap="small")
    show_kpi(k1, "TOTAL REVENUE", revenue, f"From {cols['revenue']}" if cols["revenue"] else "Revenue column not found", "↗", currency)
    show_kpi(k2, "NET PROFIT", profit, f"From {cols['profit']}" if cols["profit"] else "Profit column not found", "＋", currency)
    show_kpi(k3, "TOTAL LOSS", loss, f"From {cols['loss']}" if cols["loss"] else "Loss column not found", "↓", currency)
    with k4:
        render_kpi("ORDERS / RECORDS", f"{records:,}", "Unique orders" if orders_col else "Uploaded records", "▤")
    st.write("")
    left, right = st.columns([1.65, 1], gap="medium")
    with left:
        with st.container(border=True):
            st.markdown('<div class="panel-title">Revenue breakdown</div>', unsafe_allow_html=True)
            st.markdown('<div class="panel-sub">Revenue over time, calculated from your uploaded dataset.</div>', unsafe_allow_html=True)
            if cols["date"] and cols["revenue"]:
                temp = frame[[cols["date"], cols["revenue"]]].copy()
                temp[cols["date"]] = pd.to_datetime(temp[cols["date"]], errors="coerce")
                temp[cols["revenue"]] = pd.to_numeric(temp[cols["revenue"]], errors="coerce")
                temp = temp.dropna()
                if not temp.empty:
                    temp["Period"] = temp[cols["date"]].dt.to_period("M").astype(str)
                    grouped = temp.groupby("Period", as_index=False)[cols["revenue"]].sum()
                    fig = px.area(grouped, x="Period", y=cols["revenue"])
                    fig.update_traces(line_color="#6F61E8", fillcolor="rgba(111,97,232,.15)")
                    st.plotly_chart(chart_theme(fig, 300), width="stretch", config={"displayModeBar": False})
                else:
                    st.info("Date values could not be interpreted. Ask a question to analyze another field.")
            elif cols["revenue"] and cols["category"]:
                grouped = frame.groupby(cols["category"], dropna=False)[cols["revenue"]].sum().reset_index().sort_values(cols["revenue"], ascending=False).head(12)
                fig = px.bar(grouped, x=cols["category"], y=cols["revenue"])
                fig.update_traces(marker_color="#7868E9")
                st.plotly_chart(chart_theme(fig, 300), width="stretch", config={"displayModeBar": False})
            elif cols["revenue"]:
                st.metric("Total revenue", money_label(revenue, currency))
                st.caption("Add a date or category column to see a breakdown chart.")
            else:
                st.warning("A revenue/sales column was not detected. AskData will not invent revenue values.")
    with right:
        st.markdown(
            '<div class="insight-card"><div class="insight-heading">✦ AI revenue insights</div>'
            '<div class="insight-copy">Insights are generated from your actual uploaded data — no demo figures.</div></div>',
            unsafe_allow_html=True,
        )
        if cols["revenue"]:
            st.markdown(f"- Revenue total: **{money_label(revenue, currency)}**.")
        else:
            st.markdown("- Revenue metric is unavailable until a revenue/sales column is present.")
        if cols["profit"]:
            st.markdown(f"- Profit total: **{money_label(profit, currency)}**.")
        if cols["loss"]:
            st.markdown(f"- Loss/cost total: **{money_label(loss, currency)}**.")
        if cols["date"]:
            st.markdown(f"- Time field detected: **{cols['date']}**.")
        if cols["region"]:
            st.markdown(f"- Region field detected: **{cols['region']}**.")
        st.caption("For deeper explanations, use the Ask your data box below.")
    st.write("")
    bottom1, bottom2 = st.columns([1.25, 1], gap="medium")
    with bottom1:
        with st.container(border=True):
            st.markdown('<div class="panel-title">Top revenue sources</div>', unsafe_allow_html=True)
            source_col = cols["product"] or cols["category"] or cols["region"]
            if source_col and cols["revenue"]:
                top = frame.groupby(source_col, dropna=False)[cols["revenue"]].sum().reset_index().sort_values(cols["revenue"], ascending=False).head(8)
                top.columns = ["Source", "Revenue"]
                st.dataframe(top, width="stretch", hide_index=True)
            else:
                st.caption("Upload data with product, category, city or region and revenue columns to populate this table.")
    with bottom2:
        with st.container(border=True):
            st.markdown('<div class="panel-title">Revenue by region</div>', unsafe_allow_html=True)
            if cols["region"] and cols["revenue"]:
                region_data = frame.groupby(cols["region"], dropna=False)[cols["revenue"]].sum().reset_index().sort_values(cols["revenue"], ascending=False).head(7)
                fig = px.pie(region_data, names=cols["region"], values=cols["revenue"], hole=.62)
                st.plotly_chart(chart_theme(fig, 235), width="stretch", config={"displayModeBar": False})
            else:
                st.caption("A city / region column and a revenue column are needed for this chart.")

st.write("")
with st.container(border=True):
    st.markdown('<div class="panel-title">Ask your data</div>', unsafe_allow_html=True)
    st.markdown('<div class="panel-sub">Ask a question in plain English. AskData generates read-only SQL and explains the result.</div>', unsafe_allow_html=True)
    with st.form("business_question_form", clear_on_submit=True):
        question = st.text_input(
            "Question",
            placeholder="e.g. How much revenue did we earn each month, and what was the total loss?",
            label_visibility="collapsed",
            disabled=not has_data,
        )
        submitted = st.form_submit_button(
            "✦  Run analysis", type="primary", width="stretch",
            disabled=not has_data or not bool(get_api_key()),
        )
    if not has_data:
        st.caption("Upload your data from the left sidebar to begin.")
    elif not get_api_key():
        st.warning("AI analysis needs a Groq key. Add GROQ_API_KEY to your .env file or Streamlit Secrets.")

    # A question can come from the form, the history list or the quick questions.
    to_run = ""
    if submitted and question.strip():
        to_run = question.strip()
    elif st.session_state.pending_question:
        to_run = st.session_state.pending_question
    st.session_state.pending_question = ""
    if to_run and has_data and get_api_key():
        with st.spinner("Analyzing your business data..."):
            run_question(to_run)
        st.rerun()

render_result_panel()

st.markdown('<div class="foot">ASKDATA · REVENUE INTELLIGENCE · GROQ + SQLITE + STREAMLIT</div>', unsafe_allow_html=True)