"""ГАСО ф. 814 оп. 1: проверка подозрительных номеров ед. хр. (>3100, выбросы, нечисловые) по скану (30.11.2026)."""
import collections
import csv
import difflib
import re
import sys

sys.stdout.reconfigure(encoding="utf-8")
csv.field_size_limit(10**9)
D = "output/gaso814_check_2026-11-30/"


def norm(s):
    return re.sub(r"[^а-яё0-9 ]", "", s.lower().replace("ё", "е"))


def num(s):
    m = re.match(r"\s*(\d+[а-д]?)", s or "")
    return m.group(1) if m else ""


scan = []
for ln in open(D + "read_814.txt", encoding="utf-8"):
    p = [x.strip() for x in ln.split("|")]
    if len(p) >= 4 and re.match(r"\d", p[0]):
        for pg in re.findall(r"\d+", p[0].split("(")[0]):
            scan.append({"page": int(pg), "n": p[1], "t": p[3]})
cat = [x for x in csv.DictReader(open("output/notion_catalog_20261129_121559_merged.csv", encoding="utf-8-sig", newline=""))
       if "Смоленской" in x["Архив хранения"] and x["Фонд"] == "814"]


def page(x):
    m = re.search(r"страница скана описи: (\d+)", x["Примечания"])
    return int(m.group(1)) if m else None


by = collections.defaultdict(list)
for x in cat:
    if x["Единица хранения"].isdigit() and page(x):
        by[page(x)].append(int(x["Единица хранения"]))
med = {p: sorted(v)[len(v) // 2] for p, v in by.items()}
sus = [x for x in cat if not x["Единица хранения"].isdigit() or (page(x) and (int(x["Единица хранения"]) > 3100 or abs(int(x["Единица хранения"]) - med[page(x)]) > 50))]
rows = []
for x in sus:
    pg = page(x)
    tt = norm(x["Название источника"])

    def sim(s, tt=tt):
        a = norm(s["t"])[:40]
        return difflib.SequenceMatcher(None, a, tt[:len(a)]).ratio()
    cands = sorted([s for s in scan if s["page"] == pg], key=sim, reverse=True)
    s = cands[0] if cands and sim(cands[0]) >= 0.6 else None
    n = num(s["n"]) if s else ""
    ed = x["Единица хранения"]
    rows.append({"page_id": x["page_id"], "стр": pg, "ед_каталог": ed, "скан": s["n"] if s else "", "сходство": round(sim(s), 2) if s else 0,
                 "итог": "не найдено" if not s else ("верно" if ed == n else "менять" if n and "?" not in s["n"] else "неуверенно"),
                 "заголовок": x["Название источника"][:100], "строка_скана": s["t"] if s else ""})
with open(D + "сверка_ед_хр_ф814.csv", "w", encoding="utf-8-sig", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0]))
    w.writeheader()
    w.writerows(rows)
print(len(rows), collections.Counter(r["итог"] for r in rows))
for r in rows:
    print(f"  стр{r['стр']} {r['итог']}: кат={r['ед_каталог']} скан={r['скан']} sim={r['сходство']} | {r['заголовок'][:45]} || {r['строка_скана'][:35]}")
