
import json
from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo

import pandas as pd
import streamlit as st

# --------------------------------------------------
# CONFIGURATION
# --------------------------------------------------

ROOT = Path(__file__).resolve().parent
REPORTS = ROOT / "reports"
HISTORY = ROOT / "data" / "product_history.csv"

st.set_page_config(
    page_title="Viral Product Intelligence",
    page_icon="🛍️",
    layout="wide",
    initial_sidebar_state="expanded"
)

# --------------------------------------------------
# CUSTOM DESIGN
# --------------------------------------------------

st.markdown("""
<style>
    .block-container {
        padding-top: 1.8rem;
        padding-bottom: 3rem;
        max-width: 1500px;
    }

    [data-testid="stMetric"] {
        background: var(--secondary-background-color);
        padding: 19px;
        border-radius: 12px;
        border: 1px solid rgba(128,128,128,0.15);
    }

    [data-testid="stMetricLabel"] {
        font-size: 13px;
    }

    [data-testid="stMetricValue"] {
        font-weight: 700;
    }

    .product-card {
        padding: 18px;
        border: 1px solid rgba(128,128,128,0.25);
        border-radius: 12px;
        margin-bottom: 12px;
    }

    .score {
        font-size: 30px;
        font-weight: 800;
    }

    .muted {
        color: var(--text-color);
        opacity: 0.65;
        font-size: 13px;
    }

    .section-heading {
        font-size: 21px;
        font-weight: 700;
        margin-top: 15px;
        margin-bottom: 12px;
    }

    div[data-testid="stTabs"] button {
        font-weight: 600;
    }
</style>
""", unsafe_allow_html=True)

# --------------------------------------------------
# LOAD REPORTS
# --------------------------------------------------

report_files = (
    sorted(REPORTS.glob("report_*.json"), reverse=True)
    if REPORTS.exists() else []
)

st.title("🛍️ Viral Product Intelligence")
st.caption(
    "GLOBAL MARKET INTELLIGENCE  ·  USA · UK · EUROPE"
)

if not report_files:
    st.warning("No research reports are available yet.")
    st.info("Run your GitHub Actions research workflow first.")
    st.stop()

try:
    report = json.loads(
        report_files[0].read_text(encoding="utf-8")
    )
except (OSError, json.JSONDecodeError) as error:
    st.error(f"Could not load the latest report: {error}")
    st.stop()

analysis = report.get("analysis", {})
products = analysis.get("products", [])
source_items = report.get("source_items", [])

df = pd.DataFrame(products)

if not df.empty:
    if "opportunity_score" in df.columns:
        df["opportunity_score"] = pd.to_numeric(
            df["opportunity_score"], errors="coerce"
        )
        df = df.sort_values(
            "opportunity_score", ascending=False
        )

# --------------------------------------------------
# TIMESTAMP
# --------------------------------------------------

run_at = report.get("run_at_utc")
display_time = "Unknown"

if run_at:
    try:
        timestamp = datetime.fromisoformat(
            run_at.replace("Z", "+00:00")
        )
        display_time = timestamp.astimezone(
            ZoneInfo("Asia/Kathmandu")
        ).strftime("%d %b %Y · %I:%M %p")
    except (ValueError, TypeError):
        pass

# --------------------------------------------------
# SIDEBAR
# --------------------------------------------------

with st.sidebar:
    st.title("🛍️ VPI")
    st.caption("Product Intelligence Platform")

    st.divider()

    st.subheader("Navigation")
    st.caption("Use the dashboard tabs to explore research.")

    st.divider()

    st.subheader("Research settings")
    st.write("🌍 Markets: USA, UK, Europe")
    st.write("⏱️ Schedule: Hourly, if configured")
    st.write("🤖 AI: OpenRouter")

    st.divider()

    st.caption("Latest report")
    st.write(report_files[0].name)
    st.caption(f"Last run: {display_time}")

    if st.button("🔄 Refresh dashboard", use_container_width=True):
        st.rerun()

# --------------------------------------------------
# KPI METRICS
# --------------------------------------------------

high_potential = 0

if not df.empty and "opportunity_score" in df.columns:
    high_potential = int(
        (df["opportunity_score"] >= 70).sum()
    )

c1, c2, c3, c4 = st.columns(4)

c1.metric(
    "Source items collected",
    report.get("source_item_count", len(source_items))
)

c2.metric(
    "Product candidates",
    len(df)
)

c3.metric(
    "High-potential products",
    high_potential
)

c4.metric(
    "Research run (NPT)",
    display_time
)

st.divider()

# --------------------------------------------------
# TABS
# --------------------------------------------------

overview, opportunities, research, history_tab = st.tabs([
    "📊 Overview",
    "🏆 Opportunities",
    "🔎 Research Explorer",
    "📈 Historical Data"
])

# ==================================================
# OVERVIEW
# ==================================================

with overview:

    st.subheader("Market Intelligence")

    st.markdown("### AI Market Summary")
    st.info(
        analysis.get(
            "market_summary",
            "No market summary is available."
        )
    )

    if not df.empty:

        left, right = st.columns(2)

        with left:
            st.markdown("### Opportunity Score Distribution")

            if "opportunity_score" in df.columns:
                chart_df = df[
                    ["product_name", "opportunity_score"]
                ].dropna().set_index("product_name")

                st.bar_chart(chart_df)

        with right:
            st.markdown("### Product Categories")

            if "category" in df.columns:
                categories = (
                    df["category"]
                    .fillna("Unclassified")
                    .value_counts()
                )

                st.bar_chart(categories)

        st.markdown("### Top Product Opportunities")

        for _, product in df.head(5).iterrows():
            name = product.get(
                "product_name", "Unclassified product"
            )
            score = product.get("opportunity_score", 0)

            st.markdown(
                f"""
                <div class="product-card">
                    <div style="display:flex;justify-content:space-between;">
                        <strong>{name}</strong>
                        <span class="score">{score}/100</span>
                    </div>
                    <p class="muted">
                        Category: {product.get('category', 'Unknown')}
                        · Confidence: {product.get('confidence', 'Unknown')}
                    </p>
                </div>
                """,
                unsafe_allow_html=True
            )

    else:
        st.warning(
            "No product opportunities were identified "
            "in the latest research run."
        )

    if analysis.get("limitations"):
        st.markdown("### ⚠️ Research Limitations")

        for limitation in analysis["limitations"]:
            st.write(f"• {limitation}")

# ==================================================
# OPPORTUNITIES
# ==================================================

with opportunities:

    st.subheader("Product Opportunity Rankings")

    if df.empty:
        st.warning("No product candidates to display.")

    else:
        min_score = st.slider(
            "Minimum opportunity score",
            min_value=0,
            max_value=100,
            value=0
        )

        filtered = df.copy()

        if "opportunity_score" in filtered.columns:
            filtered = filtered[
                filtered["opportunity_score"].fillna(0)
                >= min_score
            ]

        st.caption(f"{len(filtered)} products found")

        for index, product in enumerate(
            filtered.to_dict("records"), start=1
        ):
            name = product.get(
                "product_name", "Unclassified product"
            )

            score = product.get(
                "opportunity_score", "N/A"
            )

            with st.expander(
                f"#{index} · {name} · Score: {score}/100",
                expanded=(index == 1)
            ):

                a, b, c = st.columns(3)

                a.metric("Opportunity score", score)
                b.metric(
                    "Confidence",
                    product.get("confidence", "Unknown")
                )
                c.metric(
                    "Competition",
                    product.get("competition_level", "Unknown")
                )

                st.markdown("### Why is it trending?")
                st.write(
                    product.get("why_trending", "Not available")
                )

                st.markdown("### Demand Signals")
                st.write(
                    product.get("demand_signals", [])
                )

                st.markdown("### Customer Pain Points")
                st.write(
                    product.get("customer_pain_points", [])
                )

                st.markdown("### Commercial Potential")
                st.write(
                    product.get("commercial_potential", "Not available")
                )

                st.markdown("### Next Validation Steps")
                st.write(
                    product.get("next_validation_steps", [])
                )

                st.markdown("### Supporting Evidence")

                for idx in product.get(
                    "evidence_item_indices", []
                ):
                    try:
                        item = source_items[int(idx)]
                        url = item.get("url", "")
                        title = item.get("title", "Source")

                        if url:
                            st.markdown(
                                f"- [{title}]({url})"
                            )
                        else:
                            st.write(title)

                    except (IndexError, ValueError, TypeError):
                        continue

# ==================================================
# RESEARCH EXPLORER
# ==================================================

with research:

    st.subheader("Collected Research Sources")

    st.caption(
        "Explore the raw information collected by the research agent."
    )

    source_df = pd.DataFrame(source_items)

    if not source_df.empty:

        search = st.text_input(
            "Search research sources",
            placeholder="Search products, topics or keywords..."
        )

        if search:
            mask = source_df.astype(str).apply(
                lambda column: column.str.contains(
                    search, case=False, na=False
                )
            ).any(axis=1)

            source_df = source_df[mask]

        st.write(f"{len(source_df)} matching source items")

        st.dataframe(
            source_df,
            use_container_width=True,
            hide_index=True
        )

        st.download_button(
            "⬇️ Download source data",
            source_df.to_csv(index=False),
            file_name="research_sources.csv",
            mime="text/csv"
        )

    else:
        st.info("No source items are available.")

# ==================================================
# HISTORICAL DATA
# ==================================================

with history_tab:

    st.subheader("Historical Research Performance")

    if HISTORY.exists():

        try:
            history = pd.read_csv(HISTORY)

            if history.empty:
                st.info("Historical data is currently empty.")

            else:
                st.metric(
                    "Historical records",
                    len(history)
                )

                st.dataframe(
                    history.sort_values(
                        "run_at_utc",
                        ascending=False
                    ) if "run_at_utc" in history.columns
                    else history,
                    use_container_width=True,
                    hide_index=True
                )

                if (
                    "run_at_utc" in history.columns
                    and "opportunity_score" in history.columns
                ):
                    chart = history.copy()

                    chart["run_at_utc"] = pd.to_datetime(
                        chart["run_at_utc"],
                        errors="coerce",
                        utc=True
                    )

                    chart = chart.dropna(
                        subset=["run_at_utc"]
                    )

                    if not chart.empty:
                        chart["run_at_utc"] = (
                            chart["run_at_utc"]
                            .dt.tz_convert("Asia/Kathmandu")
                        )

                        st.markdown("### Historical Opportunity Scores")

                        st.line_chart(
                            chart.set_index("run_at_utc")[
                                ["opportunity_score"]
                            ]
                        )

                st.download_button(
                    "⬇️ Download historical CSV",
                    history.to_csv(index=False),
                    file_name="product_history.csv",
                    mime="text/csv"
                )

        except Exception as error:
            st.error(f"Could not load historical data: {error}")

    else:
        st.info(
            "Historical data will appear after successful research runs."
        )

# --------------------------------------------------
# FOOTER
# --------------------------------------------------

st.divider()

st.caption(
    "Viral Product Intelligence · Automated Research Platform · "
    "Times displayed in Nepal Standard Time (UTC+5:45)"
)
