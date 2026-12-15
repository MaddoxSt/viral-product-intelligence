import json
from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo
import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parent
REPORTS = ROOT / "reports"
HISTORY = ROOT / "data" / "product_history.csv"

st.set_page_config(page_title="Viral Product Intelligence", page_icon="🛍️", layout="wide")
st.title("🛍️ Viral Product Intelligence")
st.caption("Global product discovery · USA, UK and Europe · Twice-daily research")

report_files = sorted(REPORTS.glob("report_*.json"), reverse=True) if REPORTS.exists() else []
if not report_files:
    st.info("No research reports yet. Run the GitHub Actions workflow to generate the first report.")
    st.stop()

report = json.loads(report_files[0].read_text(encoding="utf-8"))
analysis = report.get("analysis", {})
products = analysis.get("products", [])

c1, c2, c3 = st.columns(3)

c1.metric("Source items collected", report.get("source_item_count", 0))
c2.metric("Product candidates", len(products))

run_at = report.get("run_at_utc")

if run_at:
    run_time = datetime.fromisoformat(run_at.replace("Z", "+00:00"))
    nepal_time = run_time.astimezone(ZoneInfo("Asia/Kathmandu"))
    display_time = nepal_time.strftime("%Y-%m-%d %I:%M %p")
else:
    display_time = "Unknown"

c3.metric("Research run (Nepal Time)", display_time)

st.subheader("Market summary")
st.write(analysis.get("market_summary", "No summary available."))

if products:
    df = pd.DataFrame(products)
    if "opportunity_score" in df:
        df["opportunity_score"] = pd.to_numeric(df["opportunity_score"], errors="coerce")
        df = df.sort_values("opportunity_score", ascending=False)
    display_cols = [c for c in [
        "product_name", "category", "opportunity_score", "confidence",
        "competition_level", "commercial_potential"
    ] if c in df.columns]
    st.subheader("Product opportunities")
    st.dataframe(df[display_cols], use_container_width=True, hide_index=True)

    for product in df.to_dict("records"):
        with st.expander(f"{product.get('product_name', 'Unclassified product')} · {product.get('opportunity_score', 'N/A')}/100"):
            st.write(product.get("why_trending", ""))
            st.write("**Demand signals**")
            st.write(product.get("demand_signals", []))
            st.write("**Customer pain points**")
            st.write(product.get("customer_pain_points", []))
            st.write("**Next validation steps**")
            st.write(product.get("next_validation_steps", []))
            indices = product.get("evidence_item_indices", [])
            for idx in indices:
                try:
                    item = report["source_items"][int(idx)]
                    st.markdown(f"- [{item.get('source')}: {item.get('title')}]({item.get('url')})")
                except (IndexError, ValueError, TypeError):
                    pass
else:
    st.warning("No product candidates were identified in this run. Check source coverage and API configuration.")

if analysis.get("limitations"):
    st.subheader("Research limitations")
    for limitation in analysis["limitations"]:
        st.write(f"- {limitation}")

st.subheader("Historical scores")
if HISTORY.exists():
    history = pd.read_csv(HISTORY)
    if not history.empty:
        st.dataframe(history.sort_values("run_at_utc", ascending=False), use_container_width=True, hide_index=True)
else:
    st.caption("Historical data will appear after the first successful research run.")

with st.expander("Collected source items"):
    st.dataframe(pd.DataFrame(report.get("source_items", [])), use_container_width=True, hide_index=True)
