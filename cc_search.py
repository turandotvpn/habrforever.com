#!/usr/bin/env python3
"""Поиск 6 пропавших статей habr в Common Crawl (индексы 2020-2025).

Результат: cc_found.json со ссылками на WARC-записи; лог — cc_search2.log.
"""

import json
import re
import sys
import time
import urllib.request
import urllib.error
from pathlib import Path

AIDS = ["549212", "686202", "581982", "346768", "568708", "572108"]
# для свежих индексов — все формы URL, для старых (2017-2019) — только те,
# что существовали до редизайна хабра 2019 года
URL_FORMS_NEW = [
    "habr.com/ru/articles/{aid}",
    "habr.com/ru/articles/{aid}/",
    "habr.com/ru/post/{aid}",
    "habr.com/ru/post/{aid}/",
    "habrahabr.ru/post/{aid}",
    "m.habr.com/ru/post/{aid}",
    "habr.com/kek/v2/articles/{aid}",
]
URL_FORMS_OLD = [
    "habrahabr.ru/post/{aid}",
    "habrahabr.ru/post/{aid}/",
    "habr.com/post/{aid}",
    "habr.com/post/{aid}/",
    "habr.com/ru/post/{aid}/",
    "habr.com/ru/articles/{aid}",
    "habr.com/ru/articles/{aid}/",
]
FROM_YEAR = int(sys.argv[1]) if len(sys.argv) > 1 else 2017
TO_YEAR = int(sys.argv[2]) if len(sys.argv) > 2 else 2019
LOG = Path(f"/Users/artem/vpn/habrforever.com/cc_search_{FROM_YEAR}_{TO_YEAR}.log")
OUT = Path("/Users/artem/vpn/habrforever.com/cc_found.json")


def log(msg: str):
    print(msg, flush=True)
    with LOG.open("a", encoding="utf-8") as fh:
        fh.write(msg + "\n")


def get_json(url: str, timeout: int = 45):
    req = urllib.request.Request(url, headers={"User-Agent": "habrforever-research/1.0"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", errors="replace")


def main() -> int:
    found: dict[str, dict] = {}
    if OUT.exists():
        try:
            found = {r["aid"]: r for r in json.loads(OUT.read_text())}
        except (json.JSONDecodeError, KeyError):
            pass
    if found:
        log(f"уже найдено: {list(found)}")

    coll = json.loads(get_json("https://index.commoncrawl.org/collinfo.json"))
    # индексы идут от новых к старым; фильтруем по году из аргументов
    indices = []
    for c in coll:
        m = re.search(r"CC-MAIN-(\d{4})-", c["id"])
        if m and FROM_YEAR <= int(m.group(1)) <= TO_YEAR:
            indices.append(c)
    url_forms = URL_FORMS_OLD if TO_YEAR <= 2019 else URL_FORMS_NEW
    log(f"индексов {FROM_YEAR}-{TO_YEAR}: {len(indices)}, форм URL: {len(url_forms)}")

    remaining = [a for a in AIDS if a not in found]
    for c in indices:
        if not remaining:
            break
        idx = c["id"]
        for aid in remaining:
            for form in url_forms:
                u = form.format(aid=aid)
                api = f"{c['cdx-api']}?url={urllib.parse.quote(u)}&output=json"
                try:
                    body = get_json(api, timeout=60)
                except (urllib.error.URLError, TimeoutError, OSError) as e:
                    log(f"  [{idx}] {u}: сеть ({e})")
                    time.sleep(3)
                    continue
                for line in body.splitlines():
                    if not line.strip():
                        continue
                    try:
                        rec = json.loads(line)
                    except json.JSONDecodeError:
                        continue
                    if rec.get("status") in ("200", 200):
                        rec["aid"] = aid
                        rec["index"] = idx
                        rec["api"] = c["cdx-api"]
                        found[aid] = rec
                        log(f"FOUND {aid} в {idx}: {rec.get('url')}")
                        remaining.remove(aid)
                        OUT.write_text(json.dumps(list(found.values()), ensure_ascii=False, indent=1))
                        break
                time.sleep(1.0)
        log(f"прошёл индекс {idx}; найдено {len(found)}/{len(AIDS)}; осталось {remaining}")

    log(f"итог: {len(found)}/{len(AIDS)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
