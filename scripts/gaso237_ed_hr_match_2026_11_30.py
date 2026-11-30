"""ГАСО ф. 237 оп. 1 (части 1 и 2): сопоставление записей каталога с выпиской номеров со скана (30.11.2026).
Шифр ед. хр. — архивный (карандашный) номер: итог описи «1226 ед. хр. с № 1 по № 1227».
Выход: output/gaso237_opis1_scan_2026-11-30/сверка_ед_хр_ф237.csv"""
import collections
import csv
import difflib
import glob
import re
import sys

sys.stdout.reconfigure(encoding="utf-8")
csv.field_size_limit(10**9)
D = "output/gaso237_opis1_scan_2026-11-30/"


def norm(s):
    return re.sub(r"[^а-яё0-9 ]", "", s.lower().replace("ё", "е"))


def num(s):
    m = re.match(r"\s*(\d+)", s or "")
    return m.group(1) if m else ""


scan = []
for part, pat in ((1, "read_*.txt"), (2, "read2_*.txt")):
    for f in sorted(glob.glob(D + pat)):
        for ln in open(f, encoding="utf-8"):
            p = [x.strip() for x in ln.split("|")]
            if len(p) >= 5 and re.match(r"\d", p[0]):
                scan.append({"part": part, "page": int(re.match(r"\d+", p[0]).group()), "n1": p[1], "n2": p[2], "pen": p[3], "t": p[4]})
cat = [x for x in csv.DictReader(open("output/notion_catalog_20261129_121559_merged.csv", encoding="utf-8-sig", newline=""))
       if "Смоленской" in x["Архив хранения"] and x["Фонд"] == "237"]
rows = []
for x in cat:
    m = re.search(r"страница скана описи: (\d+)", x["Примечания"])
    page = int(m.group(1)) if m else None
    ed = x["Единица хранения"]
    tt = norm(x["Название источника"])

    def sim(s, tt=tt):
        a = norm(s["t"])[:60]
        return difflib.SequenceMatcher(None, a, tt[:len(a)]).ratio()
    cands = [s for s in scan if page and abs(s["page"] - page) <= 1]
    scored = []
    for s in cands:
        sc = sim(s) + (0.25 if num(ed) and num(ed) in (num(s["n2"]), num(s["pen"])) else 0) + (0.05 if s["page"] == page else 0)
        scored.append((sc, s))
    scored.sort(key=lambda t: -t[0])
    s = scored[0][1] if scored and sim(scored[0][1]) >= 0.7 else None
    second = scored[1][0] if len(scored) > 1 else 0
    rows.append({"page_id": x["page_id"], "стр": page, "год": x["Год источника"], "ед_каталог": ed,
                 "часть": s["part"] if s else "", "порядковый": s["n1"] if s else "", "№_дела": s["n2"] if s else "",
                 "архивный": s["pen"] if s else "", "сходство": round(sim(s), 2) if s else 0,
                 "отрыв": round(scored[0][0] - second, 2) if s else 0,
                 "заголовок": x["Название источника"][:110], "строка_скана": s["t"] if s else ""})
pen_cnt = collections.Counter(num(r["архивный"]) for r in rows if num(r["архивный"]))
for r in rows:
    a = num(r["архивный"])
    if not r["часть"]:
        r["итог"] = "строка не найдена"
    elif not a or "?" in r["архивный"]:
        r["итог"] = "архивный неуверенно/нет"
    elif pen_cnt[a] > 1:
        r["итог"] = "архивный у нескольких записей"
    elif r["ед_каталог"] == a:
        r["итог"] = "верно"
    else:
        r["итог"] = "менять"
with open(D + "сверка_ед_хр_ф237.csv", "w", encoding="utf-8-sig", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0]))
    w.writeheader()
    w.writerows(rows)
print(len(rows), collections.Counter(r["итог"] for r in rows), collections.Counter(r["часть"] for r in rows))
for r in rows:
    if r["итог"] not in ("менять", "верно"):
        print(f"  стр{r['стр']} {r['год']} {r['итог']}: кат={r['ед_каталог']} ч{r['часть']} арх={r['архивный']} дело={r['№_дела']} sim={r['сходство']} | {r['заголовок'][:50]} || {r['строка_скана'][:40]}")
