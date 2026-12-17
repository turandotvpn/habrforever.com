#!/usr/bin/env python3
"""
Генерация контента Astro-сайта из articles_2026/.

  articles_2026/<id>/article_2026.md  →  site/src/content/articles/<id>/index.md
  articles_2026/<id>/images/*         →  site/src/content/articles/<id>/images/*
  реестр                              →  site/src/data/registry.json

Картинки лежат рядом со статьёй (colocated) — Astro image service
сам конвертирует их в WebP, добавляет width/height и хешированные имена.
Ссылки в markdown — относительные: ![alt](./images/x.png).
Заголовки в теле понижаются на 1 уровень (на странице — ровно один h1).

Запуск: python3 site/build_content.py
"""

from __future__ import annotations

import csv
import json
import re
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent          # корень проекта
SRC = ROOT / "articles_2026"
DST = ROOT / "site" / "src" / "content" / "articles"
REGISTRY = ROOT / "habr_vpn_FINAL_registry.csv"
SITE = Path(__file__).resolve().parent

FM_RE = re.compile(r"^---\n(.*?)\n---\n", re.S)
IMG_RE = re.compile(r"!\[([^\]]*)\]\(\s*(?:\./)?(images/[^)\s]+)\s*\)")


def tldr_of(body: str, limit: int = 130) -> str:
    """Чистое краткое описание из TL;DR статьи (без хвоста — он уникальный)."""
    m = re.search(r"## TL;DR[^\n]*\n+(.{60,400}?)(\n\n|$)", body, re.S)
    text = (m.group(1) if m else body[:400]).replace("\n", " ")
    text = re.sub(r"\*\*|\*|`|#|\[([^\]]*)\]\([^)]*\)", r"\1", text)
    text = re.sub(r"\s+", " ", text).strip()
    return (text[:limit - 1].rsplit(" ", 1)[0] + "…") if len(text) > limit else text


def approx_date(year: str) -> str:
    """Год публикации → ISO-дата для JSON-LD datePublished."""
    m = re.search(r"(19|20)\d{2}", str(year))
    return f"{m.group(0)}-01-01" if m else "2020-01-01"


def parse_fm(text: str) -> tuple[dict, str]:
    m = FM_RE.match(text)
    if not m:
        return {}, text
    fm = {}
    for line in m.group(1).splitlines():
        if ":" in line:
            k, v = line.split(":", 1)
            fm[k.strip()] = v.strip().strip('"')
    return fm, text[m.end():]


def demote_headings(body: str) -> str:
    """h1→h2 ... и выравнивание иерархии: пропуски уровней (h2→h4) в
    оригинальных статьях прижимаются к соседнему уровню (a11y: Lighthouse)."""
    out = []
    in_fence = False
    prev_level = 1  # h1 — заголовок страницы
    for line in body.splitlines(keepends=True):
        if line.lstrip().startswith("```"):
            in_fence = not in_fence
            out.append(line)
            continue
        if not in_fence:
            m = re.match(r"^(#{1,5})(\s+)(.*)$", line)
            if m:
                lvl = min(6, len(m.group(1)) + 1)      # понижение на 1
                lvl = min(lvl, prev_level + 1)          # без пропусков
                line = "#" * lvl + m.group(2) + m.group(3) + ("\n" if line.endswith("\n") else "")
                prev_level = lvl
        out.append(line)
    return "".join(out)


def main() -> int:
    if DST.exists():
        shutil.rmtree(DST)
    DST.mkdir(parents=True)

    reg = {r["id"].strip(): r for r in csv.DictReader(REGISTRY.open(encoding="utf-8"))}
    entries = []

    for d in sorted(SRC.iterdir(), key=lambda p: p.name):
        if not d.is_dir():
            continue
        aid = d.name
        f = d / "article_2026.md"
        if not f.exists():
            continue
        fm, body = parse_fm(f.read_text(encoding="utf-8"))
        r = reg.get(aid, {})

        # картинки кладём рядом со статьёй (colocated assets → sharp/WebP).
        # Анимированные GIF — исключение: sharp не переваривает много кадров,
        # их кладём в public/ как есть (абсолютная ссылка, без обработки).
        n_img = 0
        img_src = d / "images"
        art_dir = DST / aid
        art_dir.mkdir()
        public_imgs = {}   # имя файла → публичный URL
        if img_src.is_dir():
            (art_dir / "images").mkdir()
            for p in sorted(img_src.iterdir()):
                if not p.is_file():
                    continue
                n_img += 1
                if p.suffix.lower() == ".gif":
                    dst = Path("public") / "articles" / aid / "images" / p.name
                    dst.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(p, dst)
                    public_imgs[p.name] = f"/articles/{aid}/images/{p.name}"
                else:
                    shutil.copy2(p, art_dir / "images" / p.name)

        body = IMG_RE.sub(
            lambda m: f"![{m.group(1)}]({public_imgs.get(Path(m.group(2)).name, './' + m.group(2))})",
            body,
        )
        # страховка: относительные пути без ./ (гифы уже абсолютные — их не трогаем)
        body = re.sub(r"\]\((?!/)(images/)", "](./", body)

        body = demote_headings(body)

        is_hidden = ("СКРЫТА" in (fm.get("original_status") or r.get("status") or "")
                     or fm.get("original_status") == "СКРЫТА")

        meta = {
            "id": aid,
            "title": fm.get("title") or r.get("title") or f"Статья {aid}",
            "topic": fm.get("topic") or "misc",
            "author": fm.get("original_author") or r.get("author") or "",
            "year": fm.get("original_year") or r.get("year") or "",
            "datePublished": approx_date(fm.get("original_year") or r.get("year") or ""),
            "url": fm.get("original_url") or r.get("url") or "",
            "wayback": fm.get("wayback") or r.get("wayback_snapshot") or "",
            "status": "hidden" if is_hidden else "live",
            "bespoke": fm.get("bespoke") == "true",
            "images": n_img,
            # описание для meta description: TL;DR + уникальный хвост
            # (если у статей одной темы TL;DR совпадает, дублей не будет)
            "description": (
                f"{tldr_of(body)} Архив: id {aid}, "
                f"{'скрыта на Хабре' if is_hidden else 'доступна'}, "
                f"актуализация 2026."
            ),
        }

        # YAML front matter (экранируем кавычки)
        def q(v: str) -> str:
            return '"' + str(v).replace('\\', '\\\\').replace('"', '\\"') + '"'
        lines = ["---"]
        for k, v in meta.items():
            if isinstance(v, bool):
                lines.append(f"{k}: {'true' if v else 'false'}")
            elif isinstance(v, int):
                lines.append(f"{k}: {v}")
            else:
                lines.append(f"{k}: {q(str(v))}")
        lines.append("---")
        lines.append("")
        (art_dir / "index.md").write_text("\n".join(lines) + body, encoding="utf-8")
        entries.append(meta)

    # данные для фильтров/счётчиков
    data_dir = Path(__file__).resolve().parent / "src" / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    (data_dir / "registry.json").write_text(
        json.dumps(entries, ensure_ascii=False, indent=1), encoding="utf-8")

    hidden = sum(1 for e in entries if e["status"] == "hidden")
    imgs = sum(e["images"] for e in entries)
    print(f"[build_content] статей: {len(entries)} (скрытых: {hidden}, bespoke: "
          f"{sum(1 for e in entries if e['bespoke'])}), картинок: {imgs}")
    print(f"[build_content] → {DST}, {data_dir / 'registry.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
