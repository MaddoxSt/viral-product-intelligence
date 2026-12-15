# Viral Product Intelligence Agent

A free-tier Python research project that collects public trend leads, analyses them with an OpenRouter free model, stores reports in the repository, and can notify you through Telegram.

## What v1 does

- Google Trends public Trending Now RSS: US, UK, Germany and France.
- Hacker News public Algolia search API.
- Optional YouTube Data API search integration with a small sample of public comments.
- One batched OpenRouter AI analysis per run (rather than one request per item).
- JSON reports and CSV score history committed to the GitHub repository.
- Optional Telegram notification.
- Streamlit dashboard.
- GitHub Actions schedule: 07:00 and 19:00 Nepal time.

## Important limitations

This is a lead-discovery prototype, not a verified sales-intelligence platform. Google Trends search spikes do not prove product demand. Hacker News is technology/startup biased. YouTube search results include a small sample of public comments when the API permits it; this is not a complete comment archive or a full view-count analytics integration. TikTok and Reddit are not scraped: use approved APIs and comply with each platform's terms. Scores are heuristic and must be validated against real prices, suppliers, shipping, margins, and competition.

The workflow uses one AI request per run. OpenRouter free-model quotas and model availability can change; the code falls back to a non-AI report if no API key is configured, but it cannot classify products without AI.

## 1. Create the GitHub repository

1. Sign in at https://github.com.
2. Create a new repository named `viral-product-intelligence`.
3. Choose **Public** if you want to use GitHub Actions without consuming the private-repository Actions minutes allowance. Do not commit API keys or private information.
4. Upload the extracted project files, preserving the folder structure, or push them with Git.
5. Make sure the default branch is named `main`.

## 2. Add your OpenRouter key

1. Open https://openrouter.ai/keys and create/copy your API key.
2. In GitHub, open your repository → **Settings → Secrets and variables → Actions**.
3. Under **Repository secrets**, add:
   - Name: `OPENROUTER_API_KEY`
   - Value: your OpenRouter key
4. Never paste the key into Python source code or commit it to Git.

The default model is `openrouter/free`, which dynamically routes to an available free model. You can optionally set a specific free model ID in repository **Variables** as `OPENROUTER_MODEL`.

## 3. Enable the schedule

Open **Actions** in your repository and enable workflows if prompted. Open **Twice-daily product research** and choose **Run workflow** to test it.

The schedule is 01:15 and 13:15 UTC, corresponding to 07:00 and 19:00 Nepal time. GitHub scheduled workflows can be delayed during high load. Scheduled workflows run from the default branch.

## 4. Optional YouTube integration

1. Open https://console.cloud.google.com/.
2. Create a project and enable **YouTube Data API v3**.
3. Create an API key and restrict it to the YouTube Data API.
4. Add it to GitHub Actions secrets as `YOUTUBE_API_KEY`.

Without this key, the YouTube collector is skipped.

## 5. Optional Telegram notifications

1. In Telegram, talk to `@BotFather` and create a bot.
2. Copy the bot token.
3. Send your bot a message, then obtain your chat ID using the Telegram Bot API `getUpdates` method.
4. Add GitHub Actions secrets `TELEGRAM_BOT_TOKEN` and `TELEGRAM_CHAT_ID`.

## 6. Run locally (optional)

```bash
python -m venv .venv
# macOS/Linux:
source .venv/bin/activate
# Windows:
# .venv\\Scripts\\activate

pip install -r requirements.txt
cp .env.example .env
# Add your API key to .env
python run_research.py
streamlit run app.py
```

## 7. Free dashboard hosting

Deploy `app.py` from this GitHub repository using https://share.streamlit.io/. The dashboard reads the JSON and CSV files committed by the scheduled workflow.

## Project structure

```text
viral-product-intelligence/
├── .github/workflows/research.yml
├── src/
│   ├── sources/
│   │   ├── google_trends.py
│   │   ├── hackernews.py
│   │   └── youtube.py
│   ├── ai_analysis.py
│   ├── notify.py
│   └── storage.py
├── data/
├── reports/
├── app.py
├── run_research.py
├── requirements.txt
└── .env.example
```

## Next development milestones

1. Add historical trend velocity and product deduplication across runs.
2. Add approved Reddit API integration if access is granted.
3. Add permitted TikTok trend data collection.
4. Add product price, supplier, shipping and margin research.
5. Improve scoring with source diversity and evidence quality.
