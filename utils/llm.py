from __future__ import annotations

import os

import streamlit as st
from dotenv import load_dotenv


load_dotenv(override=False)


@st.cache_resource
def get_groq_client():
    api_key = os.getenv("GROQ_API_KEY")
    if not api_key:
        try:
            api_key = st.secrets["GROQ_API_KEY"]
        except Exception:
            return None
    try:
        from groq import Groq
        return Groq(api_key=api_key)
    except Exception:
        return None


def _fallback_insights(analysis: dict) -> str:
    kpis = analysis["kpis"]
    parts = [
        "## Executive summary",
        f"The analysis covers {analysis['quality']['rows']:,} records across "
        f"{analysis['quality']['columns']} columns.",
    ]
    if kpis["revenue"] is not None:
        parts.append(f"Observed revenue totals {kpis['revenue']:,.2f}.")
    if kpis["expenses"] is not None:
        parts.append(f"Observed expenses total {kpis['expenses']:,.2f}.")
    if kpis["profit"] is not None:
        status = "positive" if kpis["profit"] >= 0 else "negative"
        parts.append(f"Estimated profit is {status} at {kpis['profit']:,.2f}.")

    findings = []
    for dimension, values in analysis.get("breakdowns", {}).items():
        if values:
            leader = values[0]
            findings.append(
                f"- {leader['name']} is the highest {dimension} by the selected measure "
                f"({leader['value']:,.2f})."
            )
    trend = analysis.get("trend", [])
    if len(trend) >= 2:
        first, latest = trend[0], trend[-1]
        change = latest["value"] - first["value"]
        direction = "increased" if change >= 0 else "decreased"
        findings.append(
            f"- The measured monthly total {direction} by {abs(change):,.2f} "
            f"from {first['period']} to {latest['period']}."
        )
    if not findings:
        findings.append("- The dataset has no recognized time, product, category, or region breakdown.")

    parts.extend(["", "## Key findings", *findings])
    if kpis["revenue"] is not None or kpis["profit"] is not None:
        parts.extend([
            "",
            "## Positive indicators",
            "- Business metrics are available for monitoring and comparison.",
        ])
    else:
        parts.extend([
            "",
            "## Positive indicators",
            "- The dataset has been structured for further operational analysis.",
        ])

    quality = analysis["quality"]
    risks = []
    if quality.get("missing", 0):
        risks.append(f"- {quality['missing']:,} missing values may affect some calculations.")
    if quality.get("duplicates", 0):
        risks.append(f"- {quality['duplicates']:,} duplicate records remain in the analyzed dataset.")
    if not risks:
        risks.append("- No missing values or exact duplicate rows were detected.")
    risks.append("- Correlation is not evidence of causation.")
    parts.extend(["", "## Potential risks", *risks])

    recommendations = ["- Validate the leading categories against the original business context."]
    if len(trend) >= 2:
        recommendations.append("- Compare the latest period with prior seasonal periods before changing plans.")
    recommendations.extend([
        "- Review data quality and definitions before using these figures for financial reporting.",
        "- Track the same measures over time to evaluate whether changes improve outcomes.",
    ])
    parts.extend(["", "## Recommendations", *recommendations])
    return "\n".join(parts)


def generate_insights(analysis: dict) -> str:
    fallback = _fallback_insights(analysis)
    client = get_groq_client()
    if client is None:
        return fallback
    minimized = {
        "quality": analysis["quality"],
        "columns": analysis["columns"],
        "kpis": analysis["kpis"],
        "summary_stats": analysis["summary_stats"],
        "breakdowns": analysis.get("breakdowns", {}),
        "trend": analysis.get("trend", []),
    }
    try:
        response = client.chat.completions.create(
            model="llama-3.3-70b-versatile",
            temperature=0.2,
            messages=[
                {
                    "role": "system",
                    "content": (
                        "You are a business analyst. Use only the provided computed results. "
                        "Distinguish observations, possible explanations, and recommendations. "
                        "Do not invent financial values or claim causation."
                    ),
                },
                {
                    "role": "user",
                    "content": (
                        "Create an executive summary, key findings, positive indicators, "
                        "negative indicators, risks, opportunities, and recommendations from "
                        f"this minimized analysis: {minimized}"
                    ),
                },
            ],
        )
        return response.choices[0].message.content or fallback
    except Exception:
        return fallback


def chat_answer(question: str, df, analysis: dict) -> str:
    client = get_groq_client()
    if client is None:
        numeric = analysis["summary_stats"]
        return (
            f"I can answer from the computed data. The dataset has "
            f"{analysis['quality']['rows']:,} records. Numeric summary: {numeric}. "
            "Configure GROQ_API_KEY for a conversational natural-language response."
        )
    preview = df.head(20).to_json(orient="records", date_format="iso")
    try:
        response = client.chat.completions.create(
            model="llama-3.3-70b-versatile",
            temperature=0.1,
            messages=[
                {
                    "role": "system",
                    "content": (
                        "Answer questions only with the computed analysis and a small data preview. "
                        "Explain calculations and never claim causation. Do not invent values."
                    ),
                },
                {
                    "role": "user",
                    "content": f"Analysis: {analysis}\nSmall preview: {preview}\nQuestion: {question}",
                },
            ],
        )
        return response.choices[0].message.content or "I could not generate a response."
    except Exception:
        return "The AI service request failed. Please verify the API configuration and try again."
