import csv, glob, json, re, sys, difflib, collections
sys.stdout.reconfigure(encoding="utf-8"); csv.field_size_limit(10**9)
D = "output/gaso576_opis1_scan_2026-11-30/"
scan = []
for f in sorted(glob.glob(D + "read_*.txt")):
    for ln in open(f, encoding="utf-8"):
        p = [x.strip() for x in ln.split("|")]
        if len(p) < 4: continue
        pg, half = p[0].split()
        scan.append({"page": int(pg), "n1": p[1], "n2": p[2], "t": p[3]})
cat = {x["page_id"]: x for x in csv.DictReader(open('output/notion_catalog_20261129_121559_merged.csv', encoding='utf-8-sig', newline='')) if "Смоленской" in x["Архив хранения"] and x["Фонд"] == "576"}
recs = [json.loads(l) for l in open("output/gaso_package_20261013/gaso_all_records.jsonl", encoding="utf-8")]
acc = [r for r in recs if str(r.get("fund")) == "576" and r["gate"] == "принято"]
norm = lambda s: re.sub(r"[^а-яё0-9 ]", "", s.lower().replace("ё", "е"))
# каталог ↔ запись распознавания по названию
bytitle = collections.defaultdict(list)
for pid, x in cat.items(): bytitle[norm(x["Название источника"])[:120]].append(pid)
rows = []
for r in acc:
    key = norm(r["zagolovok"])[:120]
    pids = bytitle.get(key, [])
    if len(pids) > 1:
        pids = [q for q in pids if cat[q]["Единица хранения"] == str(r["n_delo"])] or pids
    sim = lambda s: difflib.SequenceMatcher(None, norm(s["t"]), norm(r["zagolovok"])[:len(norm(s["t"]))]).ratio()
    best = max([s for s in scan if s["page"] == r["page"]], key=sim, default=None)
    if best is None or sim(best) < 0.85:
        alt = max([s for s in scan if abs(s["page"] - r["page"]) == 1], key=sim, default=None)
        if alt and (best is None or sim(alt) > sim(best)): best = alt
    sc = sim(best) if best else 0
    cat_ed = cat[pids[0]]["Единица хранения"] if pids else ""
    n1, n2 = (best["n1"], best["n2"]) if best else ("", "")
    clean = lambda s: s.replace("?", "").strip()
    kind = ("= порядковый" if cat_ed == clean(n1) else "= второй" if cat_ed == clean(n2) else "не совпадает ни с одним")
    rows.append({"page_id": ";".join(pids), "стр": r["page"], "ед_хр_каталог": cat_ed, "порядковый": n1, "второй": n2,
                 "совпадение_заголовка": round(sc, 2), "что_в_каталоге": kind, "заголовок": r["zagolovok"][:110], "строка_скана": best["t"] if best else ""})
with open(D + "сверка_ед_хр_ф576.csv", "w", encoding="utf-8-sig", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
print("записей:", len(rows), "| без page_id:", sum(not r["page_id"] for r in rows), "| дублей page_id:", sum(len(r["page_id"].split(";")) > 1 for r in rows))
print("совпадение заголовка <0.6:", sum(r["совпадение_заголовка"] < 0.6 for r in rows))
print(collections.Counter(r["что_в_каталоге"] for r in rows))
print(collections.Counter((r["что_в_каталоге"], "есть второй" if r["второй"] not in ("—", "") else "нет второго") for r in rows))
for r in rows:
    if r["что_в_каталоге"].startswith("не") or r["совпадение_заголовка"] < 0.6:
        print(f" стр{r['стр']} кат={r['ед_хр_каталог']} пор={r['порядковый']} вт={r['второй']} sim={r['совпадение_заголовка']} | {r['заголовок'][:60]} || {r['строка_скана'][:50]}")
