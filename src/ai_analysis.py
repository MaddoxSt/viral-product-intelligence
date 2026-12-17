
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
        "limitations": [message],
    }


def get_telemetry():
    return {
        "timestamp": utc_now(),
        "status": "unknown",
        "requested_model": os.getenv("OPENROUTER_MODEL", "openrouter/free"),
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
        "cost": 0,
        "api_cost_usd": 0,
        "duration_seconds": 0,
        "rate_limit": {},
        "usage_available": False,
        "finish_reason": None,
        "batch_size": 0,
        "batches_attempted": 0,
        "batches_succeeded": 0,
        "batches_failed": 0,
        "items_received": 0,
        "items_analysed": 0,
        "items_skipped_by_limit": 0,
        "products_before_deduplication": 0,
        "products_after_deduplication": 0,
        "errors": [],
        "error": None,
    }


SYSTEM_PROMPT = """
You are a global consumer product intelligence analyst.

Identify specific physical consumer products with emerging commercial
potential in the USA, UK and Europe.

STRICT RULES:

1. Identify physical consumer products only.
2. Exclude software, apps, websites, SaaS, AI tools and digital services.
3. Exclude illegal, dangerous, counterfeit and regulated products.
4. Never invent sales figures, prices, search volumes or demand statistics.
5. Do not turn a general topic or company into a product.
6. Prefer specific product names or models.
7. Distinguish recent evidence from old information.
8. Do not assume popularity from a single mention.
9. Use only the supplied source item indices as evidence.
10. Opportunity scores are estimates, not measured probabilities.
11. Do not invent customer complaints or demand signals.
12. Return multiple distinct physical products when evidence supports them; aim for 8-15 useful candidates per batch when the supplied evidence permits it.
13. Do not return the same product under different names.
14. If evidence is weak, use a low confidence score.
15. Do not reject a real physical product merely because the article is about a launch, review, crowdfunding campaign or consumer trend.
16. Do not count software, services or a company itself as a physical product.

For every product, return:

- product_name
- category
- opportunity_score (integer 0-100)
- confidence (Low, Medium or High)
- competition_level (Low, Medium, High or Unknown)
- why_trending
- demand_signals (array)
- customer_pain_points (array)
- commercial_potential
- next_validation_steps (array)
- evidence_item_indices (array of source indices)

Scoring guide:
0-39: Weak opportunity
40-59: Moderate opportunity
60-79: Strong opportunity
80-100: Very strong opportunity

Do not give high scores without credible evidence.

Return valid JSON only:

{
  "market_summary": "Summary of findings",
  "products": [
    {
      "product_name": "Specific product name",
      "category": "Category",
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
"""


def safe_int(value, default=0):
    try:
        return int(value or 0)
    except (TypeError, ValueError):
        return default


def compact_item(index, item):
    return {
        "index": index,
        "source": item.get("source") or item.get("collector") or "Unknown",
        "region": item.get("region") or item.get("country"),
        "title": str(item.get("title") or "")[:350],
        "description": str(
            item.get("description")
            or item.get("summary")
            or item.get("content")
            or ""
        )[:900],
        "url": item.get("url") or item.get("link"),
        "published_at": (
            item.get("published_at")
            or item.get("published")
            or item.get("date")
        ),
        "engagement": item.get("engagement") or {},
    }


def parse_json_content(content):
    if isinstance(content, list):
        content = "".join(
            part.get("text", "")
            for part in content
            if isinstance(part, dict)
        )

    if not content:
        raise ValueError("AI provider returned an empty response.")

    content = str(content).strip()
    content = re.sub(
        r"^```(?:json)?\s*", "", content, flags=re.IGNORECASE
    )
    content = re.sub(r"\s*```$", "", content)

    result = json.loads(content)

    if not isinstance(result, dict):
        raise ValueError("AI response was not a JSON object.")

    if not isinstance(result.get("products", []), list):
        result["products"] = []

    if not isinstance(result.get("limitations", []), list):
        result["limitations"] = []

    return result


def normalise_name(name):
    name = str(name or "").lower().strip()
    name = re.sub(r"[^a-z0-9]+", " ", name)
    return re.sub(r"\s+", " ", name).strip()


def clean_product(product, valid_indices):
    if not isinstance(product, dict):
        return None

    name = str(product.get("product_name") or "").strip()

    if not name:
        return None

    evidence = product.get("evidence_item_indices", [])

    if not isinstance(evidence, list):
        evidence = []

    valid_evidence = []

    for value in evidence:
        try:
            index = int(value)
        except (TypeError, ValueError):
            continue

        if index in valid_indices and index not in valid_evidence:
            valid_evidence.append(index)

    # Products without traceable source evidence are rejected.
    if not valid_evidence:
        return None

    try:
        score = int(float(product.get("opportunity_score", 0)))
    except (TypeError, ValueError):
        score = 0

    result = dict(product)

    result["product_name"] = name
    result["opportunity_score"] = max(0, min(100, score))
    result["evidence_item_indices"] = valid_evidence

    for field in (
        "demand_signals",
        "customer_pain_points",
        "next_validation_steps",
    ):
        if not isinstance(result.get(field), list):
            result[field] = []

    return result


def merge_products(products):
    merged = {}

    confidence_rank = {
        "low": 1,
        "medium": 2,
        "high": 3,
    }

    for product in products:
        key = normalise_name(product.get("product_name"))

        if not key:
            continue

        if key not in merged:
            merged[key] = dict(product)
            continue

        current = merged[key]

        current["evidence_item_indices"] = sorted(set(
            current.get("evidence_item_indices", [])
            + product.get("evidence_item_indices", [])
        ))

        for field in (
            "demand_signals",
            "customer_pain_points",
            "next_validation_steps",
        ):
            combined = (
                current.get(field, [])
                + product.get(field, [])
            )

            unique = []
            seen = set()

            for value in combined:
                marker = str(value).strip().lower()

                if marker and marker not in seen:
                    seen.add(marker)
                    unique.append(value)

            current[field] = unique

        if product.get("opportunity_score", 0) > current.get(
            "opportunity_score", 0
        ):
            current["opportunity_score"] = product["opportunity_score"]

            for field in (
                "why_trending",
                "commercial_potential",
                "category",
                "competition_level",
            ):
                if product.get(field):
                    current[field] = product[field]

        old_confidence = str(
            current.get("confidence", "Low")
        ).lower()

        new_confidence = str(
            product.get("confidence", "Low")
        ).lower()

        if confidence_rank.get(new_confidence, 0) > confidence_rank.get(
            old_confidence, 0
        ):
            current["confidence"] = product.get("confidence")

    result = list(merged.values())

    result.sort(
        key=lambda product: (
            product.get("opportunity_score", 0),
            len(product.get("evidence_item_indices", [])),
        ),
        reverse=True,
    )

    return result


def analyse_batch(batch_items, api_key, model, timeout):
    payload = {
        "model": model,
        "messages": [
            {
                "role": "system",
                "content": SYSTEM_PROMPT,
            },
            {
                "role": "user",
                "content": (
                    "Analyse the following source items carefully. Extract every "
                    "distinct, specifically identifiable physical consumer product "
                    "supported by the article title or description. Aim for 8-15 "
                    "candidates if the evidence supports that many. One article may "
                    "mention multiple products. Reviews, product launches, product "
                    "roundups and crowdfunding launches are valid evidence leads. "
                    "Do not include software or services. Use exact source indices. "
                    "Never invent article evidence, sales, prices or demand metrics. "
                    "Keep each explanation concise.\n\n"
                    + json.dumps(batch_items, ensure_ascii=False)
                ),
            },
        ],
        "temperature": 0.15,
        "max_tokens": 8000,
        "response_format": {
            "type": "json_object",
        },
        "usage": {
            "include": True,
        },
    }

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
        "HTTP-Referer": os.getenv(
            "OPENROUTER_SITE_URL",
            "https://github.com",
        ),
        "X-Title": "Viral Product Intelligence",
    }

    # Free-model routing can be temporarily busy. Retry transient HTTP failures
    # with bounded backoff and honour Retry-After when supplied.
    last_error = None
    response = None
    data = None
    choices = None
    result = None

    for attempt in range(4):
        try:
            response = requests.post(
                OPENROUTER_URL,
                headers=headers,
                json=payload,
                timeout=timeout,
            )

            if response.status_code == 429 or response.status_code >= 500:
                if attempt < 3:
                    retry_after = response.headers.get("Retry-After")
                    try:
                        wait_seconds = float(retry_after)
                    except (TypeError, ValueError):
                        wait_seconds = min(20, 3 * (2 ** attempt))
                    wait_seconds = max(2, min(wait_seconds, 30))
                    print(
                        f"OpenRouter returned HTTP {response.status_code}; "
                        f"retrying in {wait_seconds:.0f}s "
                        f"(attempt {attempt + 1}/4)."
                    )
                    time.sleep(wait_seconds)
                    continue

            response.raise_for_status()
            data = response.json()
            choices = data.get("choices") or []

            if not choices:
                raise ValueError("OpenRouter returned no choices.")

            message = choices[0].get("message") or {}
            result = parse_json_content(message.get("content"))
            break

        except requests.RequestException as exc:
            last_error = exc
            if attempt < 3:
                wait_seconds = min(20, 3 * (2 ** attempt))
                print(
                    f"OpenRouter request failed; retrying in "
                    f"{wait_seconds}s (attempt {attempt + 1}/4): {exc}"
                )
                time.sleep(wait_seconds)
            else:
                raise
        except ValueError as exc:
            last_error = exc
            if attempt < 3:
                print("OpenRouter returned empty/invalid JSON; retrying in 3s.")
                time.sleep(3)
            else:
                raise
    else:
        raise last_error or ValueError("OpenRouter analysis failed.")

    if result is None:
        raise last_error or RuntimeError("OpenRouter returned no usable analysis.")

    usage = data.get("usage") or {}

    prompt_details = usage.get("prompt_tokens_details") or {}
    completion_details = usage.get("completion_tokens_details") or {}

    cost = usage.get("cost")

    if cost is None:
        cost = usage.get("total_cost")

    metadata = {
        "response_id": data.get("id"),
        "actual_model": data.get("model"),
        "provider": data.get("provider"),
        "http_status": response.status_code,
        "finish_reason": choices[0].get("finish_reason"),
        "prompt_tokens": safe_int(usage.get("prompt_tokens")),
        "completion_tokens": safe_int(usage.get("completion_tokens")),
        "total_tokens": safe_int(
            usage.get("total_tokens"),
            safe_int(usage.get("prompt_tokens"))
            + safe_int(usage.get("completion_tokens")),
        ),
        "cached_tokens": safe_int(
            prompt_details.get("cached_tokens")
        ),
        "reasoning_tokens": safe_int(
            completion_details.get("reasoning_tokens")
        ),
        "cost": cost,
        "usage_available": bool(usage),
        "rate_limit": {
            key: value
            for key, value in response.headers.items()
            if key.lower().startswith("x-ratelimit-")
        },
    }

    return result, metadata


def analyse_items(items):
    telemetry = get_telemetry()
    start_time = time.perf_counter()

    api_key = os.getenv("OPENROUTER_API_KEY")

    if not api_key:
        telemetry["status"] = "skipped"
        telemetry["error"] = "OPENROUTER_API_KEY is not configured."

        result = empty_analysis(
            "AI analysis skipped because the OpenRouter API key is missing."
        )

        result["_telemetry"] = telemetry
        return result

    if not items:
        telemetry["status"] = "skipped"
        telemetry["error"] = "No source items were collected."

        result = empty_analysis(
            "No research source items were available."
        )

        result["_telemetry"] = telemetry
        return result

    model = telemetry["requested_model"]

    # Product-news items are collected first. One compact batch reduces free-tier API calls.
    max_items = max(
        1,
        safe_int(os.getenv("MAX_ITEMS_FOR_AI", "50"), 100),
    )

    batch_size = max(
        1,
        safe_int(os.getenv("AI_BATCH_SIZE", "50"), 40),
    )

    timeout = max(
        30,
        safe_int(os.getenv("OPENROUTER_TIMEOUT", "180"), 180),
    )

    selected_items = items[:max_items]

    telemetry["items_received"] = len(items)
    telemetry["items_analysed"] = len(selected_items)
    telemetry["items_skipped_by_limit"] = max(
        0,
        len(items) - len(selected_items),
    )
    telemetry["batch_size"] = batch_size

    batches = [
        selected_items[i:i + batch_size]
        for i in range(0, len(selected_items), batch_size)
    ]

    all_products = []
    summaries = []
    limitations = []

    valid_indices = set(range(len(items)))

    for batch_number, batch in enumerate(batches, start=1):

        start_index = (batch_number - 1) * batch_size

        batch_items = [
            compact_item(start_index + offset, item)
            for offset, item in enumerate(batch)
        ]

        telemetry["batches_attempted"] += 1

        print(
            f"AI batch {batch_number}/{len(batches)}: "
            f"{len(batch_items)} source items"
        )

        try:
            batch_result, metadata = analyse_batch(
                batch_items,
                api_key,
                model,
                timeout,
            )

            telemetry["batches_succeeded"] += 1

            all_products.extend(batch_result.get("products", []))

            summary = batch_result.get("market_summary")

            if summary:
                summaries.append(str(summary))

            limitations.extend(
                str(value)
                for value in batch_result.get("limitations", [])
                if value
            )

            for field in (
                "prompt_tokens",
                "completion_tokens",
                "total_tokens",
                "cached_tokens",
                "reasoning_tokens",
            ):
                telemetry[field] += metadata.get(field, 0)

            telemetry["usage_available"] = (
                telemetry["usage_available"]
                or metadata.get("usage_available", False)
            )

            if metadata.get("cost") is not None:
                try:
                    telemetry["cost"] += float(metadata["cost"])
                    telemetry["api_cost_usd"] = telemetry["cost"]
                except (TypeError, ValueError):
                    pass

            for field in (
                "response_id",
                "actual_model",
                "provider",
                "http_status",
                "finish_reason",
            ):
                if metadata.get(field) is not None:
                    telemetry[field] = metadata[field]

            telemetry["rate_limit"].update(
                metadata.get("rate_limit", {})
            )

        except Exception as error:
            telemetry["batches_failed"] += 1

            message = (
                f"Batch {batch_number} failed: {str(error)[:1500]}"
            )

            telemetry["errors"].append(message)
            print(message)

    cleaned_products = []

    for product in all_products:
        cleaned = clean_product(product, valid_indices)

        if cleaned:
            cleaned_products.append(cleaned)

    telemetry["products_before_deduplication"] = len(cleaned_products)

    products = merge_products(cleaned_products)

    telemetry["products_after_deduplication"] = len(products)

    if telemetry["batches_succeeded"] == 0:

        telemetry["status"] = "error"
        telemetry["error"] = "; ".join(telemetry["errors"])

        analysis = empty_analysis(
            "All OpenRouter AI analysis batches failed."
        )

    else:

        if telemetry["batches_failed"]:
            telemetry["status"] = "partial_success"
        else:
            telemetry["status"] = "success"

        analysis = {
            "market_summary": " ".join(summaries)
            or "AI analysis completed.",
            "products": products,
            "limitations": list(dict.fromkeys(limitations)),
        }

        if telemetry["items_skipped_by_limit"]:
            analysis["limitations"].append(
                f'{telemetry["items_skipped_by_limit"]} items were not '
                "analysed because MAX_ITEMS_FOR_AI was reached."
            )

        if telemetry["errors"]:
            analysis["limitations"].append(
                "One or more AI batches failed. Check ai_telemetry.errors."
            )

    telemetry["duration_seconds"] = round(
        time.perf_counter() - start_time,
        3,
    )

    telemetry["input_tokens"] = telemetry["prompt_tokens"]
    telemetry["output_tokens"] = telemetry["completion_tokens"]

    if telemetry["errors"] and not telemetry["error"]:
        telemetry["error"] = "; ".join(telemetry["errors"])

    print(
        "AI execution:",
        json.dumps(telemetry, ensure_ascii=False),
    )

    analysis["_telemetry"] = telemetry

    return analysis
