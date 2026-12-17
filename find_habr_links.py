#!/usr/bin/env python3
"""
Сбор всех ссылок на habr.com из дампов реестра z-i (каталог z-i-master).

Дампы: CSV в кодировке CP1251, разделитель ';', колонки:
    ip;domain;url;description;court_decision;date

Что делает:
  - рекурсивно читает *.csv, *.csv.gz, *.txt, *.md (включая gz);
  - вытаскивает все http(s)://... из каждой строки;
  - оставляет только URL, чей хост относится к habr.com (по умолчанию)
    или к любому "habr-подобному" зеркалу (флаг --all-habr);
  - пишет уникальные ссылки в habr_links.txt и подробный habr_links.csv.

Примеры:
  python3 find_habr_links.py
  python3 find_habr_links.py --all-habr
  python3 find_habr_links.py --dir ./z-i-master --out ./habr_links.txt
"""

from __future__ import annotations

import argparse
import csv
import gzip
import re
import sys
from collections import Counter
from pathlib import Path
from urllib.parse import urlparse

HERE = Path(__file__).resolve().parent
DEFAULT_DIR = HERE / "z-i-master"
DEFAULT_TXT = HERE / "habr_links.txt"
DEFAULT_CSV = HERE / "habr_links.csv"

URL_RE = re.compile(r"https?://[^\s;\"'<>()\[\]{},]+", re.IGNORECASE)
SCAN_SUFFIXES = (".csv", ".csv.gz", ".txt", ".md", ".json", ".gz")


def iter_lines(path: Path):
    """Построчно читает файл (в т.ч. gzip), подбирая кодировку utf-8 / cp1251."""
    opener = gzip.open if path.suffix == ".gz" else open
    with opener(path, "rb") as fh:
        for raw in fh:
            for enc in ("utf-8", "cp1251"):
                try:
                    yield raw.decode(enc)
                    break
                except UnicodeDecodeError:
                    continue
            else:
                yield raw.decode("utf-8", errors="replace")


def clean_url(url: str) -> str:
    """Обрезает хвостовую пунктуацию и мусор, прилипший к URL в дампе."""
    url = url.rstrip("\r\n\t .,'\"”)>]}")
    # в дампе встречаются битые символы после декодирования — не даём им попасть в URL
    url = url.replace("\ufffd", "")
    return url


def host_of(url: str) -> str:
    try:
        return (urlparse(url).hostname or "").lower().rstrip(".")
    except ValueError:
        return ""


def is_habr_host(host: str, all_habr: bool) -> bool:
    if not host:
        return False
    if all_habr:
        # любая метка домена содержит "habr": habr.com, m.habr.com,
        # filkhabr.com, blog.filkhabr.com, habrahabr.ru, ...
        return any("habr" in label for label in host.split("."))
    # строгий режим: ровно habr.com и его поддомены
    return host == "habr.com" or host.endswith(".habr.com")


def collect(directory: Path, all_habr: bool):
    files = sorted(
        p for p in directory.rglob("*")
        if p.is_file() and str(p).lower().endswith(SCAN_SUFFIXES)
    )
    if not files:
        raise SystemExit(f"В каталоге {directory} не найдено файлов {SCAN_SUFFIXES}")

    found: dict[str, dict] = {}
    mirror_counter: Counter = Counter()
    total_lines = 0

    for path in files:
        for line_no, line in enumerate(iter_lines(path), 1):
            total_lines += 1
            if line.startswith("Updated:"):
                continue
            parts = line.split(";")
            court = parts[4].strip() if len(parts) > 4 else ""
            date = parts[5].strip() if len(parts) > 5 else ""

            for match in URL_RE.finditer(line):
                url = clean_url(match.group(0))
                host = host_of(url)
                if not host:
                    continue
                strict_ok = is_habr_host(host, all_habr=False)
                mirror_ok = is_habr_host(host, all_habr=True)
                if mirror_ok and not strict_ok:
                    mirror_counter[host] += 1
                if not (strict_ok or (all_habr and mirror_ok)):
                    continue

                src = f"{path.relative_to(directory)}:{line_no}"
                if url in found:
                    if src not in found[url]["sources"]:
                        found[url]["sources"].append(src)
                    if date and not found[url]["date"]:
                        found[url]["date"] = date
                else:
                    found[url] = {
                        "url": url,
                        "host": host,
                        "scheme": urlparse(url).scheme,
                        "sources": [src],
                        "court": court,
                        "date": date,
                        "kind": "habr.com" if strict_ok else "mirror",
                    }

    return found, files, total_lines, mirror_counter


def main() -> int:
    ap = argparse.ArgumentParser(description="Найти все ссылки habr.com в дампах z-i-master")
    ap.add_argument("--dir", type=Path, default=DEFAULT_DIR, help=f"каталог с дампами (по умолчанию {DEFAULT_DIR})")
    ap.add_argument("--out", type=Path, default=DEFAULT_TXT, help=f"вывод: список URL (по умолчанию {DEFAULT_TXT})")
    ap.add_argument("--csv", type=Path, default=DEFAULT_CSV, help=f"вывод: CSV с метаданными (по умолчанию {DEFAULT_CSV})")
    ap.add_argument(
        "--all-habr", action="store_true",
        help="включить зеркала (filkhabr.com, habrahabr.ru и любые домены с 'habr')",
    )
    args = ap.parse_args()

    if not args.dir.is_dir():
        raise SystemExit(f"Каталог не найден: {args.dir}")

    found, files, total_lines, mirrors = collect(args.dir, args.all_habr)
    rows = sorted(found.values(), key=lambda r: (r["host"], r["url"]))

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.csv.parent.mkdir(parents=True, exist_ok=True)

    with args.out.open("w", encoding="utf-8") as fh:
        for row in rows:
            fh.write(row["url"] + "\n")

    with args.csv.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.writer(fh)
        writer.writerow(["url", "host", "scheme", "kind", "court_decision", "date", "sources"])
        for row in rows:
            writer.writerow([
                row["url"], row["host"], row["scheme"], row["kind"],
                row["court"], row["date"], "|".join(row["sources"]),
            ])

    by_host = Counter(r["host"] for r in rows)
    print(f"Просканировано файлов: {len(files)}, строк: {total_lines:,}")
    print(f"Найдено уникальных ссылок: {len(rows)}")
    for host, n in by_host.most_common():
        print(f"  {host}: {n}")
    print(f"Записано: {args.out}")
    print(f"Записано: {args.csv}")

    if not args.all_habr and mirrors:
        extra = sum(mirrors.values())
        print(
            f"\nВнимание: в дампах есть ещё {extra} упоминаний habr-зеркал "
            f"(например {', '.join(list(mirrors)[:3])}).\n"
            f"Запустите с --all-habr, чтобы включить их тоже.",
            file=sys.stderr,
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
