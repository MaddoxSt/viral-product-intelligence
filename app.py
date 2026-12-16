
import json
from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo

import pandas as pd
import streamlit as st

# ==================================================
# CONFIGURATION
# ==================================================

ROOT = Path(__file__).resolve().parent
REPORTS = ROOT / "reports"
DATA = ROOT / "data"

HISTORY = DATA / "product_history.csv"
AI_USAGE_HISTORY = DATA / "ai_usage_history.csv"

NPT = ZoneInfo("Asia/Kathmandu")

st.set_page_config(
    page_title="Viral Product Intelligence",
    page_icon="🛍️",
    layout="wide",
    initial_sidebar_state="expanded"
)

# ==================================================
# HELPER FUNCTIONS
# ==================================================

def safe_number(value, default=0):
    try:
        if value is None or value == "":
            return default
        return float(value)
    except (ValueError, TypeError):
        return default


def format_cost(value):
    if value is None or value == "":
        return "Not available"
    try:
        return f"${float(value):.6f}"
    except (ValueError, TypeError):
        return str(value)


def display_timestamp(value):
    if not value:
        return "Unknown"

    try:
        timestamp = datetime.fromisoformat(
            str(value).replace("Z", "+00:00")
        )

        if timestamp.tzinfo is None:
            timestamp = timestamp.replace(
                tzinfo=ZoneInfo("UTC")
            )

        return timestamp.astimezone(NPT).strftime(
            "%d %b %Y · %I:%M:%S %p"
        )
    except (ValueError, TypeError):
        return str(value)


def first_available(data, *keys, default=None):
    for key in keys:
        value = data.get(key)
        if value is not None and value != "":
            return value
    return default


def load_csv(path):
    if not path.exists():
        return pd.DataFrame()

    try:
        return pd.read_csv(path)
    except Exception as error:
        st.warning(f"Could not read {path.name}: {error}")
        return pd.DataFrame()


def load_latest_report():
    if not REPORTS.exists():
        return None, None

    report_files = sorted(
        REPORTS.glob("report_*.json"),
        reverse=True
    )

    if not report_files:
        return None, None

    try:
        report = json.loads(
            report_files[0].read_text(encoding="utf-8")
        )
        return report, report_files[0]

    except (OSError, json.JSONDecodeError) as error:
        st.error(f"Could not load the latest report: {error}")
        return None, report_files[0]


# ==================================================
# CUSTOM DESIGN
# ==================================================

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

    /* Compact timestamp KPI to prevent text clipping */
    .st-key-timestamp_metric [data-testid="stMetricValue"] {
        font-size: 16px !important;
        line-height: 1.35 !important;
        white-space: normal !important;
        overflow-wrap: anywhere !important;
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

    div[data-testid="stTabs"] button {
        font-weight: 600;
    }
</style>
""", unsafe_allow_html=True)


# ==================================================
# LOAD LATEST REPORT
# ==================================================

st.title("🛍️ Viral Product Intelligence")

st.caption(
    "GLOBAL MARKET INTELLIGENCE  ·  USA · UK · EUROPE"
)

report, report_path = load_latest_report()

if report is None:
    st.warning("No research reports are available yet.")
    st.info("Run your GitHub Actions research workflow first.")
    st.stop()

analysis = report.get("analysis", {}) or {}

# Support both the current report format and older formats.
products = (
    report.get("products")
    or analysis.get("products")
    or analysis.get("opportunities")
    or []
)

source_items = report.get("source_items", []) or []

# AI telemetry can be stored at report level.
# The fallback supports reports where it is inside analysis.
telemetry = (
    report.get("ai_telemetry")
    or analysis.get("_telemetry")
    or {}
)

df = pd.DataFrame(products)

if not df.empty and "opportunity_score" in df.columns:
    df["opportunity_score"] = pd.to_numeric(
        df["opportunity_score"],
        errors="coerce"
    )
    df = df.sort_values(
        "opportunity_score",
        ascending=False
    )


# ==================================================
# TIMESTAMP
# ==================================================

run_at = report.get("run_at_utc")
display_time = display_timestamp(run_at)


# ==================================================
# SIDEBAR
# ==================================================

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

    st.write(
        report_path.name if report_path else "Unknown"
    )

    st.caption(f"Last run: {display_time}")

    if st.button(
        "🔄 Refresh dashboard",
        use_container_width=True
    ):
        st.rerun()


# ==================================================
# KPI METRICS
# ==================================================

high_potential = 0

if not df.empty and "opportunity_score" in df.columns:
    high_potential = int(
        (df["opportunity_score"] >= 70).sum()
    )

source_count = report.get(
    "total_source_items",
    report.get("source_item_count", len(source_items))
)

c1, c2, c3, c4 = st.columns(4)

c1.metric(
    "Source items collected",
    source_count
)

c2.metric(
    "Product candidates",
    len(df)
)

c3.metric(
    "High-potential products",
    high_potential
)

with c4.container(key="timestamp_metric"):
    st.metric(
        "Research run (NPT)",
        display_time
    )

st.divider()


# ==================================================
# DASHBOARD TABS
# ==================================================

overview, opportunities, research, history_tab, ai_tab = st.tabs([
    "📊 Overview",
    "🏆 Opportunities",
    "🔎 Research Explorer",
    "📈 Historical Data",
    "🤖 AI Monitoring"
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
                ].dropna()

                if not chart_df.empty:
                    st.bar_chart(
                        chart_df.set_index("product_name")
                    )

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
                "product_name",
                "Unclassified product"
            )

            score = product.get(
                "opportunity_score",
                0
            )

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
            filtered.to_dict("records"),
            start=1
        ):

            name = product.get(
                "product_name",
                "Unclassified product"
            )

            score = product.get(
                "opportunity_score",
                "N/A"
            )

            with st.expander(
                f"#{index} · {name} · Score: {score}/100",
                expanded=(index == 1)
            ):

                # Display the first available image from the product's cited sources.
                product_image = None
                evidence_indices = product.get("evidence_item_indices", [])

                for evidence_index in evidence_indices:
                    try:
                        evidence_item = source_items[int(evidence_index)]
                        candidate_image = evidence_item.get("image_url")
                        if candidate_image:
                            product_image = candidate_image
                            break
                    except (IndexError, ValueError, TypeError):
                        continue

                if product_image:
                    st.image(product_image, caption=name, use_container_width=True)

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
                    product.get(
                        "why_trending",
                        "Not available"
                    )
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
                    product.get(
                        "commercial_potential",
                        "Not available"
                    )
                )

                st.markdown("### Next Validation Steps")

                st.write(
                    product.get("next_validation_steps", [])
                )

                st.markdown("### Supporting Evidence")

                for idx in product.get(
                    "evidence_item_indices",
                    []
                ):

                    try:
                        item = source_items[int(idx)]

                        url = item.get("url", "")
                        title = item.get("title", "Source")

                        if url:
                            st.markdown(f"- [{title}]({url})")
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
                    search,
                    case=False,
                    na=False
                )
            ).any(axis=1)

            source_df = source_df[mask]

        st.write(
            f"{len(source_df)} matching source items"
        )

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

    history = load_csv(HISTORY)

    if history.empty:

        st.info(
            "Historical data will appear after successful research runs."
        )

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

            chart["opportunity_score"] = pd.to_numeric(
                chart["opportunity_score"],
                errors="coerce"
            )

            chart = chart.dropna(
                subset=["run_at_utc"]
            )

            if not chart.empty:

                chart["run_at_utc"] = (
                    chart["run_at_utc"]
                    .dt.tz_convert("Asia/Kathmandu")
                )

                st.markdown(
                    "### Historical Opportunity Scores"
                )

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


# ==================================================
# AI MONITORING
# ==================================================

with ai_tab:

    st.subheader("🤖 AI Execution Monitoring")

    st.caption(
        "Monitor OpenRouter API requests, model execution, "
        "token consumption and estimated API costs."
    )

    # --------------------------------------------------
    # LATEST EXECUTION
    # --------------------------------------------------

    st.markdown("### Latest AI Execution")

    if not telemetry:

        st.warning(
            "No AI telemetry was found in the latest report."
        )

        st.info(
            "Update ai_analysis.py, run_research.py and "
            "storage.py to record AI execution metrics."
        )

    else:

        requested_model = first_available(
            telemetry,
            "requested_model",
            default="Unknown"
        )

        actual_model = first_available(
            telemetry,
            "actual_model",
            default="Unknown"
        )

        provider = first_available(
            telemetry,
            "provider",
            default="Unknown"
        )

        status = first_available(
            telemetry,
            "status",
            default="Unknown"
        )

        input_tokens = safe_number(
            first_available(
                telemetry,
                "input_tokens",
                "prompt_tokens"
            )
        )

        output_tokens = safe_number(
            first_available(
                telemetry,
                "output_tokens",
                "completion_tokens"
            )
        )

        total_tokens = safe_number(
            telemetry.get(
                "total_tokens",
                input_tokens + output_tokens
            )
        )

        cached_tokens = safe_number(
            telemetry.get("cached_tokens")
        )

        reasoning_tokens = safe_number(
            telemetry.get("reasoning_tokens")
        )

        cost = first_available(
            telemetry,
            "cost",
            "api_cost_usd"
        )

        duration = safe_number(
            telemetry.get("duration_seconds")
        )

        http_status = telemetry.get(
            "http_status",
            "Unknown"
        )

        response_id = telemetry.get(
            "response_id",
            "Unknown"
        )

        finish_reason = telemetry.get(
            "finish_reason",
            "Unknown"
        )

        # Execution status

        if str(status).lower() in [
            "success",
            "completed",
            "ok"
        ]:
            st.success(f"Execution status: {status}")

        elif str(status).lower() in [
            "error",
            "failed"
        ]:
            st.error(f"Execution status: {status}")

        elif str(status).lower() in [
            "skipped"
        ]:
            st.warning(f"Execution status: {status}")

        else:
            st.info(f"Execution status: {status}")

        # Model information

        model_col1, model_col2, model_col3 = st.columns(3)

        model_col1.metric(
            "Requested Model",
            str(requested_model)
        )

        model_col2.metric(
            "Actual Model",
            str(actual_model)
        )

        model_col3.metric(
            "Provider",
            str(provider)
        )

        st.divider()

        # Token metrics

        st.markdown("### Token Consumption")

        token_col1, token_col2, token_col3 = st.columns(3)

        token_col1.metric(
            "Input Tokens",
            f"{int(input_tokens):,}"
        )

        token_col2.metric(
            "Output Tokens",
            f"{int(output_tokens):,}"
        )

        token_col3.metric(
            "Total Tokens",
            f"{int(total_tokens):,}"
        )

        extra_col1, extra_col2 = st.columns(2)

        extra_col1.metric(
            "Cached Tokens",
            f"{int(cached_tokens):,}"
        )

        extra_col2.metric(
            "Reasoning Tokens",
            f"{int(reasoning_tokens):,}"
        )

        st.divider()

        # Cost and execution time

        st.markdown("### Execution Performance")

        performance_col1, performance_col2 = st.columns(2)

        performance_col1.metric(
            "Estimated API Cost",
            format_cost(cost)
        )

        performance_col2.metric(
            "Execution Duration",
            f"{duration:.2f} seconds"
        )

        st.divider()

        # Technical details

        st.markdown("### API Request Details")

        details = {
            "HTTP Status": http_status,
            "Response ID": response_id,
            "Finish Reason": finish_reason,
            "Usage Available": telemetry.get(
                "usage_available",
                "Unknown"
            ),
            "Execution Timestamp": display_timestamp(
                telemetry.get("timestamp")
                or telemetry.get("executed_at")
                or telemetry.get("run_at_utc")
            )
        }

        st.dataframe(
            pd.DataFrame(
                details.items(),
                columns=["Property", "Value"]
            ),
            use_container_width=True,
            hide_index=True
        )

        # Rate limit details

        rate_limit = telemetry.get("rate_limit", {})

        if rate_limit:

            st.markdown("### Rate Limit Information")

            st.json(rate_limit)

        # Error information

        error_message = telemetry.get("error")

        if error_message:

            st.markdown("### ⚠️ Execution Error")

            st.error(str(error_message))

        # Context window disclaimer

        st.caption(
            "Note: The model's maximum context-window capacity is not "
            "currently recorded by this dashboard. Token usage above "
            "represents reported usage for the API request."
        )

    st.divider()

    # --------------------------------------------------
    # HISTORICAL AI USAGE
    # --------------------------------------------------

    st.markdown("### Historical AI Usage")

    usage_df = load_csv(AI_USAGE_HISTORY)

    if usage_df.empty:

        st.warning(
            "AI usage history is not available yet."
        )

        st.info(
            "The ai_usage_history.csv file will be generated "
            "by the updated storage.py after a research run."
        )

    else:

        # Support both telemetry column naming conventions.

        input_column = (
            "input_tokens"
            if "input_tokens" in usage_df.columns
            else "prompt_tokens"
        )

        output_column = (
            "output_tokens"
            if "output_tokens" in usage_df.columns
            else "completion_tokens"
        )

        cost_column = (
            "cost"
            if "cost" in usage_df.columns
            else "api_cost_usd"
        )

        if input_column not in usage_df.columns:
            usage_df[input_column] = 0

        if output_column not in usage_df.columns:
            usage_df[output_column] = 0

        if cost_column not in usage_df.columns:
            usage_df[cost_column] = 0

        usage_df[input_column] = pd.to_numeric(
            usage_df[input_column],
            errors="coerce"
        ).fillna(0)

        usage_df[output_column] = pd.to_numeric(
            usage_df[output_column],
            errors="coerce"
        ).fillna(0)

        usage_df[cost_column] = pd.to_numeric(
            usage_df[cost_column],
            errors="coerce"
        ).fillna(0)

        total_requests = len(usage_df)

        total_input = usage_df[input_column].sum()
        total_output = usage_df[output_column].sum()
        total_cost = usage_df[cost_column].sum()

        # Overall metrics

        usage_col1, usage_col2 = st.columns(2)

        usage_col1.metric(
            "Total AI Requests",
            f"{total_requests:,}"
        )

        usage_col2.metric(
            "Cumulative API Cost",
            f"${total_cost:.6f}"
        )

        usage_col3, usage_col4 = st.columns(2)

        usage_col3.metric(
            "Cumulative Input Tokens",
            f"{int(total_input):,}"
        )

        usage_col4.metric(
            "Cumulative Output Tokens",
            f"{int(total_output):,}"
        )

        st.divider()

        # Token consumption chart

        st.markdown("### Token Consumption Over Time")

        if "run_at_utc" in usage_df.columns:

            usage_chart = usage_df.copy()

            usage_chart["run_at_utc"] = pd.to_datetime(
                usage_chart["run_at_utc"],
                errors="coerce",
                utc=True
            )

            usage_chart = usage_chart.dropna(
                subset=["run_at_utc"]
            )

            usage_chart["run_at_utc"] = (
                usage_chart["run_at_utc"]
                .dt.tz_convert("Asia/Kathmandu")
            )

            usage_chart = usage_chart.sort_values(
                "run_at_utc"
            )

            usage_chart["Input Tokens"] = (
                usage_chart[input_column]
            )

            usage_chart["Output Tokens"] = (
                usage_chart[output_column]
            )

            if not usage_chart.empty:

                st.line_chart(
                    usage_chart.set_index("run_at_utc")[
                        ["Input Tokens", "Output Tokens"]
                    ]
                )

                # Cost chart

                st.markdown("### API Cost Over Time")

                usage_chart["API Cost (USD)"] = (
                    usage_chart[cost_column]
                )

                st.line_chart(
                    usage_chart.set_index("run_at_utc")[
                        ["API Cost (USD)"]
                    ]
                )

            else:
                st.info(
                    "No valid timestamps are available for charting."
                )

        else:
            st.info(
                "Timestamp data is required to display historical charts."
            )

        st.divider()

        # Detailed history table

        st.markdown("### AI Request History")

        st.dataframe(
            usage_df.sort_values(
                "run_at_utc",
                ascending=False
            ) if "run_at_utc" in usage_df.columns
            else usage_df,
            use_container_width=True,
            hide_index=True
        )

        st.download_button(
            "⬇️ Download AI Usage History",
            usage_df.to_csv(index=False),
            file_name="ai_usage_history.csv",
            mime="text/csv"
        )


# ==================================================
# FOOTER
# ==================================================

st.divider()

st.caption(
    "Viral Product Intelligence · Automated Research Platform · "
    "Times displayed in Nepal Standard Time (UTC+5:45)"
)
