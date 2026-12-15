from pathlib import Path

source_path = Path("/mnt/data/Pasted text(2).txt")
source = source_path.read_text(encoding="utf-8")

old_tabs = '''overview, opportunities, research, history_tab = st.tabs([
    "📊 Overview",
    "🏆 Opportunities",
    "🔎 Research Explorer",
    "📈 Historical Data"
])'''
new_tabs = '''overview, opportunities, research, history_tab, ai_monitoring = st.tabs([
    "📊 Overview",
    "🏆 Opportunities",
    "🔎 Research Explorer",
    "📈 Historical Data",
    "🤖 AI Monitoring"
])'''

if old_tabs not in source:
    raise ValueError("Could not find the expected tab declaration in the uploaded app.py.")

source = source.replace(old_tabs, new_tabs, 1)

monitoring_block = r'''

# ==================================================
# AI EXECUTION MONITORING
# ==================================================

with ai_monitoring:

    st.subheader("AI Execution Monitoring")
    st.caption(
        "Monitor OpenRouter model routing, token consumption, API cost, "
        "response time and historical execution."
    )

    AI_USAGE_HISTORY = ROOT / "data" / "ai_usage_history.csv"
    telemetry = report.get("ai_telemetry") or {}

    # Support both the current telemetry schema and the earlier field names.
    actual_model = telemetry.get("actual_model", "Not reported")
    requested_model = (
        telemetry.get("requested_model")
        or report.get("ai_configuration", {}).get("requested_model")
        or "Not recorded"
    )
    provider = telemetry.get("provider", "Not reported")
    status = telemetry.get("status", "Not available")

    input_tokens = telemetry.get(
        "prompt_tokens", telemetry.get("input_tokens")
    )
    output_tokens = telemetry.get(
        "completion_tokens", telemetry.get("output_tokens")
    )
    total_tokens = telemetry.get("total_tokens")
    cached_tokens = telemetry.get("cached_tokens")
    reasoning_tokens = telemetry.get("reasoning_tokens")
    api_cost = telemetry.get("cost", telemetry.get("api_cost_usd"))
    duration = telemetry.get("duration_seconds")
    response_id = telemetry.get("response_id")
    http_status = telemetry.get("http_status")
    finish_reason = telemetry.get("finish_reason")

    def display_number(value, suffix=""):
        if value is None or pd.isna(value):
            return "Not available"
        try:
            return f"{float(value):,.0f}{suffix}"
        except (TypeError, ValueError):
            return str(value)

    def display_cost(value):
        if value is None or pd.isna(value):
            return "Not reported"
        try:
            return f"${float(value):.6f}"
        except (TypeError, ValueError):
            return str(value)

    status_label = str(status).replace("_", " ").title()
    if status == "success":
        st.success(f"Latest AI request: {status_label}")
    elif status in ("error", "processing_error"):
        st.error(f"Latest AI request: {status_label}")
    elif status == "skipped":
        st.warning(f"Latest AI request: {status_label}")
    else:
        st.info(f"Latest AI request: {status_label}")

    # Latest execution summary
    st.markdown("### Latest AI Execution")

    model_col1, model_col2, model_col3 = st.columns(3)
    model_col1.metric("Requested model", requested_model)
    model_col2.metric("Actual model", actual_model)
    model_col3.metric("Provider", provider)

    token_col1, token_col2, token_col3, token_col4 = st.columns(4)
    token_col1.metric("Input tokens", display_number(input_tokens))
    token_col2.metric("Output tokens", display_number(output_tokens))
    token_col3.metric("Total tokens", display_number(total_tokens))
    token_col4.metric("API cost (USD)", display_cost(api_cost))

    perf_col1, perf_col2, perf_col3, perf_col4 = st.columns(4)
    perf_col1.metric(
        "Response time",
        f"{float(duration):.2f} sec"
        if duration is not None else "Not available"
    )
    perf_col2.metric("Cached tokens", display_number(cached_tokens))
    perf_col3.metric("Reasoning tokens", display_number(reasoning_tokens))
    perf_col4.metric("HTTP status", http_status if http_status is not None else "N/A")

    with st.expander("Technical request details"):
        st.write("**Finish reason:**", finish_reason or "Not reported")
        st.write("**Response ID:**", response_id or "Not reported")
        st.write("**Usage returned by API:**", telemetry.get("usage_available", "Not recorded"))
        st.write("**Rate-limit information:**")
        st.json(telemetry.get("rate_limit") or {})
        if telemetry.get("error"):
            st.error(str(telemetry["error"]))
        if telemetry.get("error_response"):
            st.code(str(telemetry["error_response"]))

    # Context capacity is not currently recorded by the research pipeline.
    st.markdown("### Model Context Window")
    st.info(
        "Context-window capacity is not currently stored in your research "
        "reports. It is different from tokens consumed. The dashboard will "
        "show actual context capacity and utilisation once model metadata is "
        "added to the pipeline; it will not guess this value."
    )

    st.divider()
    st.markdown("### Historical AI Usage")

    if AI_USAGE_HISTORY.exists():
        try:
            usage_df = pd.read_csv(AI_USAGE_HISTORY)

            if usage_df.empty:
                st.info("The AI usage history file exists but has no records yet.")
            else:
                # Accommodate the current CSV schema and older telemetry names.
                if "prompt_tokens" not in usage_df.columns and "input_tokens" in usage_df.columns:
                    usage_df["prompt_tokens"] = usage_df["input_tokens"]

                if "completion_tokens" not in usage_df.columns and "output_tokens" in usage_df.columns:
                    usage_df["completion_tokens"] = usage_df["output_tokens"]

                if "cost" not in usage_df.columns and "api_cost_usd" in usage_df.columns:
                    usage_df["cost"] = usage_df["api_cost_usd"]

                for column in (
                    "prompt_tokens",
                    "completion_tokens",
                    "total_tokens",
                    "cost",
                    "duration_seconds",
                ):
                    if column in usage_df.columns:
                        usage_df[column] = pd.to_numeric(
                            usage_df[column], errors="coerce"
                        )

                if "run_at_utc" in usage_df.columns:
                    usage_df["run_at_utc"] = pd.to_datetime(
                        usage_df["run_at_utc"],
                        errors="coerce",
                        utc=True
                    )

                total_requests = len(usage_df)
                total_input = (
                    usage_df["prompt_tokens"].sum()
                    if "prompt_tokens" in usage_df.columns else 0
                )
                total_output = (
                    usage_df["completion_tokens"].sum()
                    if "completion_tokens" in usage_df.columns else 0
                )
                total_cost = (
                    usage_df["cost"].sum()
                    if "cost" in usage_df.columns else None
                )

                hist1, hist2, hist3, hist4 = st.columns(4)
                hist1.metric("Recorded AI runs", f"{total_requests:,}")
                hist2.metric("Cumulative input tokens", f"{total_input:,.0f}")
                hist3.metric("Cumulative output tokens", f"{total_output:,.0f}")
                hist4.metric("Cumulative reported cost", display_cost(total_cost))

                if (
                    "run_at_utc" in usage_df.columns
                    and "total_tokens" in usage_df.columns
                ):
                    token_chart = usage_df.dropna(
                        subset=["run_at_utc", "total_tokens"]
                    ).sort_values("run_at_utc")

                    if not token_chart.empty:
                        token_chart = token_chart.set_index("run_at_utc")
                        st.markdown("#### Token consumption per run")
                        st.line_chart(
                            token_chart[["total_tokens"]],
                            use_container_width=True
                        )

                if (
                    "run_at_utc" in usage_df.columns
                    and "cost" in usage_df.columns
                ):
                    cost_chart = usage_df.dropna(
                        subset=["run_at_utc", "cost"]
                    ).sort_values("run_at_utc")

                    if not cost_chart.empty:
                        cost_chart = cost_chart.set_index("run_at_utc")
                        st.markdown("#### Reported API cost per run (USD)")
                        st.line_chart(
                            cost_chart[["cost"]],
                            use_container_width=True
                        )

                st.markdown("#### AI execution records")
                st.dataframe(
                    usage_df.sort_values(
                        "run_at_utc", ascending=False
                    ) if "run_at_utc" in usage_df.columns else usage_df,
                    use_container_width=True,
                    hide_index=True
                )

                st.download_button(
                    "⬇️ Download AI usage history",
                    usage_df.to_csv(index=False),
                    file_name="ai_usage_history.csv",
                    mime="text/csv"
                )

        except Exception as error:
            st.error(f"Could not load AI usage history: {error}")

    else:
        st.warning(
            "No AI usage history file found yet. This file is created after "
            "the next research run using the updated storage.py."
        )
        if telemetry:
            st.caption(
                "The latest report does contain AI telemetry, so the latest "
                "execution metrics above may still be available."
            )
        else:
            st.caption(
                "This report may have been generated before AI telemetry "
                "was added. Earlier token usage and API costs cannot be "
                "reconstructed retrospectively."
            )
'''

footer_marker = '''# --------------------------------------------------
# FOOTER
# --------------------------------------------------'''

if footer_marker not in source:
    raise ValueError("Could not find the footer insertion point in the uploaded app.py.")

source = source.replace(footer_marker, monitoring_block + "\n\n" + footer_marker, 1)

output_path = Path("/mnt/data/app_with_ai_monitoring.py")
output_path.write_text(source, encoding="utf-8")

# Basic syntax validation before providing the file.
compile(source, str(output_path), "exec")

print(f"Created and syntax-checked: {output_path}")
print(f"Original lines: {len(source_path.read_text(encoding='utf-8').splitlines())}")
print(f"Updated lines: {len(source.splitlines())}")
