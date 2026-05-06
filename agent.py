"""
AI World Tracker — Interactive Terminal Agent
─────────────────────────────────────────────
Usage:
    python agent.py

The agent:
  1. Asks you for a natural-language query in the terminal
  2. Decides which data sources to hit (HF / ArXiv / Papers With Code)
  3. Fetches live data
  4. Analyses everything with Gemini
  5. Saves the result to ./data/ via the dashboard REST API (CRUD)
  6. Pushes the result to the Prefab dashboard UI via SSE so it appears
     live in the "Agent Live Feed" panel without refreshing
"""

import json
import os
import sys
import datetime
import time
import requests
import xml.etree.ElementTree as ET
from pathlib import Path
from dotenv import load_dotenv
from google import genai as google_genai

# ─────────────────────────── Bootstrap ───────────────────────────────────
load_dotenv()

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
DASHBOARD_URL  = os.getenv("DASHBOARD_URL", "http://localhost:5000").rstrip("/")
DATA_DIR       = Path(__file__).parent / "data"
DATA_DIR.mkdir(exist_ok=True)


def _fetch(url, params=None, headers=None, timeout=30, retries=2):
    """GET with automatic retry on timeout / connection error."""
    last_exc = None
    for attempt in range(retries + 1):
        try:
            resp = requests.get(url, params=params, headers=headers, timeout=timeout)
            if resp.status_code < 500:
                return resp
            last_exc = Exception(f"HTTP {resp.status_code}")
        except (requests.exceptions.Timeout, requests.exceptions.ConnectionError) as exc:
            last_exc = exc
        if attempt < retries:
            time.sleep(1.5 * (attempt + 1))
    raise last_exc

if not GEMINI_API_KEY:
    print("\n[ERROR] GEMINI_API_KEY is not set.\n"
          "        Copy .env.example → .env and add your key.\n")
    sys.exit(1)

gemini = google_genai.Client(api_key=GEMINI_API_KEY)

# ─────────────────────────── Colour helpers ───────────────────────────────
RESET  = "\033[0m"
BOLD   = "\033[1m"
CYAN   = "\033[96m"
GREEN  = "\033[92m"
YELLOW = "\033[93m"
RED    = "\033[91m"
DIM    = "\033[2m"

def c(text, colour): return f"{colour}{text}{RESET}"
def banner():
    print(c("""
╔══════════════════════════════════════════════════════════╗
║          NeuralPulse — Interactive Agent             ║
║  Data: Hugging Face · ArXiv · Papers With Code           ║
║  Analysis: Gemini 3 Flash  |  UI: NeuralPulse Dashboard       ║
╚══════════════════════════════════════════════════════════╝""", CYAN))
    print(c(f"  Dashboard → {DASHBOARD_URL}", DIM))
    print()

# ─────────────────────────── Data fetchers ───────────────────────────────

def fetch_hf_models(limit: int = 8) -> dict:
    print(c("  → Fetching Hugging Face trending models…", DIM))
    resp = _fetch(
        "https://huggingface.co/api/models",
        params={"sort": "downloads", "limit": limit, "direction": -1},
        timeout=30,
    )
    resp.raise_for_status()
    raw = resp.json()
    models = [
        {
            "id":           m.get("id", ""),
            "likes":        m.get("likes", 0),
            "downloads":    m.get("downloads", 0),
            "pipeline_tag": m.get("pipeline_tag", "unknown"),
            "tags":         m.get("tags", [])[:5],
        }
        for m in raw[:limit]
    ]
    return {"source": "Hugging Face Models", "models": models}


def fetch_hf_datasets(limit: int = 5) -> dict:
    print(c("  → Fetching Hugging Face trending datasets…", DIM))
    resp = _fetch(
        "https://huggingface.co/api/datasets",
        params={"sort": "downloads", "limit": limit, "direction": -1},
        timeout=30,
    )
    resp.raise_for_status()
    raw = resp.json()
    datasets = [
        {"id": d.get("id", ""), "likes": d.get("likes", 0), "downloads": d.get("downloads", 0)}
        for d in raw[:limit]
    ]
    return {"source": "Hugging Face Datasets", "datasets": datasets}


def fetch_arxiv(query: str = "large language model", max_results: int = 10, hours_back: int = 48) -> dict:
    print(c(f"  → Fetching ArXiv papers (query='{query}', last {hours_back}h)…", DIM))
    url = "http://export.arxiv.org/api/query"
    params = {
        "search_query": f"(cat:cs.AI OR cat:cs.LG OR cat:cs.CL) AND all:{query}",
        "start": 0,
        "max_results": max_results,
        "sortBy": "submittedDate",
        "sortOrder": "descending",
    }
    resp = _fetch(url, params=params, timeout=25)
    resp.raise_for_status()

    ns = {"atom": "http://www.w3.org/2005/Atom"}
    root = ET.fromstring(resp.content)
    cutoff = datetime.datetime.utcnow() - datetime.timedelta(hours=hours_back)

    papers = []
    for entry in root.findall("atom:entry", ns):
        pub_str = entry.findtext("atom:published", "", ns)
        try:
            pub_dt = datetime.datetime.fromisoformat(
                pub_str.replace("Z", "+00:00")
            ).replace(tzinfo=None)
            if pub_dt < cutoff:
                continue
        except Exception:
            pass

        authors = [a.findtext("atom:name", "", ns) for a in entry.findall("atom:author", ns)]
        papers.append({
            "title":      (entry.findtext("atom:title", "", ns) or "").strip(),
            "authors":    authors[:3],
            "published":  pub_str,
            "summary":    (entry.findtext("atom:summary", "", ns) or "").strip()[:400],
            "link":       entry.findtext("atom:id", "", ns),
            "categories": [c.get("term", "") for c in entry.findall("atom:category")][:4],
        })

    return {"source": "ArXiv", "query": query, "papers": papers}


def fetch_pwc(limit: int = 5) -> dict:
    """Papers With Code's API no longer returns JSON; use GitHub Search instead."""
    print(c("  → Fetching trending AI/ML repos from GitHub…", DIM))
    resp = _fetch(
        "https://api.github.com/search/repositories",
        params={
            "q": "arxiv machine-learning deep-learning stars:>200",
            "sort": "stars",
            "order": "desc",
            "per_page": min(limit, 30),
        },
        headers={"Accept": "application/vnd.github+json"},
        timeout=20,
    )
    resp.raise_for_status()
    data = resp.json()
    papers = []
    for item in data.get("items", [])[:limit]:
        desc = (item.get("description") or "")
        homepage = (item.get("homepage") or "")
        arxiv_id = ""
        for text in [desc, homepage]:
            for part in text.split():
                if "arxiv.org/abs/" in part:
                    arxiv_id = part.split("arxiv.org/abs/")[-1].strip("./)")
                    break
            if arxiv_id:
                break
        papers.append({
            "title":        item.get("name", "").replace("-", " ").replace("_", " ").title(),
            "abstract":     desc[:300] or "No description provided.",
            "github_stars": item.get("stargazers_count", 0),
            "published":    (item.get("created_at") or "")[:10],
            "arxiv_id":     arxiv_id,
            "repo_url":     item.get("html_url", ""),
        })
    return {"source": "GitHub (AI/ML paper repos)", "papers": papers}


# ─────────────────────────── Planner (Gemini decides) ────────────────────

PLANNER_SYSTEM = """\
You are an AI research assistant planning tool calls.
Given a user query, decide which data sources to fetch.
Respond with ONLY a JSON object — no markdown fences — like:
{
  "fetch_hf_models":   true,
  "fetch_hf_datasets": false,
  "fetch_arxiv":       true,
  "arxiv_query":       "transformer architecture",
  "fetch_pwc":         true,
  "rationale":         "one-line reason"
}
"""

def plan(user_prompt: str) -> dict:
    print(c("  → Planning with Gemini…", DIM))
    resp = gemini.models.generate_content(
        model="gemini-3-flash-preview",
        contents=f"User query: {user_prompt}\n\nDecide which sources to fetch.",
        config={"system_instruction": PLANNER_SYSTEM},
    )
    text = resp.text.strip()
    # strip ```json fences if model adds them
    if text.startswith("```"):
        text = text.split("```")[1]
        if text.startswith("json"):
            text = text[4:]
    return json.loads(text)


# ─────────────────────────── Main pipeline ───────────────────────────────

def run_agent(user_prompt: str) -> None:
    timestamp = datetime.datetime.utcnow().isoformat()
    print()

    # 1. Plan
    try:
        plan_result = plan(user_prompt)
        print(c(f"  Plan: {plan_result.get('rationale', '')}", YELLOW))
    except Exception as exc:
        print(c(f"  [planner error] {exc} — fetching all sources", RED))
        plan_result = {
            "fetch_hf_models": True, "fetch_hf_datasets": True,
            "fetch_arxiv": True, "arxiv_query": user_prompt,
            "fetch_pwc": True,
        }

    # 2. Fetch data sources according to plan
    collected: dict = {"user_query": user_prompt, "timestamp": timestamp, "sources": {}}

    try:
        if plan_result.get("fetch_hf_models", True):
            collected["sources"]["huggingface_models"] = fetch_hf_models()
    except Exception as exc:
        collected["sources"]["huggingface_models"] = {"error": str(exc)}

    try:
        if plan_result.get("fetch_hf_datasets", False):
            collected["sources"]["huggingface_datasets"] = fetch_hf_datasets()
    except Exception as exc:
        collected["sources"]["huggingface_datasets"] = {"error": str(exc)}

    try:
        if plan_result.get("fetch_arxiv", True):
            arxiv_q = plan_result.get("arxiv_query") or user_prompt
            collected["sources"]["arxiv"] = fetch_arxiv(query=arxiv_q)
    except Exception as exc:
        collected["sources"]["arxiv"] = {"error": str(exc)}

    try:
        if plan_result.get("fetch_pwc", True):
            collected["sources"]["papers_with_code"] = fetch_pwc()
    except Exception as exc:
        collected["sources"]["papers_with_code"] = {"error": str(exc)}

    # 3. Analyse with Gemini
    print(c("  → Analysing with Gemini 3 Flash Preview…", DIM))
    data_text = json.dumps(collected["sources"], indent=2)[:12000]  # stay within token budget
    analysis_prompt = (
        f"User question: {user_prompt}\n\n"
        f"Live data collected:\n{data_text}\n\n"
        "Provide a clear, structured analysis with:\n"
        "- A direct answer to the user's question\n"
        "- Key findings with bullet points\n"
        "- Any notable trends or patterns\n"
        "- Recommended next steps or resources\n"
        "Use Markdown formatting."
    )
    analysis_resp = gemini.models.generate_content(
        model="gemini-3-flash-preview",
        contents=analysis_prompt,
    )
    analysis_text = analysis_resp.text
    collected["analysis"] = analysis_text

    # 4. Print analysis to terminal
    print()
    print(c("─" * 60, CYAN))
    print(c("  GEMINI ANALYSIS", BOLD + CYAN))
    print(c("─" * 60, CYAN))
    print(analysis_text)
    print(c("─" * 60, CYAN))

    # 5. Save to file (CRUD via dashboard REST API)
    safe_q = "".join(c for c in user_prompt[:30] if c.isalnum() or c in " _-").strip().replace(" ", "_")
    date_str = datetime.datetime.utcnow().strftime("%Y%m%d_%H%M%S")
    filename = f"agent_{date_str}_{safe_q}.json"

    payload = {
        "filename":    filename,
        "content":     json.dumps(collected, indent=2, ensure_ascii=False),
        "category":    "analysis",
        "description": f"Agent query: {user_prompt[:80]}",
    }

    try:
        r = requests.post(f"{DASHBOARD_URL}/api/files", json=payload, timeout=5)
        if r.status_code in (200, 201):
            print(c(f"\n  [✓] Saved to dashboard files as '{filename}'", GREEN))
        else:
            print(c(f"\n  [!] Dashboard save returned {r.status_code}", YELLOW))
    except Exception as exc:
        print(c(f"\n  [!] Could not save to dashboard ({exc}). Writing locally…", YELLOW))
        (DATA_DIR / filename).write_text(
            json.dumps(collected, indent=2, ensure_ascii=False), encoding="utf-8"
        )

    # 6. Push to Prefab UI live feed (SSE trigger)
    push_payload = {
        "query":     user_prompt,
        "analysis":  analysis_text,
        "filename":  filename,
        "timestamp": timestamp,
        "sources":   list(collected["sources"].keys()),
    }
    try:
        requests.post(f"{DASHBOARD_URL}/api/agent-result", json=push_payload, timeout=5)
        print(c(f"  [✓] Result pushed to Prefab dashboard live feed", GREEN))
        print(c(f"      Open: {DASHBOARD_URL}  (Agent Live Feed panel)", DIM))
    except Exception as exc:
        print(c(f"  [!] Push to UI failed ({exc}). Dashboard may not be running.", YELLOW))
        print(c(f"      Start it with: python run_dashboard.py", DIM))

    print()


# ─────────────────────────── REPL ────────────────────────────────────────

def main():
    banner()
    print(c("  Type a question about the AI world and press Enter.", BOLD))
    print(c("  The agent will fetch live data, analyse it with Gemini,", DIM))
    print(c("  save the result, and push it to the Prefab dashboard UI.", DIM))
    print(c("  Type 'quit' or Ctrl-C to exit.\n", DIM))

    while True:
        try:
            user_input = input(c("  You › ", BOLD + CYAN)).strip()
        except (KeyboardInterrupt, EOFError):
            print(c("\n\n  Goodbye!\n", DIM))
            break

        if not user_input:
            continue
        if user_input.lower() in ("quit", "exit", "q"):
            print(c("\n  Goodbye!\n", DIM))
            break

        try:
            run_agent(user_input)
        except Exception as exc:
            print(c(f"\n  [ERROR] {exc}\n", RED))


if __name__ == "__main__":
    main()
