# Business Intelligence

Business Intelligence is a privacy-first, AI-powered analytics application built with Streamlit.

## Features

- CSV, Excel, PDF, Word, JSON, and text upload
- Temporary data cleaning and exploratory analysis
- Interactive KPIs and charts
- Groq-powered insights and chat with a deterministic fallback
- Explainable linear forecasting
- PDF, Excel, CSV, PowerPoint, Word, and JSON exports
- No permanent dataset storage

## Run locally

```powershell
py -3 -m pip install -r requirements.txt
py -3 -m streamlit run streamlit_app.py
```

Optional Groq configuration:

```powershell
$env:GROQ_API_KEY="your_key"
```

Or add it to `.streamlit/secrets.toml`:

```toml
GROQ_API_KEY = "your_key"
```

## Privacy

Uploaded data and generated analysis remain in temporary Streamlit session state only. The app does not write dataset files or extracted records to a database. API prompts are minimized to calculated metrics and a small chat preview.
