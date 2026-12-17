#!/usr/bin/env python3
"""Editorial control panel for habrforever.com (read-only).

Reads:
  /data/.editorial/PLAN_VPN_2027.md   editorial plan (catalog, extras, statuses, waves)
  /data/.editorial/state.sqlite       pipeline tasks/events/slots
  /data/articles_2026/<id>/            ready article files
  /data/site_dist/articles/<id>/       built pages (optional)

Serves JSON at /api/* and a static UI at /. No dependencies beyond stdlib.
"""
from __future__ import annotations

import json
import os
import re
import sqlite3
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse, parse_qs

APP_DIR = Path(__file__).resolve().parent
REPO_ROOT = APP_DIR.parent
DATA_DIR = Path(os.environ.get("DATA_DIR", REPO_ROOT))
PLAN_FILE = Path(os.environ.get("PLAN_FILE", DATA_DIR / ".editorial" / "PLAN_VPN_2027.md"))
STATE_DB = Path(os.environ.get("STATE_DB", DATA_DIR / ".editorial" / "state.sqlite"))
ARTICLES_DIR = Path(os.environ.get("ARTICLES_DIR", DATA_DIR / "articles_2026"))
DIST_DIR = Path(os.environ.get("DIST_DIR", DATA_DIR / "site" / "dist"))
MAPPING_FILE = APP_DIR / "mapping.json"
STATIC_DIR = APP_DIR / "static"

STAGES = [
    "NEW", "RESEARCH", "EDITORIAL_APPROVAL", "WRITING", "EDITING",
    "FACT_CHECK", "SEO_REVIEW", "FINAL_APPROVAL", "PUBLISHING",
    "QA_VERIFICATION", "COMPLETED", "FAILED", "INTERRUPTED",
]


def read_text(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except OSError:
        return ""


# ---------------------------------------------------------------- plan parser

def _section(text: str, start: str, end: str) -> str:
    i = text.find(start)
    if i < 0:
        return ""
    j = text.find(end, i + len(start))
    return text[i:j] if j >= 0 else text[i:]


def _split_row(line: str) -> list[str]:
    cells = [c.strip() for c in line.strip().strip("|").split("|")]
    return cells


def parse_plan(plan_text: str) -> dict:
    catalog: list[dict] = []
    extras: list[dict] = []
    tech: list[dict] = []
    statuses: list[dict] = []
    waves: dict[str, int] = {}

    catalog_src = _section(plan_text, "## 4. Каталог статей", "## 5.")
    for line in catalog_src.splitlines():
        if not line.startswith("|"):
            continue
        cells = _split_row(line)
        if len(cells) < 4:
            continue
        code, title, query, tier = cells[0], cells[1], cells[2], cells[3]
        if not re.fullmatch(r"0\d|1\d|2\d|3\d|4\d|5\d", code):
            continue
        catalog.append({
            "code": code,
            "title": title,
            "query": query,
            "tier": int(tier) if tier.isdigit() else None,
            "kind": "catalog",
        })

    extras_src = _section(plan_text, "## 10. Дополнительные статьи", "## 11.")
    for line in extras_src.splitlines():
        if not line.startswith("|"):
            continue
        cells = _split_row(line)
        if len(cells) < 5:
            continue
        code = cells[0]
        if not re.fullmatch(r"5\d|6\d|7\d|8\d", code):
            continue
        extras.append({
            "code": code,
            "title": cells[1],
            "query": cells[2],
            "angle": cells[3],
            "tier": int(cells[4]) if cells[4].isdigit() else None,
            "kind": "extra",
        })

    status_src = _section(plan_text, "## 3. Статусная матрица", "## 4.")
    for line in status_src.splitlines():
        if not line.startswith("|"):
            continue
        cells = _split_row(line)
        if len(cells) < 6 or not cells[0].isdigit():
            continue
        statuses.append({
            "n": int(cells[0]),
            "service": cells[1],
            "category": cells[2],
            "status": cells[3],
            "confidence": cells[4],
            "basis": cells[5],
        })

    tech_src = _section(plan_text, "## 13. Техническая серия", "### 13.1.")
    for line in tech_src.splitlines():
        if not line.startswith("|"):
            continue
        cells = _split_row(line)
        if len(cells) < 5:
            continue
        code = cells[0]
        if not re.fullmatch(r"9\d", code):
            continue
        tech.append({
            "code": code,
            "title": cells[1],
            "query": cells[2],
            "angle": cells[3],
            "tier": int(cells[4]) if cells[4].isdigit() else None,
            "kind": "tech",
        })

    wave_src = _section(plan_text, "## 7. Порядок публикации", "## 8.")
    for m in re.finditer(r"\*\*(Волна \d+)\b[^*]*\*\*:?\s*([\d,\s]+)", wave_src):
        n = int(re.search(r"\d+", m.group(1)).group(0))
        for code in re.findall(r"\d{2}", m.group(2)):
            waves[code] = n
    # fallback: some lines may wrap; catch remaining "**Волна N ...**" blocks
    for block in re.findall(r"\*\*Волна (\d+)[^*]*\*\*:([^*]+)", wave_src, re.S):
        n = int(block[0])
        for code in re.findall(r"\b\d{2}\b", block[1]):
            waves.setdefault(code, n)

    return {
        "catalog": catalog,
        "extras": extras,
        "tech": tech,
        "statuses": statuses,
        "waves": waves,
    }


# ---------------------------------------------------------------- front matter

def parse_front_matter(path: Path) -> dict:
    text = read_text(path)
    if not text.startswith("---"):
        return {}
    end = text.find("\n---", 3)
    if end < 0:
        return {}
    meta: dict[str, str] = {}
    for line in text[3:end].splitlines():
        if ":" not in line:
            continue
        k, v = line.split(":", 1)
        meta[k.strip()] = v.strip().strip('"').strip("'")
    return meta


def scan_articles() -> list[dict]:
    items: list[dict] = []
    if not ARTICLES_DIR.is_dir():
        return items
    for d in sorted(os.listdir(ARTICLES_DIR)):
        if not d.isdigit():
            continue
        md = ARTICLES_DIR / d / "article_2026.md"
        if not md.is_file():
            continue
        meta = parse_front_matter(md)
        built = (DIST_DIR / "articles" / d / "index.html").is_file()
        items.append({
            "id": d,
            "title": meta.get("title", ""),
            "topic": meta.get("topic", ""),
            "updated": meta.get("updated", ""),
            "bespoke": meta.get("bespoke", "") == "true",
            "file": str(md.relative_to(DATA_DIR)) if str(md).startswith(str(DATA_DIR)) else str(md),
            "built": built,
        })
    return items


# ---------------------------------------------------------------- state db

def load_state() -> dict:
    result = {"tasks": [], "slots": [], "queue": [], "events": [], "errors": []}
    if not STATE_DB.is_file():
        result["errors"].append(f"state db not found: {STATE_DB}")
        return result
    try:
        conn = sqlite3.connect(f"file:{STATE_DB}?mode=ro", uri=True, timeout=5)
        conn.row_factory = sqlite3.Row
        result["tasks"] = [dict(r) for r in conn.execute(
            "SELECT id,topic,title,stage,assigned_agent,created_at,updated_at,"
            "revision_count,error_count,approval,qa_status,publish_url "
            "FROM tasks ORDER BY updated_at DESC, id DESC")]
        result["slots"] = [dict(r) for r in conn.execute(
            "SELECT agent,task_id,acquired_at,heartbeat,emergency FROM slots")]
        result["queue"] = [dict(r) for r in conn.execute(
            "SELECT agent,task_id,enqueued_at FROM queue")]
        result["events"] = [dict(r) for r in conn.execute(
            "SELECT ts,task_id,event,detail FROM events ORDER BY ts DESC LIMIT 80")]
        conn.close()
    except sqlite3.Error as exc:
        result["errors"].append(f"sqlite: {exc}")
    return result


def load_mapping() -> dict:
    raw = read_text(MAPPING_FILE)
    if not raw:
        return {}
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return {}


def is_active(task: dict) -> bool:
    return task.get("stage") not in ("NEW", "COMPLETED", "FAILED", "INTERRUPTED")


def build_plan_view(plan: dict, tasks: list[dict], mapping: dict, articles: list[dict]) -> list[dict]:
    by_id = {a["id"]: a for a in articles}
    task_by_id = {t["id"]: t for t in tasks}
    out: list[dict] = []
    for item in plan["catalog"] + plan["extras"] + plan.get("tech", []):
        code = item["code"]
        rel = mapping.get(code, {}) or {}
        article_id = str(rel.get("article_id") or "")
        task = task_by_id.get(article_id)
        status = "planned"
        if task:
            if task.get("stage") == "COMPLETED" and task.get("publish_url"):
                status = "ready"
            elif task.get("stage") in ("FAILED", "INTERRUPTED"):
                status = "blocked"
            elif is_active(task):
                status = "in_progress"
        related = [str(x) for x in (rel.get("related") or [])]
        related_view = [
            {"id": rid, "title": by_id.get(rid, {}).get("title", ""),
             "built": by_id.get(rid, {}).get("built", False), "exists": rid in by_id}
            for rid in related
        ]
        out.append({
            **item,
            "wave": plan["waves"].get(code),
            "status": status,
            "article_id": article_id or None,
            "task_stage": task.get("stage") if task else None,
            "approval": task.get("approval") if task else None,
            "related": related_view,
        })
    return out


def build_summary(plan: dict, plan_view: list[dict], state: dict, articles: list[dict]) -> dict:
    tasks = state["tasks"]
    published = [t for t in tasks if t.get("publish_url")]
    active = [t for t in tasks if is_active(t)]
    completed = [t for t in tasks if t.get("stage") == "COMPLETED"]
    plan_counts = {}
    for p in plan_view:
        plan_counts[p["status"]] = plan_counts.get(p["status"], 0) + 1
    tier_counts = {}
    for p in plan["catalog"]:
        tier_counts[str(p["tier"])] = tier_counts.get(str(p["tier"]), 0) + 1
    return {
        "generated_at": int(time.time()),
        "plan_total": len(plan["catalog"]) + len(plan["extras"]) + len(plan.get("tech", [])),
        "plan_catalog": len(plan["catalog"]),
        "plan_extras": len(plan["extras"]),
        "plan_tech": len(plan.get("tech", [])),
        "plan_status": plan_counts,
        "plan_tier": tier_counts,
        "statuses_total": len(plan["statuses"]),
        "tasks_total": len(tasks),
        "tasks_active": len(active),
        "tasks_completed": len(completed),
        "tasks_published": len(published),
        "articles_files": len(articles),
        "articles_built": len([a for a in articles if a["built"]]),
        "slots": len(state["slots"]),
        "queue": len(state["queue"]),
        "errors": state["errors"],
        "stages": STAGES,
    }


# ---------------------------------------------------------------- HTTP

class Handler(BaseHTTPRequestHandler):
    server_version = "habrforever-admin/1.0"

    def log_message(self, fmt: str, *args) -> None:  # quieter logs
        if "/api/health" in getattr(self, "requestline", ""):
            return
        print(f"[admin] {self.address_string()} {fmt % args}")

    def _send(self, code: int, body: bytes, ctype: str) -> None:
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _json(self, payload: dict, code: int = 200) -> None:
        self._send(code, json.dumps(payload, ensure_ascii=False).encode("utf-8"),
                   "application/json; charset=utf-8")

    def _static(self, name: str) -> None:
        path = STATIC_DIR / name
        if not path.is_file():
            self._send(404, b"not found", "text/plain; charset=utf-8")
            return
        ctype = {
            ".html": "text/html; charset=utf-8",
            ".js": "application/javascript; charset=utf-8",
            ".css": "text/css; charset=utf-8",
            ".svg": "image/svg+xml",
        }.get(path.suffix, "application/octet-stream")
        self._send(200, path.read_bytes(), ctype)

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path.rstrip("/") or "/"
        qs = parse_qs(parsed.query)

        if path in ("/", "/index.html"):
            self._static("index.html")
            return
        if path == "/app.js":
            self._static("app.js")
            return
        if path == "/styles.css":
            self._static("styles.css")
            return
        if path == "/favicon.svg":
            self._static("favicon.svg")
            return

        if path.startswith("/api/"):
            self.route_api(path, qs)
            return

        self._send(404, b"not found", "text/plain; charset=utf-8")

    def route_api(self, path: str, qs: dict) -> None:
        if path == "/api/health":
            self._json({"ok": True, "generated_at": int(time.time())})
            return

        self.server.refresh()
        plan = self.server.plan
        state = self.server.state
        articles = self.server.articles
        mapping = self.server.mapping
        if path == "/api/summary":
            plan_view = build_plan_view(plan, state["tasks"], mapping, articles)
            self._json({"summary": build_summary(plan, plan_view, state, articles),
                        "slots": state["slots"], "queue": state["queue"]})
            return
        if path == "/api/plan":
            plan_view = build_plan_view(plan, state["tasks"], mapping, articles)
            self._json({"plan": plan_view, "waves": plan["waves"]})
            return
        if path == "/api/statuses":
            self._json({"statuses": plan["statuses"]})
            return
        if path == "/api/status-matrix":
            self._json({"statuses": plan["statuses"]})
            return
        if path == "/api/tasks":
            self._json({"tasks": state["tasks"], "slots": state["slots"],
                        "queue": state["queue"], "errors": state["errors"]})
            return
        if path == "/api/articles":
            self._json({"articles": articles})
            return
        if path == "/api/events":
            try:
                limit = int(qs.get("limit", ["50"])[0])
            except ValueError:
                limit = 50
            self._json({"events": state["events"][:max(1, min(limit, 80))]})
            return
        self._json({"error": "unknown endpoint"}, 404)


class AdminServer(ThreadingHTTPServer):
    allow_reuse_address = True

    def refresh(self) -> None:
        self.plan = parse_plan(read_text(PLAN_FILE))
        self.state = load_state()
        self.articles = scan_articles()
        self.mapping = load_mapping()


def make_server(port: int) -> AdminServer:
    plan = parse_plan(read_text(PLAN_FILE))
    state = load_state()
    articles = scan_articles()
    mapping = load_mapping()
    srv = AdminServer(("0.0.0.0", port), Handler)
    srv.plan = plan
    srv.state = state
    srv.articles = articles
    srv.mapping = mapping
    srv.data_dir = DATA_DIR
    return srv


def main() -> None:
    port = int(os.environ.get("PORT", "8090"))
    srv = make_server(port)
    print(f"admin: plan={len(srv.plan['catalog'])} catalog + {len(srv.plan['extras'])} extras + {len(srv.plan['tech'])} tech, "
          f"statuses={len(srv.plan['statuses'])}, tasks={len(srv.state['tasks'])}, "
          f"articles={len(srv.articles)}")
    print(f"admin: listening on http://0.0.0.0:{port} (data={DATA_DIR})")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()


if __name__ == "__main__":
    main()
