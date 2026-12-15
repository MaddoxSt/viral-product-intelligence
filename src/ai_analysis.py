
import json
import os
import re
import time
from datetime import datetime, timezone

import requests


SYSTEM_PROMPT = """
You are a careful commercial trend research analyst. Identify physical consumer
products only. Consider all categories, but exclude illegal, dangerous,
counterfeit, regulated, or otherwise restricted goods.

Do not invent sales, view counts, prices, growth rates, suppliers, or evidence.
Treat each source item as a lead, not proof.

Return ONLY valid JSON with this schema:
{
  "products": [
    {
      "product_name": "specific product or null",
      "category": "category",
      "why_trending": "short evidence-based explanation",
      "demand_signals": ["signal"],
      "customer_pain_points": ["pain point"],
      "competition_level": "Low|Medium|High|Unknown",
      "commercial_potential": "Low|Medium|High|Unknown",
      "opportunity_score": 0,
      "confidence": "Low|Medium|High",
      "evidence_item_indices": [0],
      "next_validation_steps": ["step"]
    }
  ],
  "market_summary": "short summary",
  "limitations": ["data limitation"]
}

Score 0-100 as a heuristic, not a probability. Penalize weak evidence.
Only include a product if a source item supports it.
Prefer concrete products over generic topics.
Do not mistake a search spike or tech discussion for confirmed purchase demand.
Include evidence_item_indices referencing the supplied items.
"""


def utc_now():
    return datetime.now(timezone.utc).isoformat()


def empty_analysis(message):
    return {
        "products": [],
        "market_summary": message,
        "limitations": [message]
    }


def get_telemetry(response_data, response, elapsed, requested_model):
    """Extract usage and technical metadata from OpenRouter."""

    usage = response_data.get("usage") or {}

    prompt_details = usage.get("prompt_tokens_details") or {}
    completion_details = usage.get("completion_tokens_details") or {}

    telemetry = {
        "timestamp_utc": utc_now(),
        "status": "success",

        # Model information
        "requested_model": requested_model,
        "actual_model": response_data.get("model", "Unknown"),
        "provider": response_data.get("provider", "Unknown"),

        # API response information
        "response_id": response_data.get("id"),
        "http_status": response.status_code,

        # Token consumption
        "input_tokens": usage.get("prompt_tokens"),
        "output_tokens": usage.get("completion_tokens"),
        "total_tokens": usage.get("total_tokens"),

        # Additional token information
        "cached_tokens": prompt_details.get("cached_tokens"),
        "reasoning_tokens": completion_details.get("reasoning_tokens"),

        # Cost
        "api_cost_usd": usage.get("cost"),

        # Performance
        "duration_seconds": round(elapsed, 3),

        # Rate limit response headers, if supplied
        "rate_limit": {
            "limit": response.headers.get("X-RateLimit-Limit"),
            "remaining": response.headers.get("X-RateLimit-Remaining"),
            "reset": response.headers.get("X-RateLimit-Reset"),
        },

        # Usage metadata
        "usage_available": bool(usage),
        "finish_reason": (
            response_data.get("choices", [{}])[0].get("finish_reason")
            if response_data.get("choices") else None
        )
    }

    return telemetry


def analyse_items(items):

    api_key = os.getenv("OPENROUTER_API_KEY")

    if not api_key:
        print("[AI] OPENROUTER_API_KEY is missing.")

        result = empty_analysis(
            "AI analysis was skipped because OPENROUTER_API_KEY is not configured."
        )

        result["_telemetry"] = {
            "status": "skipped",
            "error": "Missing OPENROUTER_API_KEY",
            "timestamp_utc": utc_now()
        }

        return result

    limit = int(os.getenv("MAX_ITEMS_FOR_AI", "35"))

    temperature = 0.2

    compact = []

    for idx, item in enumerate(items[:limit]):

        compact.append({
            "index": idx,
            "source": item.get("source"),
            "region": item.get("region"),
            "title": item.get("title"),
            "summary": (item.get("summary") or "")[:500],
            "url": item.get("url"),
            "published": item.get("published"),
            "engagement": item.get("engagement"),
            "comments": item.get("comments", [])[:8],
        })

    model = os.getenv("OPENROUTER_MODEL") or "openrouter/free"

    request_payload = {
        "model": model,
        "temperature": temperature,
        "messages": [
            {
                "role": "system",
                "content": SYSTEM_PROMPT
            },
            {
                "role": "user",
                "content": json.dumps(
                    compact,
                    ensure_ascii=False
                )
            }
        ],
    }

    started = time.perf_counter()

    print(f"[AI] Requested model: {model}")
    print(f"[AI] Source items sent: {len(compact)}")

    try:

        response = requests.post(
            "https://openrouter.ai/api/v1/chat/completions",

            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
                "HTTP-Referer": "https://github.com/",
                "X-Title": "Viral Product Intelligence Agent",
            },

            json=request_payload,

            timeout=120,
        )

        elapsed = time.perf_counter() - started

        response.raise_for_status()

        response_data = response.json()

        telemetry = get_telemetry(
            response_data,
            response,
            elapsed,
            model
        )

        choices = response_data.get("choices", [])

        if not choices:
            raise ValueError("OpenRouter returned no choices.")

        content = choices[0]["message"]["content"]

        if isinstance(content, list):
            content = "".join(
                part.get("text", "")
                for part in content
                if isinstance(part, dict)
            )

        content = re.sub(
            r"^```(?:json)?\s*|\s*```$",
            "",
            content.strip(),
            flags=re.I
        )

        analysis = json.loads(content)

        if not isinstance(analysis, dict):
            raise ValueError("AI response is not a JSON object.")

        # Attach telemetry without changing the existing
        # product-analysis structure.
        analysis["_telemetry"] = telemetry

        print("[AI] Analysis completed successfully.")
        print(f"[AI] Actual model: {telemetry['actual_model']}")
        print(f"[AI] Input tokens: {telemetry['input_tokens']}")
        print(f"[AI] Output tokens: {telemetry['output_tokens']}")
        print(f"[AI] Total tokens: {telemetry['total_tokens']}")
        print(f"[AI] Duration: {telemetry['duration_seconds']} seconds")

        return analysis

    except requests.exceptions.RequestException as error:

        elapsed = time.perf_counter() - started

        error_telemetry = {
            "status": "error",
            "timestamp_utc": utc_now(),
            "requested_model": model,
            "duration_seconds": round(elapsed, 3),
            "error": str(error),
            "http_status": (
                error.response.status_code
                if error.response is not None else None
            )
        }

        print(f"[AI ERROR] {error}")

        result = empty_analysis(
            "AI analysis failed. Check the API configuration and execution logs."
        )

        result["_telemetry"] = error_telemetry

        return result

    except (ValueError, KeyError, TypeError, IndexError) as error:

        elapsed = time.perf_counter() - started

        print(f"[AI ERROR] Response processing failed: {error}")

        result = empty_analysis(
            "AI returned an invalid or incomplete response."
        )

        result["_telemetry"] = {
            "status": "error",
            "timestamp_utc": utc_now(),
            "requested_model": model,
            "duration_seconds": round(elapsed, 3),
            "error": str(error)
        }

        return result
