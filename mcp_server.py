"""
AI World Tracker - MCP Server
Tracks the fast-moving AI world in real time using:
- Hugging Face API (trending models & datasets)
- ArXiv API (recent AI paper submissions)
- Papers With Code API (trending research)
- Google Gemini API (AI-powered analysis)

CRUD operations are performed on local JSON files in the ./data/ directory.
"""

import json
import os
import datetime
import requests
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Optional
from mcp.server.fastmcp import FastMCP
from google import genai as google_genai
from dotenv import load_dotenv

load_dotenv()

# ─────────────────────────── Configuration ────────────────────────────────
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
DATA_DIR = Path(__file__).parent / "data"
DATA_DIR.mkdir(exist_ok=True)

# Initialize Gemini
gemini_client = None
if GEMINI_API_KEY:
    gemini_client = google_genai.Client(api_key=GEMINI_API_KEY)

# Initialize MCP server
mcp = FastMCP("AI World Tracker")


# ═══════════════════════════════════════════════════════════════════════════
# HUGGING FACE TOOLS
# ═══════════════════════════════════════════════════════════════════════════

@mcp.tool()
def get_huggingface_trending_models(limit: int = 10) -> str:
    """
    Fetch trending AI models from Hugging Face.
    Returns model ID, likes, downloads, pipeline tag, and tags.
    """
    try:
        url = "https://huggingface.co/api/models"
        params = {"sort": "downloads", "limit": limit, "direction": -1}
        resp = requests.get(url, params=params, timeout=15)
        resp.raise_for_status()
        raw = resp.json()

        models = []
        for m in raw[:limit]:
            models.append({
                "id": m.get("id", ""),
                "likes": m.get("likes", 0),
                "downloads": m.get("downloads", 0),
                "pipeline_tag": m.get("pipeline_tag", "unknown"),
                "tags": m.get("tags", [])[:6],
                "created_at": m.get("createdAt", ""),
                "last_modified": m.get("lastModified", ""),
            })

        return json.dumps({
            "source": "Hugging Face Models",
            "timestamp": datetime.datetime.utcnow().isoformat(),
            "count": len(models),
            "models": models,
        }, indent=2)
    except Exception as exc:
        return json.dumps({"error": str(exc), "source": "Hugging Face Models"})


@mcp.tool()
def get_huggingface_trending_datasets(limit: int = 10) -> str:
    """
    Fetch trending datasets from Hugging Face.
    Returns dataset ID, likes, downloads, and tags.
    """
    try:
        url = "https://huggingface.co/api/datasets"
        params = {"sort": "downloads", "limit": limit, "direction": -1}
        resp = requests.get(url, params=params, timeout=15)
        resp.raise_for_status()
        raw = resp.json()

        datasets = []
        for d in raw[:limit]:
            datasets.append({
                "id": d.get("id", ""),
                "likes": d.get("likes", 0),
                "downloads": d.get("downloads", 0),
                "tags": d.get("tags", [])[:6],
                "created_at": d.get("createdAt", ""),
            })

        return json.dumps({
            "source": "Hugging Face Datasets",
            "timestamp": datetime.datetime.utcnow().isoformat(),
            "count": len(datasets),
            "datasets": datasets,
        }, indent=2)
    except Exception as exc:
        return json.dumps({"error": str(exc), "source": "Hugging Face Datasets"})


# ═══════════════════════════════════════════════════════════════════════════
# ARXIV TOOLS
# ═══════════════════════════════════════════════════════════════════════════

@mcp.tool()
def get_arxiv_papers(
    query: str = "large language model",
    max_results: int = 20,
    hours_back: int = 24,
) -> str:
    """
    Fetch recent AI papers from ArXiv (cs.AI, cs.LG, cs.CL categories).
    Filters papers submitted within the last `hours_back` hours.
    """
    try:
        url = "http://export.arxiv.org/api/query"
        search = f"(cat:cs.AI OR cat:cs.LG OR cat:cs.CL) AND all:{query}"
        params = {
            "search_query": search,
            "start": 0,
            "max_results": max_results,
            "sortBy": "submittedDate",
            "sortOrder": "descending",
        }
        resp = requests.get(url, params=params, timeout=20)
        resp.raise_for_status()

        ns = {
            "atom": "http://www.w3.org/2005/Atom",
            "arxiv": "http://arxiv.org/schemas/atom",
        }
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

            authors = [
                a.findtext("atom:name", "", ns)
                for a in entry.findall("atom:author", ns)
            ]
            categories = [c.get("term", "") for c in entry.findall("atom:category")]

            papers.append({
                "title": (entry.findtext("atom:title", "", ns) or "").strip(),
                "authors": authors[:5],
                "published": pub_str,
                "summary": (entry.findtext("atom:summary", "", ns) or "").strip()[:500],
                "link": entry.findtext("atom:id", "", ns),
                "categories": categories[:5],
            })

        return json.dumps({
            "source": "ArXiv",
            "query": query,
            "hours_back": hours_back,
            "timestamp": datetime.datetime.utcnow().isoformat(),
            "count": len(papers),
            "papers": papers,
        }, indent=2)
    except Exception as exc:
        return json.dumps({"error": str(exc), "source": "ArXiv"})


@mcp.tool()
def get_arxiv_papers_per_hour(category: str = "cs.AI", days_back: int = 7) -> str:
    """
    Estimate ArXiv paper submission rate per hour for a given category.
    Returns hourly bins for the past `days_back` days.
    """
    try:
        url = "http://export.arxiv.org/api/query"
        params = {
            "search_query": f"cat:{category}",
            "start": 0,
            "max_results": 200,
            "sortBy": "submittedDate",
            "sortOrder": "descending",
        }
        resp = requests.get(url, params=params, timeout=20)
        resp.raise_for_status()

        ns = {"atom": "http://www.w3.org/2005/Atom"}
        root = ET.fromstring(resp.content)
        cutoff = datetime.datetime.utcnow() - datetime.timedelta(days=days_back)

        hourly: dict = {}
        for entry in root.findall("atom:entry", ns):
            pub_str = entry.findtext("atom:published", "", ns)
            try:
                pub_dt = datetime.datetime.fromisoformat(
                    pub_str.replace("Z", "+00:00")
                ).replace(tzinfo=None)
                if pub_dt < cutoff:
                    continue
                hour_key = pub_dt.strftime("%Y-%m-%d %H:00")
                hourly[hour_key] = hourly.get(hour_key, 0) + 1
            except Exception:
                pass

        sorted_bins = dict(sorted(hourly.items()))
        return json.dumps({
            "source": "ArXiv",
            "category": category,
            "days_back": days_back,
            "timestamp": datetime.datetime.utcnow().isoformat(),
            "hourly_submissions": sorted_bins,
        }, indent=2)
    except Exception as exc:
        return json.dumps({"error": str(exc), "source": "ArXiv"})


# ═══════════════════════════════════════════════════════════════════════════
# PAPERS WITH CODE TOOLS
# ═══════════════════════════════════════════════════════════════════════════

@mcp.tool()
def get_papers_with_code_trending(limit: int = 10) -> str:
    """
    Fetch trending AI/ML paper repos by GitHub stars.
    (Papers With Code public API is no longer available; uses GitHub Search API instead.)
    Returns repo name, description, star count, and any arXiv ID found in the description.
    """
    try:
        resp = requests.get(
            "https://api.github.com/search/repositories",
            params={
                "q": "arxiv machine-learning deep-learning stars:>200",
                "sort": "stars",
                "order": "desc",
                "per_page": min(limit, 30),
            },
            headers={"Accept": "application/vnd.github+json"},
            timeout=15,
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
                "title": item.get("name", "").replace("-", " ").replace("_", " ").title(),
                "abstract": desc[:500] or "No description provided.",
                "github_stars": item.get("stargazers_count", 0),
                "published": (item.get("created_at") or "")[:10],
                "arxiv_id": arxiv_id,
                "repo_url": item.get("html_url", ""),
                "full_name": item.get("full_name", ""),
            })

        return json.dumps({
            "source": "GitHub (AI/ML paper repos)",
            "timestamp": datetime.datetime.utcnow().isoformat(),
            "count": len(papers),
            "papers": papers,
        }, indent=2)
    except Exception as exc:
        return json.dumps({"error": str(exc), "source": "GitHub"})


@mcp.tool()
def get_papers_with_code_benchmarks(task: str = "image-classification", limit: int = 5) -> str:
    """
    Fetch benchmark results for a specific AI task from Papers With Code.
    Example tasks: 'image-classification', 'machine-translation', 'question-answering'
    """
    try:
        resp = requests.get(
            "https://api.github.com/search/repositories",
            params={
                "q": f"{task} machine-learning stars:>50",
                "sort": "stars",
                "order": "desc",
                "per_page": min(limit, 10),
            },
            headers={"Accept": "application/vnd.github+json"},
            timeout=15,
        )
        resp.raise_for_status()
        data = resp.json()

        results = []
        for item in data.get("items", [])[:limit]:
            results.append({
                "name": item.get("name", "").replace("-", " ").replace("_", " ").title(),
                "description": (item.get("description") or "")[:300],
                "stars": item.get("stargazers_count", 0),
                "url": item.get("html_url", ""),
            })

        return json.dumps({
            "source": "Papers With Code Benchmarks",
            "task_query": task,
            "timestamp": datetime.datetime.utcnow().isoformat(),
            "count": len(results),
            "tasks": results,
        }, indent=2)
    except Exception as exc:
        return json.dumps({"error": str(exc), "source": "Papers With Code Benchmarks"})


# ═══════════════════════════════════════════════════════════════════════════
# GEMINI ANALYSIS TOOLS
# ═══════════════════════════════════════════════════════════════════════════

@mcp.tool()
def analyze_with_gemini(content: str, question: str) -> str:
    """
    Use Google Gemini to analyze AI trends data and answer questions.
    Pass any JSON or text content and a question about it.
    """
    if not gemini_client:
        return json.dumps({
            "error": "Gemini API key not configured. Set GEMINI_API_KEY in .env file."
        })
    try:
        prompt = (
            "You are an expert AI trends analyst. Analyze the following data and "
            f"answer the question clearly and concisely.\n\nData:\n{content}\n\n"
            f"Question: {question}\n\n"
            "Provide structured insights with key findings and implications."
        )
        response = gemini_client.models.generate_content(
            model="gemini-3-flash-preview",
            contents=prompt,
        )
        return json.dumps({
            "analysis": response.text,
            "model": "gemini-3-flash-preview",
            "timestamp": datetime.datetime.utcnow().isoformat(),
        }, indent=2)
    except Exception as exc:
        return json.dumps({"error": str(exc)})


@mcp.tool()
def get_ai_trends_summary() -> str:
    """
    Fetch a comprehensive real-time AI trends summary from all data sources
    (Hugging Face models, ArXiv papers, Papers With Code) and return combined JSON.
    """
    results: dict = {"timestamp": datetime.datetime.utcnow().isoformat()}

    for fetch_fn, key, kwargs in [
        (get_huggingface_trending_models, "huggingface_models", {"limit": 5}),
        (get_huggingface_trending_datasets, "huggingface_datasets", {"limit": 5}),
        (get_arxiv_papers, "arxiv_papers", {"query": "large language model", "max_results": 10, "hours_back": 48}),
        (get_papers_with_code_trending, "papers_with_code", {"limit": 5}),
    ]:
        try:
            results[key] = json.loads(fetch_fn(**kwargs))  # type: ignore
        except Exception as exc:
            results[key] = {"error": str(exc)}

    return json.dumps(results, indent=2)


# ═══════════════════════════════════════════════════════════════════════════
# CRUD OPERATIONS  (local ./data/ directory)
# ═══════════════════════════════════════════════════════════════════════════

def _index_path() -> Path:
    return DATA_DIR / "_index.json"


def _load_index() -> dict:
    p = _index_path()
    if p.exists():
        with open(p, "r", encoding="utf-8") as f:
            return json.load(f)
    return {"files": {}}


def _write_index(index: dict) -> None:
    with open(_index_path(), "w", encoding="utf-8") as f:
        json.dump(index, f, indent=2)


def _safe_name(filename: str) -> str:
    """Sanitize filename to prevent path traversal."""
    name = "".join(c for c in filename if c.isalnum() or c in "._- ").strip()
    if not name:
        name = "data"
    if "." not in name:
        name += ".json"
    return name


@mcp.tool()
def save_data(
    filename: str,
    content: str,
    category: str = "general",
    description: str = "",
) -> str:
    """
    CREATE – Save data to a local file in the ./data/ directory.
    Content can be a JSON string or plain text. Filename is sanitized automatically.
    """
    try:
        name = _safe_name(filename)
        filepath = DATA_DIR / name

        try:
            parsed = json.loads(content)
            with open(filepath, "w", encoding="utf-8") as f:
                json.dump(parsed, f, indent=2, ensure_ascii=False)
        except json.JSONDecodeError:
            with open(filepath, "w", encoding="utf-8") as f:
                f.write(content)

        idx = _load_index()
        now = datetime.datetime.utcnow().isoformat()
        idx["files"][name] = {
            "category": category,
            "description": description,
            "created_at": idx["files"].get(name, {}).get("created_at", now),
            "updated_at": now,
            "size_bytes": filepath.stat().st_size,
        }
        _write_index(idx)

        return json.dumps({
            "status": "success",
            "operation": "CREATE",
            "filename": name,
            "size_bytes": filepath.stat().st_size,
            "path": str(filepath),
        })
    except Exception as exc:
        return json.dumps({"status": "error", "operation": "CREATE", "message": str(exc)})


@mcp.tool()
def read_data(filename: str) -> str:
    """
    READ – Read the contents of a file from the ./data/ directory.
    """
    try:
        name = _safe_name(filename)
        filepath = DATA_DIR / name
        if not filepath.exists():
            return json.dumps({"status": "error", "operation": "READ", "message": f"File '{name}' not found."})

        with open(filepath, "r", encoding="utf-8") as f:
            content = f.read()

        return json.dumps({
            "status": "success",
            "operation": "READ",
            "filename": name,
            "size_bytes": filepath.stat().st_size,
            "content": content,
        })
    except Exception as exc:
        return json.dumps({"status": "error", "operation": "READ", "message": str(exc)})


@mcp.tool()
def update_data(filename: str, content: str, description: str = "") -> str:
    """
    UPDATE – Overwrite the content of an existing file in ./data/.
    The file must already exist; use save_data to create new files.
    """
    try:
        name = _safe_name(filename)
        filepath = DATA_DIR / name
        if not filepath.exists():
            return json.dumps({
                "status": "error",
                "operation": "UPDATE",
                "message": f"File '{name}' not found. Use save_data to create it first.",
            })

        try:
            parsed = json.loads(content)
            with open(filepath, "w", encoding="utf-8") as f:
                json.dump(parsed, f, indent=2, ensure_ascii=False)
        except json.JSONDecodeError:
            with open(filepath, "w", encoding="utf-8") as f:
                f.write(content)

        idx = _load_index()
        if name in idx["files"]:
            idx["files"][name]["updated_at"] = datetime.datetime.utcnow().isoformat()
            idx["files"][name]["size_bytes"] = filepath.stat().st_size
            if description:
                idx["files"][name]["description"] = description
        _write_index(idx)

        return json.dumps({
            "status": "success",
            "operation": "UPDATE",
            "filename": name,
            "size_bytes": filepath.stat().st_size,
        })
    except Exception as exc:
        return json.dumps({"status": "error", "operation": "UPDATE", "message": str(exc)})


@mcp.tool()
def delete_data(filename: str) -> str:
    """
    DELETE – Permanently remove a file from the ./data/ directory.
    """
    try:
        name = _safe_name(filename)
        filepath = DATA_DIR / name
        if not filepath.exists():
            return json.dumps({"status": "error", "operation": "DELETE", "message": f"File '{name}' not found."})

        filepath.unlink()

        idx = _load_index()
        idx["files"].pop(name, None)
        _write_index(idx)

        return json.dumps({
            "status": "success",
            "operation": "DELETE",
            "filename": name,
            "message": f"'{name}' has been permanently deleted.",
        })
    except Exception as exc:
        return json.dumps({"status": "error", "operation": "DELETE", "message": str(exc)})


@mcp.tool()
def list_data(category: Optional[str] = None) -> str:
    """
    LIST – List all saved data files in ./data/, optionally filtered by category.
    """
    try:
        idx = _load_index()
        files = idx.get("files", {})
        if category:
            files = {k: v for k, v in files.items() if v.get("category") == category}

        return json.dumps({
            "status": "success",
            "operation": "LIST",
            "count": len(files),
            "files": files,
        }, indent=2)
    except Exception as exc:
        return json.dumps({"status": "error", "operation": "LIST", "message": str(exc)})


@mcp.tool()
def search_data(query: str) -> str:
    """
    SEARCH – Search through all saved data files for a query string.
    Returns matching filenames and the snippets where the query was found.
    """
    try:
        results = []
        query_lower = query.lower()
        for filepath in DATA_DIR.glob("*.json"):
            if filepath.name.startswith("_"):
                continue
            try:
                with open(filepath, "r", encoding="utf-8") as f:
                    text = f.read()
                if query_lower in text.lower():
                    idx_pos = text.lower().find(query_lower)
                    snippet = text[max(0, idx_pos - 80): idx_pos + 200].strip()
                    results.append({"filename": filepath.name, "snippet": snippet})
            except Exception:
                pass

        return json.dumps({
            "status": "success",
            "operation": "SEARCH",
            "query": query,
            "matches": len(results),
            "results": results,
        }, indent=2)
    except Exception as exc:
        return json.dumps({"status": "error", "operation": "SEARCH", "message": str(exc)})


@mcp.tool()
def get_dashboard_url() -> str:
    """Returns the URL of the AI World Tracker Prefab dashboard."""
    return json.dumps({
        "dashboard_url": "http://localhost:5000",
        "description": "Open this URL in your browser to view the AI World Tracker dashboard.",
        "chrome_extension": "Load chrome-extension/ folder in Chrome → More tools → Extensions → Developer mode → Load unpacked",
    })


# ═══════════════════════════════════════════════════════════════════════════
# Entry point
# ═══════════════════════════════════════════════════════════════════════════

if __name__ == "__main__":
    mcp.run(transport="stdio")
