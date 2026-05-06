# NeuralPulse — Real-Time AI Intelligence Dashboard

NeuralPulse is a personal AI research assistant that keeps you up to date with what is happening in the AI world — without you having to visit multiple sites manually. You type a question like *"What are the hottest AI papers this week?"* in a terminal, and NeuralPulse fetches live data from Hugging Face, ArXiv, and GitHub, analyses it with Google Gemini, and streams the result straight into a web dashboard you can read in your browser.

It is built for developers, researchers, and AI enthusiasts who want a single place to monitor trending models, new research papers, popular datasets, and community activity — all updated in real time.

> **Track the fast-moving AI world in real time.**
> Powered by Hugging Face · ArXiv · Papers With Code · Google Gemini 2.5 Flash

NeuralPulse is a full-stack AI intelligence system with four layers:

| Layer | Component | Purpose |
|-------|-----------|---------|
| 🔌 **MCP Server** | `mcp_server.py` | 15 tools exposing HF, ArXiv, PWC & Gemini APIs + CRUD on local JSON |
| 🌐 **Web Dashboard** | `dashboard/` | Flask REST API + premium dark-mode SPA with live charts and Gemini panel |
| 🤖 **Terminal Agent** | `agent.py` | Interactive REPL — asks a prompt, fetches data, analyses with Gemini, pushes result to the dashboard via SSE |
| 🧩 **Chrome Extension** | `chrome-extension/` | Mini popup with live stats; badge shows today's ArXiv paper count |

---

## Quick Start

### 1. Install dependencies
```bash
pip install -r requirements.txt
```

### 2. Set your Gemini API key
```bash
copy .env.example .env      # Windows
# cp .env.example .env      # macOS / Linux
```
Edit `.env`:
```
GEMINI_API_KEY=your_key_here
```
Get a free key at https://aistudio.google.com/apikey

### 3. Start the NeuralPulse dashboard
```bash
python run_dashboard.py
```
Open **http://localhost:5000** in your browser.

### 4. Run the interactive terminal agent (separate terminal)
```bash
python agent.py
```
Type any question about the AI world and watch the result stream live into the dashboard's **Agent Live Feed** panel.

### 5. Register the MCP server with Claude Desktop
Copy `claude_desktop_config.json` into your Claude Desktop config:

**Windows:** `%APPDATA%\Claude\claude_desktop_config.json`

Update `YOUR_GEMINI_API_KEY_HERE` and the absolute path to `mcp_server.py`.

### 6. Load the Chrome Extension
1. Open Chrome → `chrome://extensions/`
2. Enable **Developer mode**
3. Click **Load unpacked** → select the `chrome-extension/` folder

> The extension requires the dashboard to be running on `http://localhost:5000`.

---

## Sample Prompts

### Terminal Agent (`python agent.py`)

Type these at the `You:` prompt to see NeuralPulse in action:

```
What are the top trending AI models right now?
```
```
Summarise the latest large language model research from the past 48 hours
```
```
What is happening in multimodal AI and vision-language models?
```
```
Which AI papers are getting the most GitHub attention this week?
```
```
Give me a full briefing on today's AI landscape — models, papers, and datasets
```
```
What are the hottest research topics in NLP and machine learning right now?
```
```
Compare the most downloaded Hugging Face models and explain what use cases they serve
```
```
What breakthroughs in AI safety and alignment are researchers publishing about?
```

---

### MCP Tools (Claude Desktop)

Paste any of these into Claude with the MCP server connected:

#### Quick single-source queries
```
Use get_huggingface_trending_models to fetch the top 15 models and tell me which 
pipeline types are most popular right now.
```
```
Use get_arxiv_papers with query="vision transformer" and hours_back=72 to find 
the most recent vision model research.
```
```
Use get_papers_with_code_trending to get the top 10 papers and tell me which 
ones have the most GitHub stars.
```

#### Full intelligence report (uses all tools)
```
You are an AI trends researcher. Perform the following steps completely:

1. Use get_huggingface_trending_models(limit=10) to fetch trending models.
2. Use get_arxiv_papers(query="large language model", hours_back=48) for recent papers.
3. Use get_papers_with_code_trending(limit=5) for the top trending research.
4. Use get_huggingface_trending_datasets(limit=5) for trending datasets.
5. Use analyze_with_gemini to analyse all the above data together and answer:
   "What are the 5 most impactful AI trends right now?
    Which model architectures are dominating?
    What research areas are seeing the most activity?"
6. Use save_data to store the full analysis as "ai_daily_report.json"
   with category="analysis" and description="Daily AI intelligence report".
7. Use get_dashboard_url and tell me to open it to see the dashboard.

Summarise the top 3 insights you found.
```

#### CRUD workflow
```
Use save_data to save a note called "watchlist.json" with this content:
{"models": ["meta-llama/Llama-3", "mistralai/Mixtral"], "reason": "tracking for fine-tuning"}
Then use read_data("watchlist.json") to confirm it saved correctly.
Then use list_data() to show me all my saved files.
```

---

## MCP Tools Reference

| Tool | Description |
|------|-------------|
| `get_huggingface_trending_models(limit)` | Top HF models sorted by downloads — likes, pipeline, tags |
| `get_huggingface_trending_datasets(limit)` | Top HF datasets sorted by downloads |
| `get_arxiv_papers(query, max_results, hours_back)` | Recent cs.AI / cs.LG / cs.CL papers |
| `get_arxiv_papers_per_hour(category, days_back)` | Hourly submission rate for a category |
| `get_papers_with_code_trending(limit)` | Papers sorted by GitHub stars |
| `get_papers_with_code_benchmarks(task, limit)` | AI benchmark leaderboard results |
| `analyze_with_gemini(content, question)` | Gemini 2.5 Flash analysis of any content |
| `get_ai_trends_summary()` | Combined snapshot from all data sources |
| `save_data(filename, content, category, description)` | **CREATE** a local JSON file |
| `read_data(filename)` | **READ** a saved file |
| `update_data(filename, content, description)` | **UPDATE** a saved file |
| `delete_data(filename)` | **DELETE** a saved file |
| `list_data(category?)` | **LIST** all saved files (optionally filter by category) |
| `search_data(query)` | **SEARCH** across all file contents |
| `get_dashboard_url()` | Returns `http://localhost:5000` |

---

## Dashboard Sections

| Section | What you see |
|---------|-------------|
| **Overview** | 4 stat cards (models, papers, datasets, reports) + bar chart (top 10 model downloads) + doughnut chart (pipeline distribution) |
| **HF Models** | Filterable table — rank badges, model links, pipeline tags, likes & downloads |
| **Datasets** | Top HF datasets with ranks, download counts, tags |
| **ArXiv Papers** | Searchable table — titles, authors, abstract preview, category pills |
| **Papers w/ Code** | Papers with ⭐ GitHub star counts and ArXiv links |
| **Gemini Analysis** | Paste any data, ask any question, get markdown analysis |
| **Agent Live Feed** | SSE-powered panel — terminal agent results stream in automatically; saved reports listed on the side |
| **File Manager** | Full CRUD UI — create, view, edit, delete local JSON files |

---

## Architecture

```
┌──────────────────────────────────────────────────────────┐
│              Claude Desktop / LLM Agent                  │
│  Uses MCP tools: fetch data, analyse, CRUD ./data/       │
└─────────────────────┬────────────────────────────────────┘
                      │ stdio  (MCP protocol)
                      ▼
┌──────────────────────────────────────────────────────────┐
│              MCP Server  (mcp_server.py)                 │
│  15 tools via FastMCP · Writes JSON to ./data/           │
└─────────────────────┬────────────────────────────────────┘
                      │ reads ./data/ + HTTP
                      ▼
┌──────────────────────────────────────────────────────────┐
│       NeuralPulse Dashboard  (dashboard/app.py)          │
│                                                          │
│  Flask REST API                                          │
│  GET  /api/trending-models   GET  /api/trending-datasets │
│  GET  /api/arxiv             GET  /api/papers-with-code  │
│  POST /api/analyze           CRUD /api/files/<name>      │
│  POST /api/agent-result      GET  /api/agent-stream (SSE)│
│                                                          │
│  Web UI: Inter + JetBrains Mono · Bootstrap 5.3          │
│          Chart.js 4.4 · marked.js  · dark premium theme  │
│  http://localhost:5000                                   │
└──────────┬───────────────────────────┬───────────────────┘
           │ SSE push                  │ HTTP
           ▼                           ▼
┌─────────────────────┐   ┌──────────────────────────────┐
│  Terminal Agent     │   │  Chrome Extension            │
│  (agent.py)         │   │  (chrome-extension/)         │
│  Interactive REPL   │   │  Popup · badge · service     │
│  Gemini planning    │   │  worker alarm every 10 min   │
│  → POST agent-result│   │  Links to dashboard          │
└─────────────────────┘   └──────────────────────────────┘
```

---

## Data Sources & APIs

| Source | Endpoint | What NeuralPulse tracks |
|--------|----------|------------------------|
| Hugging Face | `huggingface.co/api/models?sort=downloads` | Top models — pipeline, likes, downloads, tags |
| Hugging Face | `huggingface.co/api/datasets?sort=downloads` | Top datasets |
| ArXiv | `export.arxiv.org/api/query` | cs.AI · cs.LG · cs.CL — last 48 h window |
| Papers With Code | `paperswithcode.com/api/v1/papers/` | Trending by GitHub stars + benchmark results |
| Google Gemini | `gemini-2.5-flash-preview-04-17` | AI-powered analysis of any fetched data |

---

## Technology Stack

| Layer | Stack |
|-------|-------|
| MCP framework | `mcp[cli]` — FastMCP, stdio transport |
| AI model | Google Gemini 3 Flash (`google-genai` SDK) |
| Backend | Flask 3 + Flask-CORS, Python 3.13 |
| Frontend | Bootstrap 5.3.2 · Bootstrap Icons 1.11.3 · Chart.js 4.4.2 · marked.js 11.2.0 |
| Fonts | Inter (UI) + JetBrains Mono (code/numbers) via Google Fonts |
| Live streaming | Server-Sent Events (SSE) — 1 s polling, 15 s heartbeat |
| Storage | Local JSON files in `./data/` with `_index.json` metadata |
| Chrome extension | Manifest V3 — service worker, popup, badge API |

---

## File Structure

```
assgin4/
├── mcp_server.py               ← MCP server with 15 tools
├── agent.py                    ← Interactive terminal agent (REPL)
├── run_dashboard.py            ← Dashboard launcher
├── generate_icons.py           ← PNG icon generator (no Pillow needed)
├── requirements.txt
├── .env / .env.example         ← GEMINI_API_KEY
├── claude_desktop_config.json  ← Claude Desktop MCP registration
├── data/                       ← CRUD storage (created at runtime)
│   └── _index.json             ← File metadata index
├── dashboard/
│   ├── app.py                  ← Flask REST API (13 endpoints + SSE)
│   ├── templates/
│   │   └── index.html          ← NeuralPulse SPA
│   └── static/
│       ├── css/style.css       ← Premium dark-mode design system
│       └── js/dashboard.js     ← Data fetching, charts, CRUD, SSE
└── chrome-extension/
    ├── manifest.json           ← Manifest V3
    ├── popup.html / popup.js   ← Mini stats popup
    ├── background.js           ← Service worker (10-min alarm)
    └── icons/                  ← icon16/48/128.png
```

---

## Environment Variables

| Variable | Required | Description |
|----------|----------|-------------|
| `GEMINI_API_KEY` | ✅ Yes | Google AI Studio key — used by dashboard, MCP server, and terminal agent |

---

## Troubleshooting

| Problem | Fix |
|---------|-----|
| `429 RESOURCE_EXHAUSTED` from Gemini | You've hit the free-tier rate limit. Wait a minute and retry, or upgrade your quota. |
| HF / ArXiv read timeout | Hugging Face and ArXiv can be slow. All endpoints now retry up to 2 times with 30 s timeout. If it keeps timing out, try again in a few seconds. |
| HF API returns 400 | The `sort=trending` parameter was removed by HF. All endpoints now use `sort=downloads`. ✅ Already fixed. |
| Chrome extension "Could not load icon" | Run `python generate_icons.py` to regenerate the PNG icons in `chrome-extension/icons/`. |
| Dashboard shows old content after edit | Flask template cache. Restart `run_dashboard.py`. |
| Agent Feed panel stays empty | Make sure `python agent.py` is running in a separate terminal and the dashboard is on port 5000. |
