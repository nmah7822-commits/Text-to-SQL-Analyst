<div align="center">

# AskData

### Ask questions in plain English. Get answers from your data in seconds.

An AI-powered analytics app that turns CSV and Excel files into charts, tables and explained answers, built with Streamlit, Groq and SQLite.

[![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Streamlit](https://img.shields.io/badge/Streamlit-App-FF4B4B?logo=streamlit&logoColor=white)](https://streamlit.io/)
[![Groq](https://img.shields.io/badge/LLM-Groq-F55036)](https://groq.com/)
[![SQLite](https://img.shields.io/badge/Database-SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

[Live Demo](#live-demo) · [Features](#key-features) · [Quick Start](#quick-start) · [Security](#data-handling-and-security)

</div>

---

## Table of Contents

- [Overview](#overview)
- [Live Demo](#live-demo)
- [Product Preview](#product-preview)
- [Key Features](#key-features)
- [How It Works](#how-it-works)
- [Example Questions](#example-questions)
- [Technology Stack](#technology-stack)
- [Quick Start](#quick-start)
- [Verify Your Setup](#verify-your-setup)
- [Using the Application](#using-the-application)
- [Deploy on Streamlit Community Cloud](#deploy-on-streamlit-community-cloud)
- [Project Structure](#project-structure)
- [Data Handling and Security](#data-handling-and-security)
- [Limitations](#limitations)
- [Roadmap](#roadmap)
- [Troubleshooting](#troubleshooting)
- [Contributing](#contributing)
- [License](#license)
- [Author](#author)

---

## Overview

Business data usually lives in spreadsheets, but answering a simple question such as *"Which city earns the most revenue?"* still needs someone who knows SQL or pivot tables.

AskData removes that barrier. Upload a CSV or Excel workbook, type a question in plain English, and AskData:

1. translates the question into a read-only SQL query with an LLM,
2. checks the query for safety and runs it on a temporary in-memory database,
3. shows the answer as a table and a chart, with a short explanation written from the returned rows.

The SQL is always available through **View SQL**, so every number can be checked.

## Live Demo

> Add your deployed link here once the app is live.
>
> `https://your-app-name.streamlit.app`

## Product Preview

> Add a screenshot or a short demo GIF of the running app here.
>
> Suggested path: `assets/askdata-demo.png`
>
> ```markdown
> ![AskData dashboard](assets/askdata-demo.png)
> ```

## Key Features

### Analytics workspace

| Feature | What it does |
| --- | --- |
| **Automatic KPI dashboard** | Detects revenue, profit and loss columns and shows total revenue, net profit, total loss and order count. |
| **Revenue breakdown** | Plots revenue over time, and shows top revenue sources and revenue by region when matching columns exist. |
| **Natural-language questions** | Ask in everyday English. No SQL needed. |
| **Result explanations** | A short summary written only from the returned rows. |
| **Interactive charts** | A line or bar chart is picked automatically for the result. |
| **View SQL** | Every answer shows the exact query that produced it. |
| **CSV export** | Download any result for further analysis. |

### Data and workflow

| Feature | What it does |
| --- | --- |
| **CSV and Excel upload** | Load one or many CSV, XLSX or XLS files. Each Excel worksheet becomes its own table. |
| **Automatic schema detection** | Reads table names, columns, types and row counts. |
| **Sample data** | One click loads fictional store data, so the app can be tried without a file. |
| **History and quick questions** | Re-run recent questions or common ones from the sidebar. |

### Safety and speed

| Feature | What it does |
| --- | --- |
| **Two-layer read-only protection** | SQL is parsed and restricted to a single `SELECT`, and SQLite also blocks any non-read action. |
| **Limits** | 8-second query timeout and a 1,000-row result cap. |
| **Fast answers** | Small Groq model with low reasoning effort. |

## How It Works

```mermaid
flowchart TD
    A[Upload CSV or Excel files] --> B[Read files and worksheets]
    B --> C[Detect tables and schema]
    C --> D[Load into a session SQLite database]
    D --> E[Ask a question in plain English]
    E --> F[Groq generates SQL from the schema]
    F --> G[Validate: single read-only SELECT]
    G --> H[Run with SQLite read-only authorizer]
    H --> I[Table, chart and SQL view]
    H --> J[Short explanation from returned rows]
    I --> K[Export results as CSV]
    J --> K
```

## Example Questions

- Show total revenue by month
- Which category earns the most revenue?
- Top 5 products by revenue
- Show total sales by city
- How many orders were cancelled or returned?
- Compare average order value across payment methods

Available questions depend on the columns in your files.

## Technology Stack

| Technology | Purpose |
| --- | --- |
| **Python** | Application logic and data handling |
| **Streamlit** | Web interface |
| **Pandas** | CSV and Excel ingestion |
| **SQLite** | Temporary, session-scoped database |
| **Groq API** | SQL generation and result explanations |
| **SQLGlot** | SQL parsing and validation |
| **Plotly** | Interactive charts |
| **python-dotenv** | Local environment variables |

## Quick Start

### 1. Clone the repository

```bash
git clone https://github.com/YOUR-USERNAME/askdata.git
cd askdata
```

### 2. Create and activate a virtual environment

**Windows (PowerShell)**

```powershell
python -m venv venv
venv\Scripts\Activate.ps1
```

**macOS / Linux**

```bash
python3 -m venv venv
source venv/bin/activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Add your Groq API key

Create a `.env` file in the project root:

```env
GROQ_API_KEY=your_groq_api_key
# Optional: choose another model (default: openai/gpt-oss-20b)
# GROQ_MODEL=openai/gpt-oss-120b
```

Get a key from the [Groq Console](https://console.groq.com/).

> **Keep your key private.** Never commit `.env`. It must be listed in `.gitignore`.

### 5. Run

```bash
streamlit run app.py
```

Open the local URL shown in the terminal.

## Verify Your Setup

The repository includes `sample_data/test_sales_data.csv` (500 fictional orders). Upload it and check that the dashboard shows:

| Metric | Expected value |
| --- | --- |
| Total revenue | Rs 3.26M |
| Net profit | Rs 946.7K |
| Total loss | Rs 57.4K |
| Orders | 500 |

Then ask *"Which category earns the most revenue?"*. The answer should be **Electronics** (Rs 1,107,200).

## Using the Application

1. Open **Upload your data** in the sidebar and choose one or more files, then select **Load data**. Or select **Try sample data**.
2. Check the **Your data** list in the sidebar to see the loaded tables and row counts.
3. Read the KPI cards and charts on the main page.
4. Type a question in **Ask your data**, or pick one under **Quick questions**, then select **Run analysis**.
5. Review the explanation, chart and table. Open **View SQL** to see the query.
6. Download the result as CSV, or re-run an earlier question from **History**.

## Deploy on Streamlit Community Cloud

1. Push the repository to GitHub. Make sure `.env` is not included.
2. On [share.streamlit.io](https://share.streamlit.io) create a new app, choose the repository and set the main file to `app.py`.
3. Open **Advanced settings → Secrets** and add:

   ```toml
   GROQ_API_KEY = "your_groq_api_key"
   ```

4. Deploy, then copy the app link into the [Live Demo](#live-demo) section.

> A public app uses your Groq quota for every visitor. Share the link carefully.

## Project Structure

```text
askdata/
├── app.py                         # Streamlit application
├── requirements.txt               # Python dependencies
├── sample_data/
│   └── test_sales_data.csv        # Fictional data for testing
├── assets/                        # Screenshots (add your own)
├── .streamlit/
│   └── config.toml                # Theme settings (optional)
├── .env                           # Local API key (not committed)
├── .gitignore
├── LICENSE
└── README.md
```

## Data Handling and Security

AskData creates a temporary in-memory SQLite database for each active browser session.

- Uploaded data is not saved permanently by the app.
- Each session has its own in-memory database inside the running app process.
- Generated SQL is parsed and limited to one read-only query.
- SQLite also applies a read-only authorizer when the query runs.
- Queries stop after 8 seconds and results are capped at 1,000 rows.
- The question and the table schema are sent to Groq to generate SQL.
- A preview of the returned rows (up to 15) is also sent to Groq to write the explanation.

> **Privacy note:** do not upload confidential, personal or financial data unless you have reviewed the data-handling terms of your hosting provider and the Groq API.

These safeguards reduce risk but do not make AskData a certified secure environment.

## Limitations

- Supports CSV, XLSX and XLS files only. Direct connections to external databases are not included yet.
- Data is temporary and tied to the active session.
- Session separation is not a full multi-user account system.
- Production use needs authentication, durable per-user storage, quotas, monitoring and deployment-specific security.
- AI-generated SQL and explanations can be wrong. Check the **View SQL** output before relying on a number for business decisions.

## Roadmap

- [x] CSV and Excel upload with schema detection
- [x] Natural-language questions with read-only SQL safeguards
- [x] KPI dashboard, charts, explanations and CSV export
- [x] Sample data, history and quick questions
- [ ] User authentication and individual workspaces
- [ ] Persistent, securely isolated datasets
- [ ] More chart types and customization
- [ ] PDF and Excel report export
- [ ] Saved dashboards and reusable queries
- [ ] Additional database sources

## Troubleshooting

| Problem | What to do |
| --- | --- |
| Groq API key is missing | Check that `.env` is next to `app.py` and the variable is named `GROQ_API_KEY`. On Streamlit Cloud, add it under Secrets. Restart the app after changes. |
| Model not found (404) | Set `GROQ_MODEL` to a text model that your account can use, for example `openai/gpt-oss-20b`. |
| `ModuleNotFoundError` | Activate the virtual environment (`(venv)` should appear in the terminal), then run `pip install -r requirements.txt`. |
| A file cannot be loaded | Use a valid CSV, XLSX or XLS file with a header row and at least one non-empty column. |
| The generated query fails | Check the table and column names in **Your data**, then ask a shorter, more specific question. |
| Streamlit shows an error about `width` | Update Streamlit: `pip install -U streamlit`. |

## Contributing

Suggestions, bug reports and improvements are welcome.

1. Fork the repository.
2. Create a feature branch.
3. Make your changes and test them locally.
4. Open a pull request that describes the change.

## License

Distributed under the MIT License. See [LICENSE](LICENSE) for details.

## Author

**Mahnoor**
AI Developer | Python, LLMs, RAG, LangGraph

- GitHub: [`your-github-link`](https://github.com/nmah7822)
- LinkedIn: [`your-linkedin-link`](https://www.linkedin.com/in/mahnoor14)

---

<div align="center">

**Built with Python, Streamlit, Groq and SQLite.**

*Turn your data into answers.*

</div>