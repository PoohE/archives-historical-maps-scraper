"""Остаток строк 4.12 и 4.22 реестра добора, не найденный по ссылке, — сверка по ключу «держатель:id» (30.11.2026).

Поручение владельца 30.11.2026: «сверь 1078 и 2221 по коду держателя». Ключ — `card_key()` из
`build_harvest_queue.py` (РГБ/НЭБ 000199_000009 сводятся к одной записи РГБ, ГАЯО — архив/единица и т. д.).
Сравнение с: каталогом (выгрузка + заливки после неё), уловом 16–20.11, очередью добора 16.11, журналами добора.

  python scripts/residual_key_check_2026_11_30.py   # → output/residual_key_check_2026-11-30.jsonl + сводка
"""
import csv
import glob
import json
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from build_harvest_queue import card_key, read_harvested  # noqa: E402

FILES = {"4.12 без территории": "output/triage_G/без территории.jsonl",
         "4.22 new_cards": "output/night_2026-11-12/series_sweep_new_cards.jsonl",
         "4.22 scope_keep": "output/night_2026-11-12/series_sweep_scope_keep.jsonl"}


def norm(u: str) -> str:
    return re.sub(r"^https?://(www\.)?", "", (u or "").strip()).rstrip("/")


def load(p):
    return [json.loads(x) for x in open(ROOT / p, encoding="utf-8") if x.strip()]


def keys_of(urls):
    return {k for k in (card_key(u) for u in urls if u) if k}


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    csv.field_size_limit(10**9)
    cat_urls = []
    for x in csv.DictReader(open(ROOT / "output/notion_catalog_20261129_121559_merged.csv", encoding="utf-8-sig")):
        cat_urls += re.findall(r"https?://\S+", x.get("Ссылка на онлайн-архив", ""))
    for f in glob.glob(str(ROOT / "output/upload_*/**/created_pages.jsonl"), recursive=True):
        cat_urls += [json.loads(x).get("url", "") for x in open(f, encoding="utf-8") if x.strip()]
    cat_n, cat_k = {norm(u) for u in cat_urls}, keys_of(cat_urls)
    ulov = load("output/gate_ulov_2026-11-21.jsonl")
    ulov_n, ulov_k = {norm(x["url"]) for x in ulov}, keys_of(x["url"] for x in ulov)
    q = load("output/harvest_queue_20261116/queue.jsonl")
    q_n, q_k = {norm(x["url"]) for x in q}, keys_of(x["url"] for x in q)
    harv_k = read_harvested()
    out = open(ROOT / "output/residual_key_check_2026-11-30.jsonl", "w", encoding="utf-8", newline="\n")
    for name, p in FILES.items():
        rs = load(p)
        rest = [r for r in rs if norm(r["url"]) not in cat_n | ulov_n | q_n]
        c = Counter()
        for r in rest:
            k = card_key(r["url"])
            if k is None:
                v = "не карточная ссылка (раздел, поиск, файл)"
            elif k in cat_k:
                v = "в каталоге (другая форма ссылки)"
            elif k in ulov_k:
                v = "в улове 16–20.11 (решено 30.11)"
            elif k in q_k:
                v = "в очереди добора (не добрано)"
            elif k in harv_k:
                v = "добиралось раньше (журналы work_*)"
            else:
                v = "НОВОЕ — нигде нет"
            c[v] += 1
            out.write(json.dumps({"набор": name, "url": r["url"], "key": list(k) if k else None, "вердикт": v,
                                  "title": r.get("title") or r.get("zagolovok") or r.get("nazvanie") or ""},
                                 ensure_ascii=False) + "\n")
        print(f"{name}: всего {len(rs)}, не найдено по ссылке {len(rest)}")
        for v, n in c.most_common():
            print(f"   {n:5} {v}")
    out.close()


if __name__ == "__main__":
    main()
