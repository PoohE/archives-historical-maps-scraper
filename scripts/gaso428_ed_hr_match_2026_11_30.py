"""ГАСО ф. 428 оп. 1: проверка подозрительных номеров ед. хр. (все записи фонда) по скану (30.11.2026).
Шифр ед. хр. — обведённый номер (итог описи: «1317 дел с № 1 по № 1317»)."""
import collections
import csv
import difflib
import re
import sys

sys.stdout.reconfigure(encoding="utf-8")
csv.field_size_limit(10**9)
D = "output/gaso428_opis1_scan_2026-11-30/"


def norm(s):
    return re.sub(r"[^а-яё0-9 ]", "", s.lower().replace("ё", "е"))


def num(s):
    m = re.match(r"\s*(\d+)", s or "")
    return m.group(1) if m else ""


scan = []
for ln in [ln for f in ("read_428.txt", "read_428_rest.txt") for ln in open(D + f, encoding="utf-8")]:
    p = [x.strip() for x in ln.split("|")]
    if len(p) >= 5 and p[0].split()[0].isdigit():
        scan.append({"page": int(p[0].split()[0]), "n1": p[1], "n2": p[2], "circ": p[3], "t": p[4]})
cat = [x for x in csv.DictReader(open("output/notion_catalog_20261129_121559_merged.csv", encoding="utf-8-sig", newline=""))
       if "Смоленской" in x["Архив хранения"] and x["Фонд"] == "428" and x["Опись"] == "1"]
cnt = collections.Counter(x["Единица хранения"] for x in cat)
sus = cat  # 30.11: после чтения всех страниц — все записи фонда
rows = []
for x in sus:
    m = re.search(r"страница скана описи: (\d+)", x["Примечания"])
    page = int(m.group(1)) if m else None
    tt = norm(x["Название источника"])

    def sim(s, tt=tt):
        a = norm(s["t"])
        return difflib.SequenceMatcher(None, a, tt[:len(a)]).ratio()
    cands = [s for s in scan if page and abs(s["page"] - page) <= 1 and sim(s) >= 0.75]
    ed = x["Единица хранения"]
    exact = [s for s in cands if num(ed) and num(ed) in (num(s["circ"]), num(s["n2"]), num(s["n1"]))]
    pick = exact or sorted(cands, key=lambda s: (s["page"] != page, -sim(s)))
    s = pick[0] if pick else None
    circ = num(s["circ"]) if s else ""
    rows.append({"page_id": x["page_id"], "стр": page, "ед_каталог": ed, "обведённый": s["circ"] if s else "",
                 "старый": s["n2"] if s else "", "порядковый": s["n1"] if s else "", "сходство": round(sim(s), 2) if s else 0,
                 "итог": ("не найдено" if not s else "верно" if ed == circ else "менять" if circ else "нет обведённого"),
                 "заголовок": x["Название источника"][:100], "строка_скана": s["t"] if s else ""})
with open(D + "сверка_ед_хр_ф428.csv", "w", encoding="utf-8-sig", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0]))
    w.writeheader()
    w.writerows(rows)
print(len(rows), collections.Counter(r["итог"] for r in rows))
for r in rows:
    if r["итог"] != "верно":
        print(f"  стр{r['стр']} {r['итог']}: кат={r['ед_каталог']} обв={r['обведённый']} стар={r['старый']} пор={r['порядковый']} sim={r['сходство']} | {r['заголовок'][:50]}")
