"""Все записи об условных знаках из наборов, разобранных 30.11.2026, — сбор кандидатов (решение владельца).

Решение владельца 30.11.2026: «Все, что связано с условными знаками, вноси, все» — без границы 1941 г. и без
территориального фильтра (знаки и инструкции к составлению карт — материал главы 5А пособия и статьи о
преемственности знаков). Источники: остаток улова 16–20.11 (`gate_ulov_2026-11-21.jsonl`), наборы 4.10, 4.11, 4.18.
Отбор — по признаку темы в названии/описании; вне каталога (выгрузка 29.11 + заливки 30.11) по ссылке и id РГБ/НЭБ.

  python scripts/znaki_collect_2026_11_30.py   # → output/znaki_2026-11-30/candidates.jsonl
"""
import ast
import csv
import glob
import json
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "output" / "znaki_2026-11-30"
RX = re.compile(r"условн\w*\s+знак|знаки\s+для|знаков\s+для|образц\w*\s+шрифт|топографическ\w*\s+черчени|"
                r"инструкци\w*[^.]{0,40}(съемк|съёмк|межеван|составлени\w*\s+(карт|план))|наставлени\w*[^.]{0,30}межев|"
                r"руководств\w*\s+к\s+(межеван|съемк|изучени\w*\s+инструкц)|черчени\w*\s+(планов|карт)", re.I)


def norm(u: str) -> str:
    return re.sub(r"^https?://(www\.)?", "", (u or "").strip()).rstrip("/")


def known() -> tuple[set, set]:
    csv.field_size_limit(10**9)
    urls, ids = set(), set()
    for x in csv.DictReader(open(ROOT / "output/notion_catalog_20261129_121559_merged.csv", encoding="utf-8-sig")):
        s = x.get("Ссылка на онлайн-архив", "")
        urls.update(norm(u) for u in re.findall(r"https?://\S+", s))
        ids.update(re.findall(r"rusneb\.ru/catalog/([0-9A-Za-z_%+.\-]+)", s))
        ids.update("000199_000009_" + m for m in re.findall(r"record/01(\d{9})", s))
    for f in glob.glob(str(ROOT / "output/upload_2026-11-30-*/review_run/created_pages.jsonl")):
        for ln in open(f, encoding="utf-8"):
            u = json.loads(ln)["url"]
            urls.add(norm(u))
            ids.update(re.findall(r"catalog/([0-9A-Za-z_%+.\-]+)", u))
    return urls, ids


def items():
    for x in map(json.loads, open(ROOT / "output/gate_ulov_2026-11-21.jsonl", encoding="utf-8")):
        yield "улов", x["holder"], x["url"], x.get("zagolovok_polnyi") or x.get("zagolovok") or "", x.get("snippet") or ""
    for x in map(json.loads, open(ROOT / "output/package_2026-11-08/package_B_sheets.jsonl", encoding="utf-8")):
        nf = x["notion_fields"] if isinstance(x["notion_fields"], dict) else ast.literal_eval(x["notion_fields"])
        yield "4.10", x["holder"], x["url"], nf.get("Название источника", ""), str(nf.get("Описание", ""))
    for x in json.load(open(ROOT / "output/rgo411_2026-11-30/merged.json", encoding="utf-8")):
        yield "4.11", x["pack"], x["url"], x.get("title") or "", str(x.get("description") or "")
    for x in map(json.loads, open(ROOT / "output/pkg0711_2026-11-30/queue.jsonl", encoding="utf-8")):
        yield "4.18", x["holder"], x["url"], x.get("zagolovok") or "", ""
    for x in map(json.loads, open(ROOT / "output/pkg0711_2026-11-30/harvested.jsonl", encoding="utf-8")):
        yield "4.18", x["holder"], x["url"], x.get("zagolovok_polnyi") or x.get("zagolovok") or "", ""


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    OUT.mkdir(parents=True, exist_ok=True)
    urls, ids = known()
    seen, out = set(), []
    for src, holder, url, title, desc in items():
        if not RX.search(f"{title} {desc}"):
            continue
        nid = re.findall(r"catalog/([0-9A-Za-z_%+.\-]+)", url)
        rid = ["000199_000009_" + m for m in re.findall(r"record/01(\d{9})", url)]
        if norm(url) in urls or any(i in ids for i in nid + rid) or norm(url) in seen:
            continue
        seen.add(norm(url))
        out.append({"src": src, "holder": holder, "url": url, "title": title, "desc": desc[:500]})
    with (OUT / "candidates.jsonl").open("w", encoding="utf-8", newline="\n") as f:
        for o in out:
            f.write(json.dumps(o, ensure_ascii=False) + "\n")
    print(len(out), Counter(o["src"] for o in out), Counter(o["holder"] for o in out))


if __name__ == "__main__":
    main()
