from __future__ import annotations

import re

import streamlit as st


CHART_COLORS = [
    "#3B82F6",
    "#06B6D4",
    "#8B5CF6",
    "#10B981",
    "#F59E0B",
    "#EC4899",
    "#A78BFA",
]


def render_gauge(title: str, value: float, description: str, color: str) -> None:
    bounded_value = max(0.0, min(100.0, float(value)))
    st.echarts_chart(
        {
            "series": [{
                "type": "gauge",
                "startAngle": 90,
                "endAngle": -270,
                "min": 0,
                "max": 100,
                "pointer": {"show": False},
                "progress": {
                    "show": True,
                    "roundCap": True,
                    "width": 9,
                    "itemStyle": {"color": color},
                },
                "axisLine": {
                    "roundCap": True,
                    "lineStyle": {"width": 9, "color": [[1, "#263650"]]},
                },
                "axisTick": {"show": False},
                "splitLine": {"show": False},
                "axisLabel": {"show": False},
                "detail": {
                    "valueAnimation": True,
                    "formatter": "{value}%",
                    "color": "#F8FAFC",
                    "fontSize": 19,
                    "fontWeight": 700,
                    "offsetCenter": [0, "0%"],
                },
                "data": [{"value": round(bounded_value, 1), "name": title}],
            }],
        },
        alt=f"{title}: {bounded_value:.1f} percent. {description}",
        height=142,
    )
    st.caption(description)


def parse_insight_sections(markdown: str) -> dict[str, str]:
    sections: dict[str, list[str]] = {}
    current = "Business insights"
    sections[current] = []
    for line in markdown.splitlines():
        heading = re.match(r"^#{1,3}\s+(.+)$", line.strip())
        if heading:
            current = heading.group(1).strip()
            sections.setdefault(current, [])
        elif line.strip():
            sections[current].append(line.strip())
    return {title: "\n".join(lines) for title, lines in sections.items() if lines}
