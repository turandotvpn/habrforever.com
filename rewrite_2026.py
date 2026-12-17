#!/usr/bin/env python3
"""
Актуализация выгруженных статей под ноябрь 2026.

Читает articles/<id>/ (выгрузка extract_articles.py), определяет тему
(kb_2026.TOPICS), собирает новую статью 2026 года и прикладывает полный
текст оригинала. Результат:

  articles_2026/<id>/
      article_2026.md   — новая статья (2026-часть + оригинал целиком)
      images/           — копия картинок оригинала
      meta.json         — связи и параметры генерации

Структура 2026-части:
  front matter → шапка происхождения → TL;DR → вступление →
  статус оригинала → тематические секции (KB) → иллюстрации →
  «что изменилось» (KB + скан устаревших упоминаний) → чек-лист →
  вердикт → маркер «ОРИГИНАЛ» (полный исходный текст).

Примеры:
  python3 rewrite_2026.py
  python3 rewrite_2026.py --only 555768,556464
  python3 rewrite_2026.py --include-original no
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import shutil
from pathlib import Path

import kb_2026

HERE = Path(__file__).resolve().parent
DEFAULT_ARTICLES = HERE / "articles"
DEFAULT_OUT = HERE / "articles_2026"

# подстановки плейсхолдеров {ключ} из kb_2026.COMMON
FACTS = dict(kb_2026.COMMON)


# ----------------------------------------------------------------------------
# утилиты
# ----------------------------------------------------------------------------

def slugify(text: str, maxlen: int = 60) -> str:
    trans = str.maketrans("абвгдежзийклмнопрстуфхцчшщъыьэюяАБВГДЕЖЗИЙКЛМНОПРСТУФХЦЧШЩЪЫЬЭЮЯ",
                          "abvgdezhziyklmnoprstufhccss_y_euaABVGDEZHZIYKLMNOPRSTUFHCCSS_Y_EUA")
    s = text.translate(trans).lower()
    s = re.sub(r"[^0-9a-z]+", "-", s).strip("-")
    return s[:maxlen].rstrip("-") or "article"


def detect_topic(title: str, body: str) -> tuple[str, dict]:
    """Тема по заголовку, затем по телу; иначе misc."""
    t = title.lower()
    b = body.lower()
    for name in kb_2026.TOPIC_ORDER:
        topic = kb_2026.TOPICS[name]
        if any(k in t for k in topic.get("title_kw", [])):
            return name, topic
    for name in kb_2026.TOPIC_ORDER:
        topic = kb_2026.TOPICS[name]
        if any(k in b for k in topic.get("body_kw", [])) and topic.get("body_kw"):
            return name, topic
    return "misc", kb_2026.TOPICS["misc"]


# приближённый год публикации по id статьи (хабр-айди последовательные)
YEAR_ANCHORS = [
    (94894, 2009), (103667, 2011), (263557, 2015), (317354, 2016),
    (381573, 2017), (498510, 2019), (549212, 2019), (555768, 2019),
    (568708, 2019), (594877, 2020), (645765, 2020), (695982, 2021),
    (708936, 2021), (709312, 2022), (795337, 2024), (838288, 2025),
    (869340, 2025), (909910, 2026), (959718, 2026), (990000, 2026),
]


def approx_year(aid: str, registry_year: str) -> str:
    y = str(registry_year or "").strip()
    if re.fullmatch(r"(19|20)\d{2}", y):
        return y
    try:
        n = int(aid)
    except ValueError:
        return ""
    if n <= YEAR_ANCHORS[0][0]:
        return str(YEAR_ANCHORS[0][1])
    for (a, ya), (b, yb) in zip(YEAR_ANCHORS, YEAR_ANCHORS[1:]):
        if a <= n <= b:
            return f"≈{ya + (yb - ya) * (n - a) // (b - a)}"
    return str(YEAR_ANCHORS[-1][1])


def dead_mentions(body: str) -> list[str]:
    """Что из текста оригинала безнадёжно устарело (по kb_2026.DEAD_SCAN)."""
    found: list[str] = []
    for rx, note in kb_2026.DEAD_SCAN:
        if re.search(rx, body, re.IGNORECASE):
            if note not in found:
                found.append(note)
    return found


def fill(text: str, extra: dict | None = None) -> str:
    data = dict(FACTS)
    if extra:
        data.update(extra)
    out = text
    for k, v in data.items():
        out = out.replace("{" + k + "}", str(v))
    return out


def year_of(row_meta: dict) -> str:
    y = str(row_meta.get("year") or "").strip()
    return y if re.fullmatch(r"(19|20)\d{2}", y) else ""


def strip_front_matter(md: str) -> str:
    if md.startswith("---"):
        end = md.find("\n---", 3)
        if end != -1:
            return md[end + 4:].lstrip("\n")
    return md


# ----------------------------------------------------------------------------
# сборка статьи 2026
# ----------------------------------------------------------------------------

STATUS_RU = {
    "СКРЫТА": "оригинал скрыт на Habr (HTTP 403/451), доступен только через Wayback Machine",
    "ЖИВА": "оригинал доступен на Habr по состоянию на ноябрь 2026",
}


def build_article(aid: str, art_dir: Path, out_dir: Path,
                  include_original: bool, registry: dict | None = None) -> dict:
    meta = json.loads((art_dir / "meta.json").read_text(encoding="utf-8"))
    orig_md_path = art_dir / "original.md"
    if not orig_md_path.exists():
        return {"id": aid, "state": "no_original"}

    orig_md = orig_md_path.read_text(encoding="utf-8")
    orig_body = strip_front_matter(orig_md)
    # заголовок: сначала реестр (чистый), потом meta выгрузки (парсинг мог склеить мусор)
    reg = registry or {}
    title = (reg.get("title") or "").strip() \
        or (meta.get("title") or f"Статья {aid}").split(" / Хабр")[0]

    topic_name, topic = detect_topic(title, orig_body[:8000])
    year = approx_year(aid, meta.get("year") or reg.get("year"))
    hidden = bool(meta.get("hidden"))
    year_txt = year or "момента публикации"
    from_txt = f"с {year_txt} года" if year else "с момента публикации"

    # ---- шапка ----
    lines: list[str] = []
    lines.append("---")
    lines.append(f'id: "{aid}"')
    lines.append(f'title: "{title.replace(chr(34), "″")} — актуализация 2026"')
    lines.append(f'topic: {topic_name}')
    lines.append(f'original_author: "{(meta.get("author") or "").replace(chr(34), "‰")}"')
    lines.append(f'original_url: {meta.get("url", "")}')
    lines.append(f'original_year: {year}')
    lines.append(f'original_status: {"СКРЫТА" if hidden else "ЖИВА"}')
    lines.append(f'wayback: {meta.get("snapshot", "")}')
    lines.append("updated: 2026-11")
    lines.append("---")
    lines.append("")

    lines.append(f"# {title}")
    lines.append("")
    lines.append(
        "> **Архивное переиздание с актуализацией.** Оригинал опубликован на Habr "
        f"({year_txt}), автор — {meta.get('author') or reg.get('author') or 'неизвестен'}. "
        + (STATUS_RU["СКРЫТА"] if hidden else STATUS_RU["ЖИВА"])
        + (f" Снимок: [Wayback Machine]({meta.get('snapshot')})" if meta.get("snapshot") else "")
        + ". Ниже — редакция ноября 2026: что работает сейчас, что изменилось и "
          "как правильно повторить рецепт сегодня. Полный текст оригинала — в конце, без купюр."
    )
    lines.append("")

    # ---- TL;DR ----
    lines.append("## TL;DR — версия 2026")
    lines.append("")
    lines.append(fill(topic["tl_dr"]).rstrip(".") + ".")
    lines.append("")

    # ---- вступление ----
    lines.append(fill(topic["intro"], {"n_articles": "116"}))
    lines.append("")

    # ---- статус оригинала ----
    lines.append("## Статус оригинала")
    lines.append("")
    lines.append(f"- URL: {meta.get('url') or '—'}")
    lines.append(f"- Статус на Habr: **{meta.get('registry_status') or ('СКРЫТА (403)' if hidden else 'ЖИВА')}**")
    if meta.get("snapshot"):
        lines.append(f"- Снимок: {meta['snapshot']}")
    lines.append(f"- Картинки: {meta.get('images_ok', 0)}/{meta.get('images_total', 0)} сохранено локально")
    lines.append("")

    # ---- секции темы (порядок чуть варьируем по id, чтобы не клоны) ----
    sections = list(topic["sections"])
    rot = int(aid) % max(1, len(sections))
    sections = sections[rot:] + sections[:rot]
    if len(sections) > 2 and int(aid) % 3 == 0:
        sections = sections[:-1]
    for head, text in sections:
        lines.append(f"## {head}")
        lines.append("")
        lines.append(fill(text, {"n_articles": "116"}))
        lines.append("")

    # ---- иллюстрации ----
    imgs = [im for im in meta.get("images", []) if im.get("file")]
    if imgs:
        lines.append("## Иллюстрации из оригинала")
        lines.append("")
        for im in imgs:
            alt = (im.get("alt") or "").replace("[", "(").replace("]", ")")
            lines.append(f"![{alt}]({im['file']})")
        lines.append("")

    # ---- что изменилось ----
    changed = list(topic.get("changed", []))
    dead = dead_mentions(orig_body)
    lines.append(f"## Что изменилось {from_txt}")
    lines.append("")
    for c in changed:
        lines.append(f"- {c}")
    for d in dead[:5]:
        if d not in changed:
            lines.append(f"- в тексте оригинала: {d}")
    lines.append("")

    # ---- чек-лист ----
    if topic.get("checklist"):
        lines.append("## Чек-лист 2026")
        lines.append("")
        for c in topic["checklist"]:
            lines.append(f"- [ ] {c}")
        lines.append("")

    # ---- вердикт ----
    lines.append("## Вердикт")
    lines.append("")
    lines.append(fill(topic["verdict"], {"n_articles": "116"}))
    lines.append("")

    # ---- оригинал ----
    if include_original:
        lines.append("---")
        lines.append("")
        lines.append("## ОРИГИНАЛ СТАТЬИ (без изменений)")
        lines.append("")
        lines.append(
            "<!-- Текст ниже — дословная копия оригинала из архива Wayback Machine. "
            "Ссылки и версии ПО — на момент публикации. -->"
        )
        lines.append("")
        lines.append(orig_body)

    article_md = "\n".join(lines) + "\n"

    # ---- запись ----
    out = out_dir / aid
    out.mkdir(parents=True, exist_ok=True)
    (out / "article_2026.md").write_text(article_md, encoding="utf-8")
    src_imgs = art_dir / "images"
    dst_imgs = out / "images"
    if src_imgs.is_dir():
        if dst_imgs.exists():
            shutil.rmtree(dst_imgs)
        shutil.copytree(src_imgs, dst_imgs)

    result = {
        "id": aid,
        "title": title,
        "topic": topic_name,
        "year": year,
        "hidden": hidden,
        "images": len(imgs),
        "md_len": len(article_md),
        "state": "ok",
    }
    (out / "meta.json").write_text(json.dumps(result, ensure_ascii=False, indent=1),
                                   encoding="utf-8")
    return result


# ----------------------------------------------------------------------------
# main
# ----------------------------------------------------------------------------

def main() -> int:
    ap = argparse.ArgumentParser(description="Актуализация статей под 2026")
    ap.add_argument("--articles", type=Path, default=DEFAULT_ARTICLES,
                    help="каталог выгрузки (default: articles)")
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT,
                    help="куда писать (default: articles_2026)")
    ap.add_argument("--only", default="", help="id через запятую")
    ap.add_argument("--include-original", choices=["yes", "no"], default="yes",
                    help="прикладывать полный текст оригинала")
    args = ap.parse_args()

    manifest = args.articles / "manifest.csv"
    if not manifest.exists():
        raise SystemExit(f"Нет {manifest} — сначала запусти extract_articles.py")
    rows = list(csv.DictReader(manifest.open(encoding="utf-8")))
    if args.only:
        wanted = {x.strip() for x in args.only.split(",") if x.strip()}
        rows = [r for r in rows if r["id"].strip() in wanted]

    # заголовки/авторы из реестра (приоритет над парсингом страниц)
    registry = {}
    reg_csv = HERE / "habr_vpn_FINAL_registry.csv"
    if reg_csv.exists():
        for r in csv.DictReader(reg_csv.open(encoding="utf-8")):
            registry[r["id"].strip()] = r

    # id с ручной (bespoke) версией — не перезаписываем генерацией
    bespoke: set[str] = set()
    bespoke_file = args.out / "BESPOKE.txt"
    if bespoke_file.exists():
        bespoke = {x.strip() for x in bespoke_file.read_text(encoding="utf-8").split()
                   if x.strip() and not x.strip().startswith("#")}

    include_original = args.include_original == "yes"
    args.out.mkdir(parents=True, exist_ok=True)

    done = skipped = 0
    results = []
    for i, row in enumerate(rows, 1):
        aid = row["id"].strip()
        if aid in bespoke:
            print(f"[{i}] id={aid}: bespoke-версия, не трогаю")
            continue
        art_dir = args.articles / aid
        if not (art_dir / "meta.json").exists():
            continue
        if row.get("state") not in ("ok", "partial", ""):
            print(f"[{i}] id={aid}: выгрузка не удалась ({row.get('state')}), пропускаю")
            skipped += 1
            continue
        res = build_article(aid, art_dir, args.out, include_original,
                            registry=registry)
        if res.get("state") == "no_original":
            print(f"[{i}] id={aid}: нет original.md, пропускаю")
            skipped += 1
            continue
        results.append(res)
        done += 1
        print(f"[{i}] id={aid}: тема={res['topic']}, {res['md_len']} симв., "
              f"картинок {res['images']}"
              f"{' (СКРЫТА)' if res['hidden'] else ''}")

    # сводка
    out_manifest = args.out / "manifest_2026.csv"
    cols = ["id", "title", "topic", "year", "hidden", "images", "md_len", "state"]
    with out_manifest.open("w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(cols)
        for r in results:
            w.writerow([r.get(c, "") for c in cols])

    print(f"\n[итог] актуализировано: {done}, пропущено: {skipped}")
    print(f"[итог] манифест: {out_manifest}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
