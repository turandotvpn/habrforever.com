#!/usr/bin/env python3
"""
Выгрузка статей из habr_vpn_FINAL_registry.csv ВМЕСТЕ С КАРТИНКАМИ.

Источник:
  - СКРЫТА (403) → Wayback Machine (готовый снимок из реестра или CDX-поиск;
    все запросы к архиву через rate limiter 5/мин)
  - ЖИВА → напрямую habr.com, картинки — habrastorage.org (быстро, без лимита)

Каждая статья → articles/<id>/
    meta.json      — метаданные (из реестра + результаты выгрузки)
    original.html  — тело статьи (HTML, максимальная точность)
    original.md    — Markdown-конвертация с локальными картинками
    images/*.png   — скачанные картинки
articles/manifest.csv — сводка по всем статьям.

Возобновляемый: статьи с уже существующим meta.json (state=ok) пропускаются,
--force перезабирает всё. Ошибки ретраятся при следующем запуске.

Примеры:
  python3 extract_articles.py
  python3 extract_articles.py --only 555768,556464
  python3 extract_articles.py --limit 5            # тест
  python3 extract_articles.py --archive-rate 10   # если архив спокоен
"""

from __future__ import annotations

import argparse
import csv
import html as html_mod
import json
import re
import sys
import time
import urllib.parse
from html.parser import HTMLParser
from pathlib import Path

import wayback_habr as wh

HERE = Path(__file__).resolve().parent
DEFAULT_REGISTRY = HERE / "habr_vpn_FINAL_registry.csv"
DEFAULT_OUT = HERE / "articles"

UA_BROWSER = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
              "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36")

# классы-маркеры тела статьи (новый хабр + старый habrahabr)
BODY_CLASS_HINTS = (
    "article-formatted-body", "tm-article-body",       # новый хабр
    "html_format", "post_body", "post__text", "post-content",  # старый habrahabr
)
# домены картинок хабра
IMG_HOSTS = ("habrastorage", "hsto", "hbr")
# мусорные картинки (иконки, счётчики, аватары)
IMG_SKIP = ("assets.habr.com", "mc.yandex", "yastatic", "google-analytics",
            "yandex.ru", "tmb.habr", "/avatars/", "gravatar")
IMG_EXT_FROM_CT = {"image/png": ".png", "image/jpeg": ".jpg", "image/gif": ".gif",
                   "image/webp": ".webp", "image/svg+xml": ".svg"}

TIMEOUT_HABR = 30
TIMEOUT_IMG = 60
PAUSE_HABR = 0.8       # пауза между запросами к habr.com
PAUSE_IMG = 0.3        # пауза между картинками с habrastorage


def log(msg: str):
    print(msg, flush=True)


# ----------------------------------------------------------------------------
# HTTP
# ----------------------------------------------------------------------------

def fetch(url: str, timeout: int, headers: dict | None = None,
          max_bytes: int | None = None):
    """GET через wayback_habr.http_request, но с нужным UA."""
    saved = wh.UA
    try:
        if headers:
            wh.UA = headers.get("User-Agent", saved)
        return wh.http_request(url, timeout=timeout, max_bytes=max_bytes)
    finally:
        wh.UA = saved


def fetch_wayback(url: str, timeout: int = wh.GET_TIMEOUT, max_bytes: int | None = None):
    """Запрос к web.archive.org с соблюдением rate limit (5/мин)."""
    return wh.archive_request(url, timeout=timeout, max_bytes=max_bytes)


# ----------------------------------------------------------------------------
# URL-утилиты
# ----------------------------------------------------------------------------

def snapshot_to_raw(url: str) -> str:
    """.../web/20230911102014/https://... → .../web/20230911102014id_/https://...
    (id_ = сырое содержимое без баннера архива). Работает и для /web/2024/."""
    m = re.match(r"^(https?://web\.archive\.org/web/[^/]+?)(id_)?(/https?://.+)$", url)
    if not m:
        return url
    return m.group(1) + "id_" + m.group(3)


def snapshot_ts(url: str) -> str:
    m = re.search(r"/web/(\d{4,14})", url)
    return m.group(1) if m else ""


def fix_img_src(src: str) -> str:
    """Чинит src картинки: протокол-относительный, resizer-префикс хабра."""
    if src.startswith("//"):
        src = "https:" + src
    # https://habrastorage.org/r/w1560/getpro/... → оригинал
    src = re.sub(r"(habrastorage\.(?:org|net|r))/r/w\d+/", r"\1/", src)
    return src


def is_content_image(src: str) -> bool:
    try:
        p = urllib.parse.urlsplit(src)
    except ValueError:
        return False
    host = (p.hostname or "").lower()
    if not any(h in host for h in IMG_HOSTS):
        return False
    low = src.lower()
    if any(s in low for s in IMG_SKIP):
        return False
    return True


def img_ext(url: str, ct: str | None, data: bytes | None) -> str | None:
    if ct:
        for k, v in IMG_EXT_FROM_CT.items():
            if k in ct.lower():
                return v
    m = re.search(r"\.(png|jpe?g|gif|webp|svg)(?:[?#]|$)", url, re.IGNORECASE)
    if m:
        return "." + m.group(1).lower().replace("jpeg", "jpg")
    if data:
        if data[:8] == b"\x89PNG\r\n\x1a\n":
            return ".png"
        if data[:3] == b"\xff\xd8\xff":
            return ".jpg"
        if data[:6] in (b"GIF87a", b"GIF89a"):
            return ".gif"
        if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
            return ".webp"
    return None


# ----------------------------------------------------------------------------
# CDX: найти снимок для статьи без готового wayback-URL
# ----------------------------------------------------------------------------

def cdx_find_snapshot(aid: str) -> tuple[str, str] | None:
    """Перебирает возможные URL статьи, ищет последний 200-й HTML-снимок.
    Возвращает (snapshot_url, timestamp) или None."""
    candidates = [
        f"https://habr.com/ru/articles/{aid}/",
        f"https://habr.com/ru/articles/{aid}",
        f"https://habr.com/ru/post/{aid}/",
        f"https://habr.com/post/{aid}/",
        f"https://habrahabr.ru/post/{aid}/",
        f"https://habrahabr.ru/post/{aid}",
    ]
    for cand in candidates:
        # ВАЖНО: два filter -> список кортежей, а не dict (dict схлопнет ключи)
        params = urllib.parse.urlencode([
            ("url", cand), ("output", "json"),
            ("fl", "timestamp,original,statuscode,mimetype"),
            ("filter", "statuscode:200"),
            ("filter", "mimetype:text/html"),
            ("limit", "-50"),   # последние 50 снимков
        ])
        status, _, body = fetch_wayback(f"{wh.CDX_URL}?{params}", timeout=60)
        if status != 200 or not body or body.lstrip()[:1] != b"[":
            continue
        try:
            rows = json.loads(body.decode("utf-8", errors="replace"))
        except json.JSONDecodeError:
            continue
        if len(rows) < 2:
            continue
        # строки отсортированы по времени; берём последнюю подходящую
        for r in reversed(rows[1:]):
            ts, original = r[0], r[1]
            if original and "habr" in original:
                return f"https://web.archive.org/web/{ts}/{original}", ts
    return None


# ----------------------------------------------------------------------------
# HTML → Markdown (+ сырой HTML тела, + список картинок)
# ----------------------------------------------------------------------------

class HabrArticleParser(HTMLParser):
    """Извлекает из страницы хабра тело статьи, конвертирует в Markdown
    и собирает картинки. Пишет и сырой HTML тела (original.html)."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.in_body = False
        self.body_div_depth = 0
        self.div_depth = 0
        self.title_parts: list[str] = []
        self.in_title = False
        self.md: list[str] = []
        self.raw: list[str] = []          # сырой HTML тела
        self.images: list[dict] = []      # {src, alt, placeholder}
        self.skip_depth = 0              # script/style/noscript
        self.in_pre = False
        self.pre_lang = ""
        self.pre_buf: list[str] = []
        self.in_code = False
        self.list_stack: list[str] = []
        self.li_open = False
        self.quote_depth = 0
        self.table_rows: list[list[str]] | None = None
        self.cell_buf: list[str] | None = None
        self.link_stack: list[dict] = []
        self.strong_depth = 0
        self.em_depth = 0
        self.figcaption = False
        self.img_counter = 0

    # --- helpers ---
    def emit(self, text: str):
        if self.in_body and not self.in_pre:
            self.md.append(text)

    def classes(self, attrs) -> str:
        for k, v in attrs:
            if k == "class":
                return v or ""
        return ""

    # --- теги ---
    def handle_starttag(self, tag, attrs):
        ad = dict(attrs)
        cls = self.classes(attrs)

        if tag == "title":
            self.in_title = True
            return
        if tag in ("script", "style", "noscript"):
            self.skip_depth += 1
            return

        if tag == "div":
            self.div_depth += 1
            if not self.in_body and any(h in cls for h in BODY_CLASS_HINTS):
                self.in_body = True
                self.body_div_depth = self.div_depth

        if not self.in_body:
            return
        if self.skip_depth:
            return

        self.raw.append(self.get_starttag_text() or f"<{tag}>")

        if tag in ("h1", "h2", "h3", "h4", "h5", "h6"):
            level = int(tag[1])
            self.md.append("\n\n" + "#" * min(level, 6) + " ")
        elif tag == "p":
            self.md.append("\n\n")
        elif tag == "br":
            self.md.append("\n")
        elif tag == "hr":
            self.md.append("\n\n---\n\n")
        elif tag == "img":
            src = (ad.get("src") or ad.get("data-src")
                   or ad.get("data-original") or "").strip()
            alt = (ad.get("alt") or "").strip()
            if src:
                src = fix_img_src(src)
                self.img_counter += 1
                ph = f"@@IMG{self.img_counter}@@"
                self.images.append({"src": src, "alt": alt, "placeholder": ph,
                                    "file": None})
                self.md.append(f"\n\n![{alt}]({ph})\n\n")
        elif tag == "a":
            href = (ad.get("href") or "").strip()
            self.link_stack.append({"href": href, "buf": []})
            self.md.append("[")
        elif tag == "pre":
            self.in_pre = True
            self.pre_lang = ""
            m = re.search(r"language-([\w+-]+)", cls)
            if m:
                self.pre_lang = m.group(1)
            else:
                m = re.match(r"([\w+-]+)", cls.strip()) if cls.strip() else None
                if m and m.group(1) not in ("hljs", "code"):
                    self.pre_lang = m.group(1)
            self.pre_buf = []
        elif tag == "code":
            if not self.in_pre:
                self.in_code = True
                self.md.append("`")
            else:
                m = re.search(r"language-([\w+-]+)", cls)
                if m and not self.pre_lang:
                    self.pre_lang = m.group(1)
        elif tag == "blockquote":
            self.quote_depth += 1
            self.md.append("\n\n> ")
        elif tag in ("ul", "ol"):
            self.list_stack.append(tag)
            self.md.append("\n\n")
        elif tag == "li":
            self.li_open = True
            marker = "-" if (not self.list_stack or self.list_stack[-1] == "ul") else "1."
            indent = "  " * max(0, len(self.list_stack) - 1)
            self.md.append(f"\n{indent}{marker} ")
        elif tag in ("strong", "b"):
            self.strong_depth += 1
            self.md.append("**")
        elif tag in ("em", "i"):
            self.em_depth += 1
            self.md.append("*")
        elif tag == "table":
            self.table_rows = []
        elif tag == "tr":
            if self.table_rows is not None:
                self.table_rows.append([])
        elif tag in ("td", "th"):
            self.cell_buf = []
        elif tag == "figcaption":
            self.figcaption = True
            self.md.append("\n\n*")

    def handle_endtag(self, tag):
        if tag == "title":
            self.in_title = False
            return
        if tag in ("script", "style", "noscript"):
            self.skip_depth = max(0, self.skip_depth - 1)
            return

        if self.in_body and not self.skip_depth:
            self.raw.append(f"</{tag}>")

            if tag in ("h1", "h2", "h3", "h4", "h5", "h6"):
                self.md.append("\n\n")
            elif tag == "p":
                self.md.append("\n")
            elif tag == "a":
                if self.link_stack:
                    link = self.link_stack.pop()
                    text = "".join(link["buf"]).strip()
                    href = link["href"]
                    if text and href and not href.startswith("#"):
                        self.md.append(f"]({href})")
                    elif text:
                        self.md.append("](" + href + ")" if href else "]")
                    elif href:
                        self.md.append(f"]({href})")
                    else:
                        self.md.append("]")
            elif tag == "pre":
                self.in_pre = False
                code = "".join(self.pre_buf).rstrip("\n")
                lang = self.pre_lang or ""
                self.md.append(f"\n\n```{lang}\n{code}\n```\n\n")
                self.pre_buf = []
            elif tag == "code":
                if self.in_code:
                    self.in_code = False
                    self.md.append("`")
            elif tag == "blockquote":
                self.quote_depth = max(0, self.quote_depth - 1)
                self.md.append("\n\n")
            elif tag in ("ul", "ol"):
                if self.list_stack:
                    self.list_stack.pop()
                self.md.append("\n\n")
            elif tag == "li":
                self.li_open = False
            elif tag in ("strong", "b"):
                self.strong_depth = max(0, self.strong_depth - 1)
                self.md.append("**")
            elif tag in ("em", "i"):
                self.em_depth = max(0, self.em_depth - 1)
                self.md.append("*")
            elif tag in ("td", "th"):
                if self.cell_buf is not None and self.table_rows and self.table_rows[-1] is not None:
                    cell = "".join(self.cell_buf).strip().replace("|", "\\|")
                    self.table_rows[-1].append(cell)
                self.cell_buf = None
            elif tag == "tr":
                pass
            elif tag == "table":
                if self.table_rows:
                    self._flush_table()
                self.table_rows = None
            elif tag == "figcaption":
                self.figcaption = False
                self.md.append("*\n\n")

        if tag == "div":
            if self.in_body and self.div_depth == self.body_div_depth:
                self.in_body = False
            self.div_depth = max(0, self.div_depth - 1)

    def _flush_table(self):
        rows = [r for r in self.table_rows if r]
        if not rows:
            return
        self.md.append("\n\n")
        width = max(len(r) for r in rows)
        for r in rows:
            r = r + [""] * (width - len(r))
            self.md.append("| " + " | ".join(r) + " |\n")
        self.md.append("|" + " --- |" * width + "\n\n")

    def handle_data(self, data):
        if self.in_title:
            self.title_parts.append(data)
            return
        if not self.in_body or self.skip_depth:
            return
        self.raw.append(html_mod.escape(data))
        if self.in_pre:
            self.pre_buf.append(data)
            return
        if self.link_stack:
            self.link_stack[-1]["buf"].append(data)
        if self.cell_buf is not None:
            self.cell_buf.append(data)
        if data.strip() or (self.in_body and not self.in_pre):
            self.md.append(data)

    # --- результаты ---
    def article_title(self) -> str:
        t = "".join(self.title_parts).strip()
        for sep in (" / Хабр", " / Хабрахабр", " — Хабрахабр", " | Хабр"):
            if t.endswith(sep):
                t = t[: -len(sep)]
                break
        return t.strip()

    def markdown(self) -> str:
        text = "".join(self.md)
        text = re.sub(r"[ \t]+\n", "\n", text)
        text = re.sub(r"\n{3,}", "\n\n", text)
        return text.strip() + "\n"


# ----------------------------------------------------------------------------
# Скачивание картинки
# ----------------------------------------------------------------------------

def download_image(src: str, hidden: bool, ts: str) -> tuple[str | None, bytes]:
    """Скачивает картинку. Для скрытых статей — через Wayback (rate limit),
    для живых — напрямую. Возвращает (content_type|None, data)."""
    if hidden:
        for candidate in (f"https://web.archive.org/web/{ts}id_/{src}",
                          f"https://web.archive.org/web/{src}",
                          f"https://web.archive.org/web/2id_/{src}"):
            status, headers, data = fetch_wayback(candidate, timeout=TIMEOUT_IMG)
            if status == 200 and data and len(data) > 200 \
                    and b"<html" not in data[:300].lower():
                return headers.get("Content-Type", ""), data
        return None, b""
    # живая статья: напрямую
    status, headers, data = fetch(src, timeout=TIMEOUT_IMG)
    if status == 200 and data and len(data) > 200:
        return headers.get("Content-Type", ""), data
    return None, b""


# ----------------------------------------------------------------------------
# Одна статья
# ----------------------------------------------------------------------------

def extract_article(row: dict, out_root: Path, force: bool) -> dict:
    aid = row["id"].strip()
    out_dir = out_root / aid
    meta_path = out_dir / "meta.json"

    hidden = "СКРЫТА" in (row.get("status") or "")
    resume = meta_path.exists()
    if resume and not force:
        try:
            old = json.loads(meta_path.read_text(encoding="utf-8"))
            if old.get("state") == "ok":
                return {"id": aid, "state": "skipped", **old}
        except (json.JSONDecodeError, OSError):
            pass

    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "images").mkdir(exist_ok=True)
    result = {
        "id": aid,
        "title": row.get("title", ""),
        "author": row.get("author", ""),
        "year": row.get("year", ""),
        "url": row.get("url", "").strip(),
        "registry_status": row.get("status", ""),
        "hidden": hidden,
        "snapshot": "",
        "snapshot_ts": "",
        "images_total": 0,
        "images_ok": 0,
        "images": [],
        "md_len": 0,
        "state": "failed",
        "error": "",
    }

    # --- 1. достаём HTML ---
    html_bytes = b""
    if hidden:
        snap = row.get("wayback_snapshot", "").strip()
        if snap:
            result["snapshot"] = snap
            result["snapshot_ts"] = snapshot_ts(snap)
        else:
            found = cdx_find_snapshot(aid)
            if not found:
                result["error"] = "нет снимка в реестре и CDX не нашёл"
                meta_path.write_text(json.dumps(result, ensure_ascii=False, indent=1),
                                     encoding="utf-8")
                return result
            result["snapshot"], result["snapshot_ts"] = found
            log(f"      [CDX] снимок найден: {found}")
        raw_url = snapshot_to_raw(result["snapshot"])
        status, headers, html_bytes = fetch_wayback(raw_url, timeout=wh.GET_TIMEOUT)
        if status != 200 or not html_bytes:
            # фолбэк: без id_ (иногда raw-режим капризничает)
            status, headers, html_bytes = fetch_wayback(result["snapshot"],
                                                        timeout=wh.GET_TIMEOUT)
        if status != 200 or not html_bytes:
            result["error"] = f"снимок не скачался (status={status})"
            meta_path.write_text(json.dumps(result, ensure_ascii=False, indent=1),
                                 encoding="utf-8")
            return result
    else:
        url = result["url"] or f"https://habr.com/ru/articles/{aid}/"
        status, headers, html_bytes = fetch(url, timeout=TIMEOUT_HABR,
                                             headers={"User-Agent": UA_BROWSER})
        if status != 200 or not html_bytes:
            # живая статья могла стать скрытой — фолбэк в архив
            log(f"      [!] habr.com status={status}, пробуем Wayback")
            found = cdx_find_snapshot(aid)
            if found:
                result["snapshot"], result["snapshot_ts"] = found
                hidden = True
                status, headers, html_bytes = fetch_wayback(
                    snapshot_to_raw(result["snapshot"]), timeout=wh.GET_TIMEOUT)
        if status != 200 or not html_bytes:
            result["error"] = f"не скачалось ни с habr, ни из архива (status={status})"
            meta_path.write_text(json.dumps(result, ensure_ascii=False, indent=1),
                                 encoding="utf-8")
            return result

    # --- 2. парсим ---
    html_text = wh.decode_body(html_bytes, headers.get("Content-Type", ""))
    parser = HabrArticleParser()
    try:
        parser.feed(html_text)
        parser.close()
    except Exception as e:
        result["error"] = f"ошибка парсинга: {e}"
        meta_path.write_text(json.dumps(result, ensure_ascii=False, indent=1),
                             encoding="utf-8")
        return result

    title = row.get("title", "").strip() or parser.article_title()
    md = parser.markdown()
    if len(md) < 300:
        result["error"] = f"тело статьи не найдено или пустое (md={len(md)} симв.)"
        (out_dir / "raw_page.html").write_text(html_text, encoding="utf-8")
        meta_path.write_text(json.dumps(result, ensure_ascii=False, indent=1),
                             encoding="utf-8")
        return result

    # --- 3. картинки ---
    images = [im for im in parser.images if is_content_image(im["src"])]
    # дедуп по src
    seen: dict[str, dict] = {}
    for im in images:
        if im["src"] not in seen:
            seen[im["src"]] = im
    images = list(seen.values())
    result["images_total"] = len(images)

    import hashlib
    for n, im in enumerate(images, 1):
        src = im["src"]
        ct, data = download_image(src, hidden, result["snapshot_ts"] or "2")
        ext = img_ext(src, ct, data) if data else None
        if data and ext:
            fname = f"img_{n:02d}_{hashlib.md5(src.encode()).hexdigest()[:8]}{ext}"
            (out_dir / "images" / fname).write_bytes(data)
            im["file"] = f"images/{fname}"
            result["images_ok"] += 1
        else:
            # не скачалась — оставляем внешнюю ссылку (для скрытых: на архив)
            im["file"] = None
            fallback = (f"https://web.archive.org/web/{src}" if hidden else src)
            im["fallback_url"] = fallback
        result["images"].append(im)
        if not hidden:
            time.sleep(PAUSE_IMG)

    # подставляем имена файлов в markdown
    for im in result["images"]:
        target = im["file"] or im.get("fallback_url", im["src"])
        md = md.replace(f"]({im['placeholder']})", f"]({target})")
    # страховка от оставшихся плейсхолдеров
    md = re.sub(r"!\[([^\]]*)\]@@IMG(\d+)@@", r"![\1](images/img_\2_missing.png)", md)

    # --- 4. сохраняем ---
    result["title"] = title
    result["md_len"] = len(md)
    result["state"] = "ok" if result["images_ok"] == result["images_total"] else "partial"
    result["raw_html_len"] = len(html_bytes)

    header = (
        f"---\n"
        f"id: {aid}\n"
        f"title: \"{title.replace(chr(34), '″')}\"\n"
        f"author: \"{(row.get('author') or '').replace(chr(34), '″')}\"\n"
        f"year: {row.get('year', '')}\n"
        f"source_url: {result['url']}\n"
        f"wayback: {result['snapshot']}\n"
        f"registry_status: {row.get('status', '')}\n"
        f"---\n\n"
    )
    (out_dir / "original.md").write_text(header + md, encoding="utf-8")
    (out_dir / "original.html").write_text(
        "<!-- тело статьи (реконструкция из потока HTMLParser) -->\n"
        + "".join(parser.raw), encoding="utf-8")
    meta_path.write_text(json.dumps(result, ensure_ascii=False, indent=1),
                         encoding="utf-8")
    return result


# ----------------------------------------------------------------------------
# main
# ----------------------------------------------------------------------------

def main() -> int:
    ap = argparse.ArgumentParser(description="Выгрузка статей habr из реестра с картинками")
    ap.add_argument("--registry", type=Path, default=DEFAULT_REGISTRY)
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT)
    ap.add_argument("--only", default="", help="список id через запятую")
    ap.add_argument("--limit", type=int, default=None, help="обработать первые N строк")
    ap.add_argument("--force", action="store_true", help="перезаписать уже готовые")
    ap.add_argument("--archive-rate", type=float, default=wh.ARCHIVE_RATE,
                    help="лимит запросов к web.archive.org в минуту (default: 5)")
    args = ap.parse_args()

    wh.ARCHIVE_LIMITER.limit = max(1, int(args.archive_rate))
    rows = list(csv.DictReader(args.registry.open(encoding="utf-8")))
    if args.only:
        wanted = {x.strip() for x in args.only.split(",") if x.strip()}
        rows = [r for r in rows if r["id"].strip() in wanted]
    if args.limit:
        rows = rows[: args.limit]

    log(f"[extract] статей к обработке: {len(rows)} "
        f"(скрытых: {sum(1 for r in rows if 'СКРЫТА' in r.get('status', ''))})")
    log(f"[rate] web.archive.org: {wh.ARCHIVE_LIMITER.limit}/{int(wh.ARCHIVE_LIMITER.window)}с\n")

    args.out.mkdir(parents=True, exist_ok=True)
    manifest_path = args.out / "manifest.csv"
    manifest: dict[str, dict] = {}
    if manifest_path.exists():
        with manifest_path.open(encoding="utf-8", newline="") as fh:
            for r in csv.DictReader(fh):
                manifest[r["id"]] = r

    wh._install_ctrl_c()
    done = ok = partial = failed = 0
    t0 = time.time()

    def save_manifest():
        cols = ["id", "title", "author", "hidden", "state", "images_total",
                "images_ok", "md_len", "url", "snapshot", "error"]
        with manifest_path.open("w", encoding="utf-8", newline="") as fh:
            w = csv.writer(fh)
            w.writerow(cols)
            for r in manifest.values():
                w.writerow([r.get(c, "") for c in cols])

    try:
        for i, row in enumerate(rows, 1):
            aid = row["id"].strip()
            hidden = "СКРЫТА" in (row.get("status") or "")
            tag = "СКРЫТА " if hidden else "ЖИВА   "
            log(f"[{i}/{len(rows)}] {tag} id={aid} «{(row.get('title') or '')[:60]}»")
            try:
                res = extract_article(row, args.out, args.force)
            except Exception as e:
                res = {"id": aid, "state": "failed", "error": f"исключение: {e}",
                       "title": row.get("title", ""), "author": "", "hidden": hidden,
                       "images_total": 0, "images_ok": 0, "md_len": 0,
                       "url": row.get("url", ""), "snapshot": ""}
                log(f"      !!! исключение: {e}", file=sys.stderr)
            manifest[aid] = res
            done += 1
            state = res.get("state", "")
            if state == "ok":
                ok += 1
            elif state in ("partial",):
                partial += 1
            elif state != "skipped":
                failed += 1
            if state == "skipped":
                log(f"      пропущено (уже готово)")
            else:
                log(f"      {state}: картинок {res.get('images_ok', 0)}/"
                    f"{res.get('images_total', 0)}, md {res.get('md_len', 0)} симв."
                    + (f", ошибка: {res.get('error', '')}" if res.get("error") else ""))
            if not hidden and state != "skipped":
                time.sleep(PAUSE_HABR)
            if i % 10 == 0:
                save_manifest()
                log(f"[checkpoint] {i}/{len(rows)}, ok={ok}, partial={partial}, "
                    f"failed={failed}, прошло {int(time.time() - t0)}с")
    except wh.Interrupted:
        log("\n[!] Прервано — сохраняю манифест", file=sys.stderr)
    finally:
        save_manifest()

    log(f"\n[итог] обработано {done}: ok={ok}, partial={partial}, failed={failed}")
    log(f"[итог] время: {int(time.time() - t0)}с; манифест: {manifest_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
