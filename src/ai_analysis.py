import json
import os
import re
import requests

SYSTEM_PROMPT = """
You are a careful commercial trend research analyst. Identify physical consumer
products only. Consider all categories, but exclude illegal, dangerous, counterfeit,
regulated, or otherwise restricted goods. Do not invent sales, view counts, prices,
growth rates, suppliers, or evidence. Treat each source item as a lead, not proof.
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
Only include a product if a source item supports it. Prefer concrete products over
generic topics. Do not mistake a search spike or a tech discussion for confirmed
purchase demand. Include evidence_item_indices referencing the supplied items.
"""

def analyse_items(items):
    api_key = os.getenv("OPENROUTER_API_KEY")
    if not api_key:
        print("[AI] no OPENROUTER_API_KEY; using non-AI lead list")
        return {
            "products": [],
            "market_summary": "AI analysis was skipped because OPENROUTER_API_KEY is not configured.",
            "limitations": ["Configure OpenRouter to classify and score product leads."]
        }

    limit = int(os.getenv("MAX_ITEMS_FOR_AI", "35"))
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
    response = requests.post(
        "https://openrouter.ai/api/v1/chat/completions",
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "HTTP-Referer": "https://github.com/",
            "X-Title": "Viral Product Intelligence Agent",
        },
        json={
            "model": model,
            "temperature": 0.2,
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": json.dumps(compact, ensure_ascii=False)}
            ],
        },
        timeout=120,
    )
    response.raise_for_status()
    content = response.json()["choices"][0]["message"]["content"]
    # Handle occasional fenced JSON responses.
    content = re.sub(r"^```(?:json)?\s*|\s*```$", "", content.strip(), flags=re.I)
    return json.loads(content)
