#!/usr/bin/env python3
"""
Поиск удалённых статей habr.com в Wayback Machine (Web Archive) через CDX API.

Пайплайн:
  1. CDX API: web.archive.org/cdx/search/cdx?url=habr.com*&collapse=urlkey
     → список всех сохранённых URL статей habr.com.
  2. Проверка оригинала: GET habr.com/... → оставляем только 404 (удалено)
     и 451 («недоступно по юридическим причинам»).
  3. Скачивание кэша: web.archive.org/web/<ts>id_/<original> (raw HTML без
     баннера архива) → текст статьи.
  4. Фильтр по ключевым словам: VPN, ВПН, WireGuard, Xray, Shadowsocks и т.д.

Во ВСЕ запросы к web.archive.org встроен rate limiter: не более 5 запросов
в минуту (скользящее окно, регулируется --archive-rate).

Управление:
  --keywords         — только статьи с этими ключевыми словами (путь/список через запятую)
  --statuses 404,451 — какие статусы оригинала считать «удалёнными» (default: 404,451)
  --limit N          — ограничить число URL из CDX (для теста)
  --offset-from FILE — проверить только URL из файла (напр. habr_links.txt)
  --no-check         — не проверять оригинал, брать всё из архива
  --archive-rate N   — лимит запросов к архиву в минуту (default: 5)

Примеры:
  python3 wayback_habr.py --limit 200
  python3 wayback_habr.py --keywords 'VPN,WireGuard' --statuses 404,451
  python3 wayback_habr.py --offset-from habr_links.txt

Полезные ссылки-запросы (вставить в браузер):
  http://web.archive.org/cdx/search/cdx?url=habr.com/ru/articles/*&output=text&collapse=urlkey&fl=original,timestamp,statuscode
  http://web.archive.org/cdx/search/cdx?url=habr.com/post/*&output=text
  http://web.archive.org/cdx/search/cdx?url=habrahabr.ru/post/*&output=text   (старый формат ссылок)
"""

from __future__ import annotations

import argparse
import csv
import gzip
import html as html_mod
import json
import re
import signal
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import zlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT_DIR = HERE / "wayback_results"
ARTICLES_DIR = OUT_DIR / "articles"

CDX_URL = "https://web.archive.org/cdx/search/cdx"
HABR_HOST = "habr.com"
UA = "Mozilla/5.0 (compatible; habrforever-research/1.0)"

DEFAULT_KEYWORDS = [
    # английские / аббревиатуры
    "vpn", "wireguard", "wg-easy", "xray", "v2ray", "shadowsocks", "outline",
    "openvpn", "amnezia", "tor", "vless", "trojan", "piVPN", "ikev2", "l2tp",
    "pptp", "sing-box", "hysteria", "tailscale", "headscale", "netbird",
    "3x-ui", "marzban", "reality", "cloak", "obfs4", "brdgo", "brook",
    # русские
    "впн", "обфускация", "прокси", "провайдер", "роскомнадзор", "цензура",
]

# шаблоны страниц-статей habr (в т.ч. старые форматы)
ARTICLE_PATTERNS = [
    re.compile(r"^/ru/articles/\w+/?$"),
    re.compile(r"^/post/\d+/?$"),
    re.compile(r"^/ru/post/\d+/?$"),
    re.compile(r"^/company/[^/]+/(blog|articles)/\d+/?$"),
    re.compile(r"^/ru/company/[^/]+/(blog|articles)/\d+/?$"),
]

HEAD_TIMEOUT = 20
GET_TIMEOUT = 60
SLEEP_BETWEEN = 1.0        # пауза между запросами к оригиналу (habr.com)
ARCHIVE_HOST = "web.archive.org"
ARCHIVE_RATE = 5           # не больше 5 запросов к архиву...
ARCHIVE_WINDOW = 60.0      # ...за скользящие 60 секунд


# ----------------------------------------------------------------------------
# HTTP helpers
# ----------------------------------------------------------------------------

class Interrupted(Exception):
    pass


class RateLimiter:
    """Rate limiter со скользящим окном: не более `limit` запросов за `window` сек.
    Применяем ко всем запросам к web.archive.org (CDX + снимки)."""

    def __init__(self, limit: int = ARCHIVE_RATE, window: float = ARCHIVE_WINDOW):
        self.limit = max(1, limit)
        self.window = window
        self._stamps: list[float] = []

    def acquire(self) -> None:
        while True:
            now = time.monotonic()
            self._stamps = [t for t in self._stamps if now - t < self.window]
            if len(self._stamps) < self.limit:
                self._stamps.append(now)
                return
            # спим до момента, когда самый старый запрос «выпадет» из окна
            wait = self.window - (now - self._stamps[0]) + 0.05
            print(f"      [rate] лимит {self.limit}/{int(self.window)}с к архиву — ждём {wait:.1f}s",
                  flush=True)
            time.sleep(wait)

    def relax(self) -> None:
        """Сброс после долгого ожидания (ретраи уже съели паузу)."""
        self._stamps = []


ARCHIVE_LIMITER = RateLimiter()


def archive_request(url: str, timeout: int = GET_TIMEOUT, method: str = "GET",
                    max_bytes: int | None = None):
    """http_request, но с соблюдением лимита запросов к web.archive.org."""
    if ARCHIVE_HOST in (urllib.parse.urlsplit(url).hostname or ""):
        ARCHIVE_LIMITER.acquire()
    return http_request(url, timeout=timeout, method=method, max_bytes=max_bytes)


def _install_ctrl_c():
    def handler(signum, frame):
        raise Interrupted()
    signal.signal(signal.SIGINT, handler)


def _decode_content_encoding(data: bytes, headers: dict) -> bytes:
    """Wayback (особенно режим id_) отдаёт снимок с Content-Encoding оригинала
    (часто gzip), даже если клиент не просил сжатие — распаковываем сами."""
    enc = (headers.get("Content-Encoding") or headers.get("content-encoding") or "").lower().strip()
    if not enc or not data:
        return data
    try:
        if "gzip" in enc:
            return gzip.decompress(data)
        if "deflate" in enc:
            try:
                return zlib.decompress(data)
            except zlib.error:
                return zlib.decompress(data, -zlib.MAX_WBITS)
        if "br" in enc:
            import brotli  # опционально, если установлен
            return brotli.decompress(data)
    except Exception:
        return data
    return data


def http_request(url: str, timeout: int = HEAD_TIMEOUT, method: str = "GET",
                 max_bytes: int | None = None):
    """GET/HEAD через urllib. Возвращает (status, headers, bytes|None).
    Сам распаковывает gzip/deflate (см. _decode_content_encoding)."""
    req = urllib.request.Request(url, method=method, headers={"User-Agent": UA})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = resp.read(max_bytes) if max_bytes is not None else resp.read()
            headers = dict(resp.headers)
            data = _decode_content_encoding(data, headers)
            return resp.status, headers, data
    except urllib.error.HTTPError as e:
        # для HEAD тело не читаем
        try:
            if method == "HEAD":
                return e.code, dict(e.headers or {}), None
            data = e.read(max_bytes) if max_bytes is not None else e.read()
            data = _decode_content_encoding(data, dict(e.headers or {}))
        except Exception:
            data = None
        return e.code, dict(e.headers or {}), data
    except (urllib.error.URLError, TimeoutError, OSError):
        return None, {}, None


# ----------------------------------------------------------------------------
# 1. CDX
# ----------------------------------------------------------------------------

def cdx_query(patterns: list[str], limit: int | None) -> list[dict]:
    """Опрашивает CDX API по нескольким маскам URL, возвращает записи."""
    all_rows: dict[str, dict] = {}

    for pattern in patterns:
        # ВАЖНО: для масок с '*' НЕ добавляем matchType=prefix — CDX сам
        # понимает wildcard. matchType=prefix вместе с '*' даёт пустой результат.
        params = [
            ("url", pattern),
            ("output", "json"),
            ("collapse", "urlkey"),
            ("fl", "urlkey,timestamp,original,mimetype,statuscode,digest"),
            ("filter", "statuscode:200"),
            ("filter", "mimetype:text/html"),
        ]
        if limit:
            params.append(("limit", str(limit)))
        url = CDX_URL + "?" + urllib.parse.urlencode(params)

        print(f"[CDX] {pattern} ...", flush=True)
        for attempt in range(5):
            status, _, body = archive_request(url, timeout=120, max_bytes=256 * 1024 * 1024)
            # Архив периодически отдаёт HTML-заглушку "Temporarily Offline"
            # или 429 Too Many Requests вместо JSON — отличаем по первому байту.
            is_json = body and body.lstrip()[:1] == b"["
            if status == 200 and is_json:
                try:
                    rows = json.loads(body.decode("utf-8", errors="replace"))
                except json.JSONDecodeError:
                    rows = []
                if not rows:
                    break
                header = rows[0]
                for r in rows[1:]:
                    rec = dict(zip(header, r))
                    orig = rec.get("original", "")
                    if orig not in all_rows:
                        all_rows[orig] = rec
                print(f"      +{len(rows) - 1} снимков (уникальных теперь {len(all_rows)})", flush=True)
                break
            # Пустое тело при 200 = легитимное «ничего не найдено», не ошибка.
            # HTML-заглушка "Temporarily Offline" тоже приходит с кодом 200,
            # поэтому её отличаем по отсутствию '[' в начале и ретраим.
            if status == 200 and not body:
                print(f"      пустой ответ — считаем «нет снимков»", flush=True)
                break
            wait = 15 * (attempt + 1)
            print(f"      попытка {attempt + 1} не удалась (status={status}, json={bool(is_json)}), ждём {wait}s...",
                  flush=True)
            time.sleep(wait)
            ARCHIVE_LIMITER.relax()  # пауза уже была, окно можно сбросить
        else:
            print(f"      !!! не удалось получить CDX для {pattern}", file=sys.stderr)
        # пауза между масками не нужна: rate limiter держит 5/60с

    return list(all_rows.values())


def is_habr_family(host: str) -> bool:
    """habr.com и поддомены, habrahabr.ru, а также зеркала из реестра z-i
    (filkhabr.com, habr.qqq-ttss.su, habrparser.blogspot.com, ...)."""
    if not host:
        return False
    if is_official_habr(host):
        return True
    return any("habr" in label for label in host.split("."))


def is_article(url: str) -> bool:
    p = urllib.parse.urlsplit(url)
    host = (p.hostname or "").lower()
    if not is_habr_family(host):
        return False
    # официальные домены: только страницы статей по шаблонам
    if is_official_habr(host):
        return any(rx.match(p.path) for rx in ARTICLE_PATTERNS)
    # зеркала из z-i сохраняем целиком — у них свои пути (/p/..., /torrent/...)
    return True


def is_official_habr(host: str) -> bool:
    """habr.com, m.habr.com, habrahabr.ru, www.habrahabr.ru — официальные домены."""
    return (
        host == HABR_HOST or host.endswith("." + HABR_HOST)
        or host == "habrahabr.ru" or host.endswith(".habrahabr.ru")
    )


def article_slug(url: str) -> str:
    """Имя файла для статьи: host + хвост пути (уникально между хостами)."""
    p = urllib.parse.urlsplit(url)
    host = (p.hostname or "x").lower().replace(":", "_")
    tail = p.path.strip("/").split("/")[-1] or hashlib_fallback(url)
    tail = re.sub(r"[^0-9A-Za-z._-]+", "_", f"{host}_{tail}")
    return tail[:100]


def article_key(url: str) -> str:
    """Ключ дедупликации: habrahabr.ru/post/123, habr.com/post/123 и
    habr.com/ru/articles/123 — одна и та же статья (id глобально уникален)."""
    p = urllib.parse.urlsplit(url)
    host = (p.hostname or "").lower()
    if is_official_habr(host):
        m = re.search(r"/(?:post|articles|blog)/(\d+)/?$", p.path)
        if m:
            return f"id:{m.group(1)}"
    return "url:" + url


def hashlib_fallback(url: str) -> str:
    import hashlib
    return hashlib.md5(url.encode()).hexdigest()[:12]


# ----------------------------------------------------------------------------
# 2. Проверка оригинала
# ----------------------------------------------------------------------------

def normalize_url(url: str) -> str:
    """Убирает дефолтный порт :80 / :443, который CDX отдаёт для старых снимков."""
    p = urllib.parse.urlsplit(url)
    netloc = p.netloc
    if p.port in (80, 443) and p.scheme in ("http", "https"):
        host = (p.hostname or "").lower()
        if p.port == 80 and p.scheme == "http" or p.port == 443 and p.scheme == "https":
            netloc = host
    return urllib.parse.urlunsplit((p.scheme, netloc, p.path, p.query, p.fragment))


def check_original(url: str) -> int | None:
    """HEAD оригинального URL. Возвращает HTTP-код или None."""
    url = normalize_url(url)
    status, _, _ = http_request(url, timeout=HEAD_TIMEOUT, method="HEAD")
    if status is None:
        # иногда HEAD режется — пробуем лёгкий GET
        status, _, _ = http_request(url, timeout=HEAD_TIMEOUT, max_bytes=2048)
    return status


# ----------------------------------------------------------------------------
# 3. Качаем из архива
# ----------------------------------------------------------------------------

CHARSET_RE = re.compile(r"charset\s*=\s*[\"']?([a-z0-9_\-]+)", re.IGNORECASE)


def decode_body(body: bytes, ctype: str) -> str:
    """Декодирует HTML: charset из Content-Type, затем <meta charset> в HTML,
    затем utf-8 / cp1251 (старые снимки habrahabr.ru часто в CP1251)."""
    candidates = []
    m = CHARSET_RE.search(ctype or "")
    if m:
        candidates.append(m.group(1))
    m = CHARSET_RE.search(body[:4096].decode("ascii", errors="ignore"))
    if m:
        candidates.append(m.group(1))
    candidates += ["utf-8", "cp1251"]
    for enc in candidates:
        try:
            return body.decode(enc)
        except (UnicodeDecodeError, LookupError):
            continue
    return body.decode("utf-8", errors="replace")


def fetch_archive_snapshot(original: str, timestamp: str) -> tuple[str | None, str | None, bytes | None]:
    """Скачивает сырой HTML из кэша: web.archive.org/web/<ts>id_/<original>.
    Возвращает (контент-тайп, wayback_url, body).
    Ретраит 429 / 5xx / HTML-заглушки «Temporarily Offline» и «abusive bot traffic»."""
    wayback = f"https://web.archive.org/web/{timestamp}id_/{original}"
    for attempt in range(4):
        status, headers, body = archive_request(wayback, timeout=GET_TIMEOUT)
        if status == 200 and body:
            # archive.org иногда отдаёт свою заглушку с кодом 200 вместо статьи
            head = body[:4096]
            if (b"Temporarily Offline" in head
                    or b"suspected abusive bot traffic" in head
                    or b"Internet Archive services" in head):
                wait = 20 * (attempt + 1)
                print(f"      [!] archive.org офлайн/блокирует, ждём {wait}s",
                      flush=True)
                time.sleep(wait)
                ARCHIVE_LIMITER.relax()
                continue
            ctype = headers.get("Content-Type", "")
            if "text/html" not in ctype:
                return ctype, wayback, None
            return ctype, wayback, body
        if status is None or status == 429 or 500 <= (status or 0) < 600:
            wait = 20 * (attempt + 1)
            print(f"      [!] архив ответил status={status}, ждём {wait}s", flush=True)
            time.sleep(wait)
            ARCHIVE_LIMITER.relax()
            continue
        return None, None, None
    return None, None, None


HTML_TITLE_RE = re.compile(r"<title[^>]*>(.*?)</title>", re.IGNORECASE | re.DOTALL)
TAG_RE = re.compile(r"<[^>]+>")
SCRIPT_STYLE_RE = re.compile(r"<(script|style|noscript)\b.*?</\1>", re.IGNORECASE | re.DOTALL)


def html_to_text(html: str) -> str:
    html = SCRIPT_STYLE_RE.sub(" ", html)
    html = re.sub(r"<br\s*/?>", "\n", html, flags=re.IGNORECASE)
    html = re.sub(r"</(p|div|li|h[1-6]|pre|blockquote)>", "\n", html, flags=re.IGNORECASE)
    text = TAG_RE.sub(" ", html)
    text = html_mod.unescape(text)
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n\s*\n+", "\n\n", text)
    return text.strip()


def extract_title(html: str) -> str:
    m = HTML_TITLE_RE.search(html)
    if not m:
        return ""
    return html_mod.unescape(TAG_RE.sub("", m.group(1))).strip()


# ----------------------------------------------------------------------------
# 4. Фильтр по ключевым словам
# ----------------------------------------------------------------------------

def load_keywords(spec: str | None) -> list[str]:
    if not spec:
        return DEFAULT_KEYWORDS
    p = Path(spec)
    if p.is_file():
        items = [ln.strip() for ln in p.read_text(encoding="utf-8").splitlines() if ln.strip()]
        return items
    items = [w.strip() for w in spec.split(",") if w.strip()]
    return items or DEFAULT_KEYWORDS


def match_keywords(text: str, keywords: list[str]) -> list[str]:
    """Возвращает ключевые слова, реально найденные в тексте статьи.
    Короткие слова (<=3 символа, напр. 'tor', 'впн') ищем как отдельное слово,
    чтобы не срабатывать на 'history' / 'впн' внутри других слов."""
    low = text.lower()
    hits: list[str] = []
    for kw in keywords:
        k = kw.lower()
        if re.fullmatch(r"[a-zа-яё0-9]+", k) and len(k) <= 3:
            rx = re.compile(r"(?<!\w)" + re.escape(k) + r"(?!\w)", re.IGNORECASE)
            found = rx.search(text) is not None
        else:
            found = k in low
        if found:
            hits.append(kw)
    return hits


# ----------------------------------------------------------------------------
# main
# ----------------------------------------------------------------------------

def parse_int_list(s: str) -> list[int]:
    out = []
    for part in s.split(","):
        part = part.strip()
        if part:
            out.append(int(part))
    return out


def main() -> int:
    ap = argparse.ArgumentParser(
        description="Поиск удалённых статей habr.com в Wayback Machine (CDX API)",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__.split("Примеры:")[1].split("Полезные")[0] if __doc__ else None,
    )
    ap.add_argument("--patterns", default="",
                    help="список масок CDX через запятую (по умолчанию статьи habr.com во всех форматах)")
    ap.add_argument("--statuses", default="404,451",
                    help="какие HTTP-коды оригинала считать удалёнными (default: 404,451)")
    ap.add_argument("--keywords", default=None,
                    help="список ключевых слов через запятую ИЛИ путь к файлу со словами (default: VPN-набор)")
    ap.add_argument("--limit", type=int, default=None, help="максимум URL из CDX (для теста)")
    ap.add_argument("--offset-from", type=Path, default=None,
                    help="проверять только URL из этого файла (напр. habr_links.txt)")
    ap.add_argument("--no-check", action="store_true",
                    help="не проверять оригинал — обрабатывать всё из архива")
    ap.add_argument("--out-dir", type=Path, default=OUT_DIR, help=f"каталог результатов (по умолчанию {OUT_DIR})")
    ap.add_argument("--min-hits", type=int, default=1,
                    help="минимум ключевых слов в статье, чтобы её сохранить (default: 1)")
    ap.add_argument("--archive-rate", type=float, default=ARCHIVE_RATE,
                    help="максимум запросов к web.archive.org в минуту (default: 5)")
    args = ap.parse_args()

    _install_ctrl_c()
    ARCHIVE_LIMITER.limit = max(1, int(args.archive_rate))
    print(f"[rate] лимит запросов к web.archive.org: {ARCHIVE_LIMITER.limit}/{int(ARCHIVE_LIMITER.window)}с",
          flush=True)
    articles_dir = args.out_dir / "articles"
    articles_dir.mkdir(parents=True, exist_ok=True)
    keywords = load_keywords(args.keywords)
    wanted_statuses = set(parse_int_list(args.statuses))

    # --- источник URL: файл или CDX ---
    cdx_index = {}
    if args.offset_from:
        urls = [
            u.strip() for u in args.offset_from.read_text(encoding="utf-8").splitlines()
            if u.strip()
        ]
        print(f"[SOURCE] {len(urls)} URL из файла {args.offset_from}")
    else:
        patterns = [
            p.strip() for p in args.patterns.split(",") if p.strip()
        ] or [
            "habr.com/ru/articles/*",
            "habr.com/ru/company/*",
            "habr.com/post/*",
            "habr.com/ru/post/*",
            "habr.com/company/*",
            "habrahabr.ru/post/*",     # старый формат ссылок
            "habrahabr.ru/company/*",
        ]
        rows = cdx_query(patterns, args.limit)
        rows = [r for r in rows if is_article(r.get("original", ""))]
        # дедупликация: один и тот же id в старом и новом формате URL = одна статья
        by_key: dict[str, dict] = {}
        for r in rows:
            k = article_key(r["original"])
            if k not in by_key:
                by_key[k] = r
        rows = list(by_key.values())
        urls = [r["original"] for r in rows]
        cdx_index = {r["original"]: r for r in rows}
        print(f"[CDX] всего уникальных статей (после дедупа форматов): {len(urls)}")
        (args.out_dir / "cdx_urls.json").write_text(
            json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8"
        )

    results = []
    checked = 0
    dead = 0
    saved = 0

    def save_csv():
        path = args.out_dir / "report.csv"
        with path.open("w", encoding="utf-8", newline="") as fh:
            w = csv.writer(fh)
            w.writerow(["url", "http_status", "wayback_url", "title", "keywords", "file"])
            for r in results:
                w.writerow([r["url"], r["status"], r["wayback"], r["title"],
                            ";".join(r["keywords"]), r["file"]])
        path2 = args.out_dir / "report.json"
        path2.write_text(json.dumps(results, ensure_ascii=False, indent=1), encoding="utf-8")

    try:
        for i, url in enumerate(urls, 1):
            # --- проверка оригинала ---
            status = None if args.no_check else check_original(url)
            checked += 1

            if args.no_check or (status is not None and status in wanted_statuses):
                if status is not None:
                    dead += 1
                ts = (cdx_index.get(url, {}) or {}).get("timestamp", "")
                if not ts:
                    # точный CDX-поиск для этого URL (например из --offset-from)
                    st, _, body = archive_request(
                        CDX_URL + "?" + urllib.parse.urlencode({
                            "url": url, "output": "json", "fl": "timestamp",
                            "filter": "statuscode:200", "limit": "1",
                        }), timeout=60)
                    if st == 200 and body and body.lstrip()[:1] == b"[":
                        try:
                            rr = json.loads(body.decode("utf-8", errors="replace"))
                            if len(rr) > 1:
                                ts = rr[1][0]
                        except json.JSONDecodeError:
                            pass
                if not ts:
                    results.append({"url": url, "status": status, "wayback": "",
                                    "title": "", "keywords": [], "file": ""})
                    continue

                ctype, wayback_url, body = fetch_archive_snapshot(url, ts)
                # доп. пауза не нужна: rate limiter держит 5 запросов/60с

                if body is None:
                    results.append({"url": url, "status": status, "wayback": wayback_url or "",
                                    "title": "", "keywords": [], "file": ""})
                    continue

                html = decode_body(body, ctype)
                title = extract_title(html)
                text = html_to_text(html)
                hits = match_keywords(text, keywords)

                row = {
                    "url": url, "status": status, "wayback": wayback_url,
                    "title": title, "keywords": hits, "file": "",
                }
                if len(hits) >= args.min_hits:
                    fname = f"{article_slug(url)}.txt"
                    fpath = articles_dir / fname
                    header = (
                        f"URL: {url}\n"
                        f"HTTP-статус оригинала: {status}\n"
                        f"Снимок Wayback: {wayback_url}\n"
                        f"Заголовок: {title}\n"
                        f"Ключевые слова: {', '.join(hits)}\n"
                        + "-" * 72 + "\n\n"
                    )
                    fpath.write_text(header + text, encoding="utf-8")
                    row["file"] = str(fpath)
                    saved += 1
                results.append(row)

                print(f"[{i}/{len(urls)}] {status} {url}  {'→ ' + ', '.join(hits) if hits else '(без ключей)'}",
                      flush=True)
            else:
                if i % 50 == 0 or i == len(urls):
                    print(f"[{i}/{len(urls)}] ... живых пропущено, всего удалённых: {dead}", flush=True)

            if not args.no_check:
                time.sleep(SLEEP_BETWEEN)

            if i % 50 == 0:
                save_csv()

    except Interrupted:
        print("\n[!] Прервано пользователем — сохраняю накопленное...", file=sys.stderr)
    finally:
        save_csv()

    print()
    print(f"Проверено URL:      {checked}")
    print(f"Удалённых (404/451): {dead}")
    print(f"Сохранено статей:   {saved}  →  {articles_dir}")
    print(f"Отчёты:             {args.out_dir / 'report.csv'}, {args.out_dir / 'report.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
