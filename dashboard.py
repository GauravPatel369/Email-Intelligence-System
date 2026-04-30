"""
dashboard.py – Streamlit real-time dashboard for Email Intelligence System.

Run with:  streamlit run dashboard.py
"""

from __future__ import annotations

import json
import time

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

import config
import database as db

# ── Page config ───────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="Email Intelligence",
    page_icon="envelope",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── Styling ───────────────────────────────────────────────────────────────────
st.markdown("""
<style>
  [data-testid="stAppViewContainer"] { background: #0f0f1a; }
  [data-testid="stSidebar"]          { background: #16162a; }
  .kpi-card {
    background: linear-gradient(135deg, #1e1e35 0%, #252540 100%);
    border: 1px solid #2d2d55;
    border-radius: 12px;
    padding: 20px 24px;
    text-align: center;
  }
  .kpi-value { font-size: 2.6rem; font-weight: 700; color: #a78bfa; line-height:1; }
  .kpi-label { font-size: 0.85rem; color: #888; margin-top: 4px; }
  .priority-Critical { color: #f87171; font-weight: 700; }
  .priority-High     { color: #fb923c; font-weight: 600; }
  .priority-Medium   { color: #facc15; }
  .priority-Low      { color: #4ade80; }
  .email-card {
    background: #1a1a30;
    border-left: 3px solid #a78bfa;
    border-radius: 8px;
    padding: 12px 16px;
    margin-bottom: 10px;
  }
</style>
""", unsafe_allow_html=True)

# ── Sidebar ───────────────────────────────────────────────────────────────────
with st.sidebar:
    st.image("https://img.icons8.com/fluency/96/email-open.png", width=64)
    st.title("Email Intel")
    st.markdown("---")

    st.subheader("Filters")
    cat_filter = st.selectbox("Category", ["All"] + config.CATEGORIES)
    pri_filter = st.selectbox("Priority",  ["All"] + config.PRIORITIES)
    row_limit  = st.slider("Max rows", 20, 500, 100, step=10)

    st.markdown("---")
    auto_refresh = st.toggle("Auto-refresh (30 s)", value=False)

    st.markdown("---")
    if st.button("▶ Run Pipeline Now", use_container_width=True):
        with st.spinner("Running pipeline…"):
            try:
                from pipeline import run_pipeline
                summary = run_pipeline()
                st.success(f"Done! Analysed {summary['analysed']} emails.")
            except Exception as exc:
                st.error(f"Pipeline error: {exc}")

    st.markdown("---")
    st.caption("Powered by Gmail API + LLM")


# ── Init DB ───────────────────────────────────────────────────────────────────
db.init_db()


# ── Data loading ──────────────────────────────────────────────────────────────
@st.cache_data(ttl=30)
def load_data(category, priority, limit):
    records = db.get_emails(limit=limit, category=category, priority=priority)
    rows = []
    for r in records:
        try:
            action_items = json.loads(r.action_items) if r.action_items else []
        except Exception:
            action_items = []
        rows.append({
            "ID":          r.id,
            "Subject":     r.subject or "(no subject)",
            "From":        r.sender or "",
            "Date":        r.received_at,
            "Category":    r.category or "—",
            "Priority":    r.priority or "—",
            "Sentiment":   r.sentiment or "—",
            "Summary":     r.summary or "",
            "Action Items": "; ".join(action_items),
            "Reply Needed": "Yes" if r.is_reply_needed else "No",
        })
    return pd.DataFrame(rows)


@st.cache_data(ttl=30)
def load_stats():
    return db.stats_summary()


# ── Main layout ───────────────────────────────────────────────────────────────
st.markdown("## Email Intelligence Dashboard")
st.markdown("Real-time email classification, prioritisation, and insights powered by LLMs.")

stats = load_stats()
df    = load_data(cat_filter, pri_filter, row_limit)

# ── KPI Row ───────────────────────────────────────────────────────────────────
k1, k2, k3, k4 = st.columns(4)
for col, label, value, color in [
    (k1, "Total Emails",       stats["total"],        "#a78bfa"),
    (k2, "🔴 Critical",         stats["critical"],     "#f87171"),
    (k3, "Reply Needed",     stats["reply_needed"], "#fb923c"),
    (k4, "Rows Shown",         len(df),               "#4ade80"),
]:
    col.markdown(
        f'<div class="kpi-card">'
        f'<div class="kpi-value" style="color:{color}">{value}</div>'
        f'<div class="kpi-label">{label}</div>'
        f'</div>',
        unsafe_allow_html=True,
    )

st.markdown("<br>", unsafe_allow_html=True)

# ── Charts row ────────────────────────────────────────────────────────────────
c1, c2, c3 = st.columns(3)

with c1:
    st.subheader("By Category")
    cat_data = stats.get("by_category", {})
    if cat_data:
        fig = px.pie(
            names=list(cat_data.keys()),
            values=list(cat_data.values()),
            color_discrete_sequence=px.colors.sequential.Purples_r,
            hole=0.45,
        )
        fig.update_layout(
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
            font_color="#ccc",
            margin=dict(t=10, b=10, l=10, r=10),
            showlegend=True,
            legend=dict(font=dict(color="#aaa")),
        )
        st.plotly_chart(fig, use_container_width=True)
    else:
        st.info("No data yet – run the pipeline first.")

with c2:
    st.subheader("By Priority")
    pri_data  = stats.get("by_priority", {})
    pri_order = ["Critical", "High", "Medium", "Low"]
    pri_colors = {"Critical": "#f87171", "High": "#fb923c", "Medium": "#facc15", "Low": "#4ade80"}
    if pri_data:
        ordered_keys   = [k for k in pri_order if k in pri_data]
        ordered_values = [pri_data[k] for k in ordered_keys]
        ordered_colors = [pri_colors.get(k, "#aaa") for k in ordered_keys]
        fig = go.Figure(go.Bar(
            x=ordered_keys, y=ordered_values,
            marker_color=ordered_colors,
        ))
        fig.update_layout(
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
            font_color="#ccc",
            xaxis=dict(showgrid=False),
            yaxis=dict(showgrid=False),
            margin=dict(t=10, b=10, l=10, r=10),
        )
        st.plotly_chart(fig, use_container_width=True)
    else:
        st.info("No data yet.")

with c3:
    st.subheader("Sentiment")
    sent_data   = stats.get("by_sentiment", {})
    sent_colors = {"Positive": "#4ade80", "Neutral": "#a78bfa", "Negative": "#f87171"}
    if sent_data:
        fig = px.pie(
            names=list(sent_data.keys()),
            values=list(sent_data.values()),
            color=list(sent_data.keys()),
            color_discrete_map=sent_colors,
            hole=0.45,
        )
        fig.update_layout(
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
            font_color="#ccc",
            margin=dict(t=10, b=10, l=10, r=10),
            legend=dict(font=dict(color="#aaa")),
        )
        st.plotly_chart(fig, use_container_width=True)
    else:
        st.info("No data yet.")

st.markdown("---")

# ── Email Table ───────────────────────────────────────────────────────────────
st.subheader("Email Details")

if df.empty:
    st.warning("No emails found. Run the pipeline to populate the database.")
else:
    # Colour-code priority
    def highlight_priority(val):
        colours = {
            "Critical": "background-color:#3d1515; color:#f87171",
            "High":     "background-color:#3d2510; color:#fb923c",
            "Medium":   "background-color:#3d3510; color:#facc15",
            "Low":      "background-color:#153d1a; color:#4ade80",
        }
        return colours.get(val, "")

    display_cols = ["Subject", "From", "Date", "Category", "Priority", "Sentiment", "Reply Needed"]
    styled = (
        df[display_cols]
        .style
        .map(highlight_priority, subset=["Priority"])
        .set_properties(**{"font-size": "13px"})
    )
    st.dataframe(styled, use_container_width=True, height=400)

    # ── Email detail expander ─────────────────────────────────────────────
    st.subheader("Email Deep-Dive")
    if not df.empty:
        choices = df["Subject"].tolist()
        selected = st.selectbox("Select an email", choices)
        row = df[df["Subject"] == selected].iloc[0]

        col_a, col_b = st.columns(2)
        with col_a:
            st.markdown(f"**From:** {row['From']}")
            st.markdown(f"**Date:** {row['Date']}")
            st.markdown(f"**Category:** {row['Category']}")
        with col_b:
            st.markdown(f"**Priority:** {row['Priority']}")
            st.markdown(f"**Sentiment:** {row['Sentiment']}")
            st.markdown(f"**Reply Needed:** {row['Reply Needed']}")

        st.markdown("**Summary**")
        st.info(row["Summary"])

        if row["Action Items"]:
            st.markdown("**Action Items**")
            for item in row["Action Items"].split(";"):
                if item.strip():
                    st.markdown(f"- {item.strip()}")

# ── CSV Export ────────────────────────────────────────────────────────────────
if not df.empty:
    st.markdown("---")
    csv = df.to_csv(index=False).encode("utf-8")
    st.download_button(
        label="Download as CSV",
        data=csv,
        file_name="email_intelligence_export.csv",
        mime="text/csv",
    )

# ── Auto-refresh ──────────────────────────────────────────────────────────────
if auto_refresh:
    time.sleep(30)
    st.rerun()