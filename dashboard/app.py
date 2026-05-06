"""
AI World Tracker – Prefab Dashboard Server
Flask REST API + HTML dashboard that visualises data from the MCP server.
Runs on http://localhost:5000
"""

import json
import os
import time
import datetime
import requests
import xml.etree.ElementTree as ET
from pathlib import Path
from flask import Flask, render_template, jsonify, request, abort, Response, stream_with_context
from flask_cors import CORS
from google import genai as google_genai
from dotenv import load_dotenv

load_dotenv()

app = Flask(__name__)
CORS(app)

DATA_DIR = Path(__file__).parent.parent / "data"
DATA_DIR.mkdir(exist_ok=True)

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
gemini_client = None
if GEMINI_API_KEY:
    gemini_client = google_genai.Client(api_key=GEMINI_API_KEY)


def _fetch_with_retry(url, params=None, headers=None, timeout=30, retries=2):
    """GET with automatic retry on timeout or 5xx. Returns a requests.Response."""
    last_exc = None
    for attempt in range(retries + 1):
        try:
            resp = requests.get(url, params=params, headers=headers, timeout=timeout)
            if resp.status_code < 500:
                return resp          # success or 4xx (don't retry client errors)
            last_exc = Exception(f"HTTP {resp.status_code}")
        except (requests.exceptions.Timeout, requests.exceptions.ConnectionError) as exc:
            last_exc = exc
        if attempt < retries:
            time.sleep(1.5 * (attempt + 1))   # back-off: 1.5 s, 3 s
    raise last_exc


# ─────────────────────────── HTML page ────────────────────────────────────

@app.route("/")
def index():
    return render_template("index.html")


# ═══════════════════════════════════════════════════════════════════════════
# External data API endpoints  (called by the frontend via fetch)
# ═══════════════════════════════════════════════════════════════════════════

@app.route("/api/trending-models")
def trending_models():
    limit = int(request.args.get("limit", 10))
    try:
        resp = _fetch_with_retry(
            "https://huggingface.co/api/models",
            params={"sort": "downloads", "limit": limit, "direction": -1},
            timeout=30,
        )
        resp.raise_for_status()
        raw = resp.json()
        models = [
            {
                "id": m.get("id", ""),
                "likes": m.get("likes", 0),
                "downloads": m.get("downloads", 0),
                "pipeline_tag": m.get("pipeline_tag", "unknown"),
                "tags": m.get("tags", [])[:5],
                "last_modified": m.get("lastModified", ""),
            }
            for m in raw[:limit]
        ]
        return jsonify({"source": "Hugging Face", "timestamp": _now(), "models": models})
    except Exception as exc:
        return jsonify({"error": str(exc)}), 500


@app.route("/api/trending-datasets")
def trending_datasets():
    limit = int(request.args.get("limit", 10))
    try:
        resp = _fetch_with_retry(
            "https://huggingface.co/api/datasets",
            params={"sort": "downloads", "limit": limit, "direction": -1},
            timeout=30,
        )
        resp.raise_for_status()
        raw = resp.json()
        datasets = [
            {
                "id": d.get("id", ""),
                "likes": d.get("likes", 0),
                "downloads": d.get("downloads", 0),
                "tags": d.get("tags", [])[:5],
            }
            for d in raw[:limit]
        ]
        return jsonify({"source": "Hugging Face Datasets", "timestamp": _now(), "datasets": datasets})
    except Exception as exc:
        return jsonify({"error": str(exc)}), 500


@app.route("/api/arxiv")
def arxiv_papers():
    query = request.args.get("query", "large language model")
    max_results = int(request.args.get("max_results", 15))
    hours_back = int(request.args.get("hours_back", 48))
    try:
        url = "http://export.arxiv.org/api/query"
        params = {
            "search_query": f"(cat:cs.AI OR cat:cs.LG OR cat:cs.CL) AND all:{query}",
            "start": 0,
            "max_results": max_results,
            "sortBy": "submittedDate",
            "sortOrder": "descending",
        }
        resp = _fetch_with_retry(url, params=params, timeout=25)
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

            authors = [
                a.findtext("atom:name", "", ns)
                for a in entry.findall("atom:author", ns)
            ]
            papers.append({
                "title": (entry.findtext("atom:title", "", ns) or "").strip(),
                "authors": authors[:3],
                "published": pub_str,
                "summary": (entry.findtext("atom:summary", "", ns) or "").strip()[:400],
                "link": entry.findtext("atom:id", "", ns),
                "categories": [c.get("term", "") for c in entry.findall("atom:category")][:4],
            })

        return jsonify({
            "source": "ArXiv",
            "query": query,
            "hours_back": hours_back,
            "timestamp": _now(),
            "count": len(papers),
            "papers": papers,
        })
    except Exception as exc:
        return jsonify({"error": str(exc)}), 500


@app.route("/api/papers-with-code")
def papers_with_code():
    """
    Papers With Code's REST API now returns HTML (no longer publicly accessible).
    We fall back to GitHub's Search API to find trending AI/ML paper repos,
    which gives us real star counts and fresh data without requiring a token.
    """
    limit = int(request.args.get("limit", 10))
    try:
        resp = _fetch_with_retry(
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
            # Try to extract an arXiv ID from the description or homepage URL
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
                "abstract": desc[:400] or "No description provided.",
                "github_stars": item.get("stargazers_count", 0),
                "published": (item.get("created_at") or "")[:10],
                "arxiv_id": arxiv_id,
                "repo_url": item.get("html_url", ""),
                "full_name": item.get("full_name", ""),
            })
        return jsonify({"source": "GitHub (AI/ML paper repos)", "timestamp": _now(), "papers": papers})
    except Exception as exc:
        return jsonify({"error": str(exc)}), 500


@app.route("/api/analyze", methods=["POST"])
def analyze():
    if not gemini_client:
        return jsonify({"error": "Gemini API key not configured."}), 503
    body = request.get_json(silent=True) or {}
    content = body.get("content", "")
    question = body.get("question", "Summarise the key AI trends.")
    try:
        prompt = (
            "You are an expert AI trends analyst.\n\n"
            f"Data:\n{content}\n\n"
            f"Question: {question}\n\n"
            "Provide a concise, structured analysis with bullet points."
        )
        result = gemini_client.models.generate_content(
            model="gemini-3-flash-preview",
            contents=prompt,
        )
        return jsonify({"analysis": result.text, "model": "gemini-3-flash-preview", "timestamp": _now()})
    except Exception as exc:
        return jsonify({"error": str(exc)}), 500


# ═══════════════════════════════════════════════════════════════════════════
# CRUD file management API  (mirrors MCP server's local ./data/ directory)
# ═══════════════════════════════════════════════════════════════════════════

def _safe_name(filename: str) -> str:
    name = "".join(c for c in filename if c.isalnum() or c in "._- ").strip()
    if not name:
        name = "data"
    if "." not in name:
        name += ".json"
    return name


def _load_index() -> dict:
    p = DATA_DIR / "_index.json"
    if p.exists():
        with open(p, "r", encoding="utf-8") as f:
            return json.load(f)
    return {"files": {}}


def _write_index(idx: dict) -> None:
    with open(DATA_DIR / "_index.json", "w", encoding="utf-8") as f:
        json.dump(idx, f, indent=2)


def _now() -> str:
    return datetime.datetime.utcnow().isoformat()


@app.route("/api/files", methods=["GET"])
def list_files():
    """LIST all saved files."""
    idx = _load_index()
    category = request.args.get("category")
    files = idx.get("files", {})
    if category:
        files = {k: v for k, v in files.items() if v.get("category") == category}
    return jsonify({"count": len(files), "files": files})


@app.route("/api/files/<path:filename>", methods=["GET"])
def read_file_api(filename: str):
    """READ a file."""
    name = _safe_name(filename)
    filepath = DATA_DIR / name
    if not filepath.exists():
        return jsonify({"error": f"File '{name}' not found."}), 404
    with open(filepath, "r", encoding="utf-8") as f:
        content = f.read()
    return jsonify({
        "filename": name,
        "size_bytes": filepath.stat().st_size,
        "content": content,
    })


@app.route("/api/files", methods=["POST"])
def create_file_api():
    """CREATE a new file."""
    body = request.get_json(silent=True) or {}
    filename = body.get("filename", "")
    content = body.get("content", "")
    category = body.get("category", "general")
    description = body.get("description", "")

    if not filename:
        return jsonify({"error": "filename is required"}), 400

    name = _safe_name(filename)
    filepath = DATA_DIR / name

    try:
        parsed = json.loads(content)
        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(parsed, f, indent=2, ensure_ascii=False)
    except (json.JSONDecodeError, TypeError):
        with open(filepath, "w", encoding="utf-8") as f:
            f.write(str(content))

    idx = _load_index()
    now = _now()
    idx["files"][name] = {
        "category": category,
        "description": description,
        "created_at": idx["files"].get(name, {}).get("created_at", now),
        "updated_at": now,
        "size_bytes": filepath.stat().st_size,
    }
    _write_index(idx)

    return jsonify({"status": "created", "filename": name, "size_bytes": filepath.stat().st_size}), 201


@app.route("/api/files/<path:filename>", methods=["PUT"])
def update_file_api(filename: str):
    """UPDATE an existing file."""
    name = _safe_name(filename)
    filepath = DATA_DIR / name
    if not filepath.exists():
        return jsonify({"error": f"File '{name}' not found."}), 404

    body = request.get_json(silent=True) or {}
    content = body.get("content", "")
    description = body.get("description", "")

    try:
        parsed = json.loads(content)
        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(parsed, f, indent=2, ensure_ascii=False)
    except (json.JSONDecodeError, TypeError):
        with open(filepath, "w", encoding="utf-8") as f:
            f.write(str(content))

    idx = _load_index()
    if name in idx["files"]:
        idx["files"][name]["updated_at"] = _now()
        idx["files"][name]["size_bytes"] = filepath.stat().st_size
        if description:
            idx["files"][name]["description"] = description
    _write_index(idx)

    return jsonify({"status": "updated", "filename": name, "size_bytes": filepath.stat().st_size})


@app.route("/api/files/<path:filename>", methods=["DELETE"])
def delete_file_api(filename: str):
    """DELETE a file."""
    name = _safe_name(filename)
    filepath = DATA_DIR / name
    if not filepath.exists():
        return jsonify({"error": f"File '{name}' not found."}), 404

    filepath.unlink()

    idx = _load_index()
    idx["files"].pop(name, None)
    _write_index(idx)

    return jsonify({"status": "deleted", "filename": name})


@app.route("/api/search")
def search_files():
    """SEARCH through all saved files for a query string."""
    query = request.args.get("q", "").lower()
    if not query:
        return jsonify({"error": "Provide ?q=<query>"}), 400

    results = []
    for fp in DATA_DIR.glob("*.json"):
        if fp.name.startswith("_"):
            continue
        try:
            text = fp.read_text(encoding="utf-8")
            if query in text.lower():
                pos = text.lower().find(query)
                snippet = text[max(0, pos - 60): pos + 200].strip()
                results.append({"filename": fp.name, "snippet": snippet})
        except Exception:
            pass

    return jsonify({"query": query, "matches": len(results), "results": results})


# ═══════════════════════════════════════════════════════════════════════════
# AGENT LIVE FEED  (terminal agent → Prefab dashboard)
# ═══════════════════════════════════════════════════════════════════════════

AGENT_RESULT_FILE = DATA_DIR / "_agent_result.json"


@app.route("/api/agent-result", methods=["POST"])
def agent_result_post():
    """
    The terminal agent POSTs its result here after each query.
    The payload is written to _agent_result.json which the SSE
    stream picks up and forwards to all connected browser clients.
    """
    body = request.get_json(silent=True) or {}
    body["received_at"] = _now()
    AGENT_RESULT_FILE.write_text(json.dumps(body, indent=2, ensure_ascii=False), encoding="utf-8")
    return jsonify({"status": "pushed", "received_at": body["received_at"]})


@app.route("/api/agent-stream")
def agent_stream():
    """
    SSE endpoint — browser subscribes here and receives agent results in
    real time without polling.  Sends a heartbeat every 15 s to keep the
    connection alive through proxies.
    """
    def generate():
        last_mtime = 0.0
        heartbeat_interval = 15  # seconds
        last_heartbeat = time.time()

        while True:
            now = time.time()

            # Heartbeat comment to keep connection alive
            if now - last_heartbeat >= heartbeat_interval:
                yield ": heartbeat\n\n"
                last_heartbeat = now

            if AGENT_RESULT_FILE.exists():
                mtime = AGENT_RESULT_FILE.stat().st_mtime
                if mtime > last_mtime:
                    last_mtime = mtime
                    try:
                        data = AGENT_RESULT_FILE.read_text(encoding="utf-8")
                        # SSE format: "data: <json>\n\n"
                        # Escape newlines inside JSON so the SSE frame is single-line
                        yield f"data: {data.replace(chr(10), ' ')}\n\n"
                    except Exception:
                        pass

            time.sleep(1)

    return Response(
        stream_with_context(generate()),
        mimetype="text/event-stream",
        headers={
            "Cache-Control":    "no-cache",
            "X-Accel-Buffering": "no",       # disable nginx buffering
            "Connection":       "keep-alive",
        },
    )


@app.route("/api/agent-result", methods=["GET"])
def agent_result_get():
    """Return the most recent agent result (for initial page load)."""
    if not AGENT_RESULT_FILE.exists():
        return jsonify({"status": "no_result"})
    try:
        raw = AGENT_RESULT_FILE.read_text(encoding="utf-8").strip()
        if not raw:
            return jsonify({"status": "no_result"})
        return jsonify(json.loads(raw))
    except Exception as exc:
        return jsonify({"error": str(exc)}), 500


if __name__ == "__main__":
    app.run(debug=True, port=5000, host="0.0.0.0")
