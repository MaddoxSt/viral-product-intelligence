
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
    usage = response_data.get("usage") or {}

    prompt_details = usage.get("prompt_tokens_details") or {}
    completion_details = usage.get("completion_tokens_details") or {}

    choices = response_data.get("choices") or []
    finish_reason = (
        choices[0].get("finish_reason")
        if choices else None
    )

    return {
        "timestamp_utc": utc_now(),
        "status": "success",

        "requested_model": requested_model,
        "actual_model": response_data.get("model", "Unknown"),
        "provider": response_data.get("provider", "Unknown"),

        "response_id": response_data.get("id"),
        "http_status": response.status_code,

        # Names aligned with storage.py
        "prompt_tokens": usage.get("prompt_tokens"),
        "completion_tokens": usage.get("completion_tokens"),
        "total_tokens": usage.get("total_tokens"),

        "cached_tokens": prompt_details.get("cached_tokens"),
        "reasoning_tokens": completion_details.get("reasoning_tokens"),

        "cost": usage.get("cost"),

        "duration_seconds": round(elapsed, 3),

        "rate_limit": {
            "limit": response.headers.get("X-RateLimit-Limit"),
            "remaining": response.headers.get("X-RateLimit-Remaining"),
            "reset": response.headers.get("X-RateLimit-Reset"),
        },

        "usage_available": bool(usage),
        "finish_reason": finish_reason,
    }


def analyse_items(items):

    api_key = os.getenv("OPENROUTER_API_KEY")

    if not api_key:
        message = "AI analysis skipped: OPENROUTER_API_KEY is missing."

        result = empty_analysis(message)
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
        "usage": {
            "include": True
        },
        "messages": [
            {
                "role": "system",
                "content": SYSTEM_PROMPT
            },
            {
                "role": "user",
                "content": json.dumps(compact, ensure_ascii=False)
            }
        ],
    }

    started = time.perf_counter()
    telemetry = None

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

        # Capture response details before processing the content.
        if response.status_code < 400:
            response_data = response.json()

            telemetry = get_telemetry(
                response_data,
                response,
                elapsed,
                model
            )

            response.raise_for_status()

            choices = response_data.get("choices") or []

            if not choices:
                raise ValueError("OpenRouter returned no choices.")

            message = choices[0].get("message") or {}
            content = message.get("content")

            if isinstance(content, list):
                content = "".join(
                    part.get("text", "")
                    for part in content
                    if isinstance(part, dict)
                )

            if not isinstance(content, str) or not content.strip():
                raise ValueError("AI returned empty response content.")

            content = re.sub(
                r"^```(?:json)?\s*|\s*```$",
                "",
                content.strip(),
                flags=re.I
            )

            analysis = json.loads(content)

            if not isinstance(analysis, dict):
                raise ValueError("AI response is not a JSON object.")

            analysis["_telemetry"] = telemetry

            print("[AI] Analysis completed successfully.")
            print(f"[AI] Actual model: {telemetry['actual_model']}")
            print(f"[AI] Input tokens: {telemetry['prompt_tokens']}")
            print(f"[AI] Output tokens: {telemetry['completion_tokens']}")
            print(f"[AI] Total tokens: {telemetry['total_tokens']}")
            print(f"[AI] Cost: {telemetry['cost']}")
            print(f"[AI] Duration: {telemetry['duration_seconds']} seconds")

            return analysis

        # Preserve information from unsuccessful HTTP responses.
        response.raise_for_status()

    except requests.exceptions.RequestException as error:

        response = getattr(error, "response", None)

        error_telemetry = {
            "status": "error",
            "timestamp_utc": utc_now(),
            "requested_model": model,
            "duration_seconds": round(
                time.perf_counter() - started, 3
            ),
            "http_status": (
                response.status_code if response is not None else None
            ),
            "error": str(error),
            "error_response": (
                response.text[:2000] if response is not None else None
            ),
            "rate_limit": {
                "limit": response.headers.get("X-RateLimit-Limit"),
                "remaining": response.headers.get("X-RateLimit-Remaining"),
                "reset": response.headers.get("X-RateLimit-Reset"),
            } if response is not None else {}
        }

        print(f"[AI ERROR] {error}")

        result = empty_analysis(
            "AI analysis failed. Check API configuration and execution logs."
        )
        result["_telemetry"] = error_telemetry

        return result

    except (ValueError, KeyError, TypeError, IndexError) as error:

        print(f"[AI ERROR] Response processing failed: {error}")

        result = empty_analysis(
            "AI returned an invalid or incomplete response."
        )

        # Keep token usage and cost if the API call itself succeeded.
        if telemetry:
            telemetry["status"] = "processing_error"
            telemetry["error"] = str(error)
        else:
            telemetry = {
                "status": "error",
                "timestamp_utc": utc_now(),
                "requested_model": model,
                "duration_seconds": round(
                    time.perf_counter() - started, 3
                ),
                "error": str(error)
            }

        result["_telemetry"] = telemetry

        return result
