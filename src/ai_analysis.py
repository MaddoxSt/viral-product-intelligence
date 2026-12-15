
import json
import os
import re
import time
from datetime import datetime, timezone

import requests


OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"


def utc_now():
    return datetime.now(timezone.utc).isoformat()


def empty_analysis(message):
    return {
        "market_summary": message,
        "products": [],
        "limitations": [message]
    }


def get_telemetry():
    return {
        "timestamp": utc_now(),
        "status": "unknown",
        "requested_model": os.getenv(
            "OPENROUTER_MODEL",
            "openrouter/free"
        ),
        "actual_model": None,
        "provider": None,
        "response_id": None,
        "http_status": None,
        "prompt_tokens": 0,
        "completion_tokens": 0,
        "input_tokens": 0,
        "output_tokens": 0,
        "total_tokens": 0,
        "cached_tokens": 0,
        "reasoning_tokens": 0,
        "cost": None,
        "api_cost_usd": None,
        "duration_seconds": 0,
        "rate_limit": {},
        "usage_available": False,
        "finish_reason": None,
        "error": None
    }


def analyse_items(items):

    telemetry = get_telemetry()
    start_time = time.perf_counter()

    api_key = os.getenv("OPENROUTER_API_KEY")

    if not api_key:

        telemetry["status"] = "skipped"
        telemetry["error"] = "OPENROUTER_API_KEY is not configured."

        telemetry["duration_seconds"] = round(
            time.perf_counter() - start_time,
            3
        )

        analysis = empty_analysis(
            "AI analysis skipped because the OpenRouter API key is missing."
        )

        analysis["_telemetry"] = telemetry
        return analysis

    if not items:

        telemetry["status"] = "skipped"
        telemetry["error"] = "No source items were collected."

        telemetry["duration_seconds"] = round(
            time.perf_counter() - start_time,
            3
        )

        analysis = empty_analysis(
            "No research source items were available for AI analysis."
        )

        analysis["_telemetry"] = telemetry
        return analysis

    model = telemetry["requested_model"]

    max_items = int(
        os.getenv("MAX_ITEMS_FOR_AI", "35")
    )

    compact_items = []

    for index, item in enumerate(items[:max_items]):

        compact_items.append({
            "index": index,
            "source": item.get("source"),
            "title": item.get("title"),
            "description": str(
                item.get("description", "")
            )[:700],
            "url": item.get("url"),
            "published_at": item.get("published_at"),
            "engagement": item.get("engagement")
        })

    system_prompt = """
You are a global consumer product intelligence analyst.

Your task is to identify emerging physical consumer products
with genuine commercial potential in the USA, UK and Europe.

IMPORTANT RULES:

1. Identify physical consumer products only.
2. Exclude software, apps, websites, AI tools and digital services.
3. Exclude illegal, dangerous, counterfeit and regulated products.
4. Never invent sales figures, prices, demand statistics or evidence.
5. Do not assume popularity from a single source.
6. Distinguish recent evidence from old information.
7. Prefer independent signals from multiple sources.
8. If evidence is weak, return fewer products.
9. Opportunity scores are heuristic estimates, not measured probabilities.
10. Do not treat old products as emerging trends without recent evidence.

Return valid JSON only.

Use this structure:

{
  "market_summary": "Summary of the research findings",
  "products": [
    {
      "product_name": "Product name",
      "category": "Product category",
      "opportunity_score": 0,
      "confidence": "Low",
      "competition_level": "Unknown",
      "why_trending": "Explanation",
      "demand_signals": [],
      "customer_pain_points": [],
      "commercial_potential": "Explanation",
      "next_validation_steps": [],
      "evidence_item_indices": []
    }
  ],
  "limitations": []
}

Scoring guide:
0-39: Weak opportunity
40-59: Moderate opportunity
60-79: Strong opportunity
80-100: Very strong opportunity

Only reference evidence using the supplied source item indices.
Do not manufacture evidence.
"""

    user_prompt = (
        "Analyse the following research sources and identify "
        "promising physical consumer products.\n\n"
        + json.dumps(
            compact_items,
            ensure_ascii=False
        )
    )

    payload = {
        "model": model,
        "messages": [
            {
                "role": "system",
                "content": system_prompt
            },
            {
                "role": "user",
                "content": user_prompt
            }
        ],
        "temperature": 0.2,
        "response_format": {
            "type": "json_object"
        },
        "usage": {
            "include": True
        }
    }

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
        "HTTP-Referer": os.getenv(
            "OPENROUTER_SITE_URL",
            "https://github.com"
        ),
        "X-Title": "Viral Product Intelligence"
    }

    try:

        response = requests.post(
            OPENROUTER_URL,
            headers=headers,
            json=payload,
            timeout=180
        )

        telemetry["http_status"] = response.status_code

        # Capture available rate-limit headers.

        for key, value in response.headers.items():

            if key.lower().startswith("x-ratelimit-"):
                telemetry["rate_limit"][key] = value

        response.raise_for_status()

        data = response.json()

        # --------------------------------------------------
        # API RESPONSE METADATA
        # --------------------------------------------------

        telemetry["response_id"] = data.get("id")
        telemetry["actual_model"] = data.get("model")

        provider_data = data.get("provider")

        telemetry["provider"] = (
            provider_data
            if isinstance(provider_data, str)
            else None
        )

        telemetry["finish_reason"] = (
            data.get("choices", [{}])[0].get("finish_reason")
        )

        # --------------------------------------------------
        # TOKEN AND COST METRICS
        # --------------------------------------------------

        usage = data.get("usage", {}) or {}

        telemetry["usage_available"] = bool(usage)

        telemetry["prompt_tokens"] = usage.get(
            "prompt_tokens",
            0
        )

        telemetry["completion_tokens"] = usage.get(
            "completion_tokens",
            0
        )

        telemetry["input_tokens"] = telemetry["prompt_tokens"]
        telemetry["output_tokens"] = telemetry["completion_tokens"]

        telemetry["total_tokens"] = usage.get(
            "total_tokens",
            telemetry["prompt_tokens"]
            + telemetry["completion_tokens"]
        )

        prompt_details = usage.get(
            "prompt_tokens_details",
            {}
        ) or {}

        completion_details = usage.get(
            "completion_tokens_details",
            {}
        ) or {}

        telemetry["cached_tokens"] = prompt_details.get(
            "cached_tokens",
            0
        )

        telemetry["reasoning_tokens"] = completion_details.get(
            "reasoning_tokens",
            0
        )

        cost = usage.get("cost")

        if cost is None:
            cost = usage.get("total_cost")

        telemetry["cost"] = cost
        telemetry["api_cost_usd"] = cost

        # --------------------------------------------------
        # EXTRACT AI RESPONSE
        # --------------------------------------------------

        content = (
            data.get("choices", [{}])[0]
            .get("message", {})
            .get("content")
        )

        if isinstance(content, list):

            content = "".join(
                part.get("text", "")
                for part in content
                if isinstance(part, dict)
            )

        if not content:

            raise ValueError(
                "The AI provider returned an empty response."
            )

        content = str(content).strip()

        # Remove Markdown code fences if present.

        content = re.sub(
            r"^```(?:json)?\s*",
            "",
            content,
            flags=re.IGNORECASE
        )

        content = re.sub(
            r"\s*```$",
            "",
            content
        )

        result = json.loads(content)

        if not isinstance(result, dict):
            raise ValueError(
                "AI response did not contain a JSON object."
            )

        result.setdefault(
            "market_summary",
            "No market summary was provided."
        )

        result.setdefault("products", [])
        result.setdefault("limitations", [])

        if not isinstance(result["products"], list):
            result["products"] = []

        if not isinstance(result["limitations"], list):
            result["limitations"] = []

        telemetry["status"] = "success"

        return_analysis = result

    except requests.exceptions.HTTPError as error:

        telemetry["status"] = "error"

        try:
            error_body = response.text[:2000]
        except Exception:
            error_body = str(error)

        telemetry["error"] = (
            f"HTTP error: {error}. Response: {error_body}"
        )

        print(telemetry["error"])

        return_analysis = empty_analysis(
            "OpenRouter API request failed."
        )

    except requests.exceptions.RequestException as error:

        telemetry["status"] = "error"
        telemetry["error"] = (
            f"Network/API request error: {error}"
        )

        print(telemetry["error"])

        return_analysis = empty_analysis(
            "Could not connect to OpenRouter."
        )

    except (ValueError, KeyError, IndexError, TypeError) as error:

        telemetry["status"] = "error"
        telemetry["error"] = (
            f"AI response processing error: {error}"
        )

        print(telemetry["error"])

        return_analysis = empty_analysis(
            "The AI response could not be processed."
        )

    except Exception as error:

        telemetry["status"] = "error"
        telemetry["error"] = str(error)

        print(f"Unexpected AI analysis error: {error}")

        return_analysis = empty_analysis(
            "An unexpected AI analysis error occurred."
        )

    finally:

        telemetry["duration_seconds"] = round(
            time.perf_counter() - start_time,
            3
        )

    print(
        "AI execution:",
        json.dumps(telemetry, ensure_ascii=False)
    )

    return_analysis["_telemetry"] = telemetry

    return return_analysis
