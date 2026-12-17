#!/usr/bin/env python3
"""Быстрая проверка живости статей из реестра (HEAD/GET habr.com).

Использование:
  python3 recheck_status.py                      # все 116
  python3 recheck_status.py --only 94894,869340
  python3 recheck_status.py --out status.csv

Ничего не качает: только HTTP-статус оригинала. 404/451 = скрыта,
200 = жива. Пауза 0.8с между запросами.
"""

from __future__ import annotations

import argparse
import csv
import time
from pathlib import Path

import wayback_habr as wh

HERE = Path(__file__).resolve().parent
REG = HERE / "habr_vpn_FINAL_registry.csv"

ap = argparse.ArgumentParser(description="Проверка статуса статей реестра на habr.com")
ap.add_argument("--registry", type=Path, default=REG)
ap.add_argument("--only", default="", help="id через запятую")
ap.add_argument("--out", type=Path, default=HERE / "status.csv")
args = ap.parse_args()

rows = list(csv.DictReader(args.registry.open(encoding="utf-8")))
if args.only:
    wanted = {x.strip() for x in args.only.split(",") if x.strip()}
    rows = [r for r in rows if r["id"].strip() in wanted]

out = []
for i, r in enumerate(rows, 1):
    url = (r.get("url") or "").strip()
    if not url:
        continue
    status = wh.check_original(url)
    prev = r.get("status") or ""
    out.append({"id": r["id"], "url": url, "http_status": status or "",
                "registry_status": prev, "title": r.get("title", "")})
    print(f"[{i}/{len(rows)}] {r['id']}: {status or 'сеть'}  (реестр: {prev[:30]})",
          flush=True)
    time.sleep(0.8)

with args.out.open("w", encoding="utf-8", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=["id", "url", "http_status",
                                       "registry_status", "title"])
    w.writeheader()
    w.writerows(out)
print(f"\nИтог: {args.out}")
