"""Второй проход по 81 записи ГАСО (ф. 237, 428, 814), не исправленным 30.11.2026 автоматически.

Ключи сопоставления строки скана с записью каталога, по убыванию надёжности:
  1) номер в каталоге совпадает со «старым»/«№ дела» в строке скана (ф. 237, 428: в каталог часто попал он);
  2) совпадение редких слов заголовка — названий селений, волостей, фамилий (у типовых заголовков
     «О разверстании на хуторские участки…» общая часть одинакова, различает только название).
Решение «надёжно» — когда кандидат один, или лучший по словам опережает второго явно.
Выход: output/gaso_left81_2026-11-30.csv (решение по каждой записи); правка — тем же
scripts/fix_gaso_ed_hr_2026_11_30.py через «left81».
"""
import csv
import glob
import json
import re
import sys

sys.stdout.reconfigure(encoding="utf-8")
csv.field_size_limit(10**9)
STOP = set("о об в во на по к с со и или из от до для при за под надельной надельной земли земля земель купленной "
           "кр крестьян крестьянам крестьянину кр-н кр-ну кр-нам дер деревни деревне деревень села сельца селения "
           "волости вол уезда общества участки участок участков участком хуторские хуторской отрубные выделе "
           "разверстании ходатайству прошению одному одним месту местам отдельным отдельными межевая межевые книга "
           "книги пуст пустоши то же тоже ссуды выдаче".split())


def words(s):
    s = s.lower().replace("ё", "е")
    return {w for w in re.findall(r"[а-я]{4,}", s) if w not in STOP}


def wsim(a, b):
    A, B = words(a), words(b)
    if not A or not B:
        return 0.0
    # сравнение по основе (первые 5 букв) — у одного названия разные окончания
    A5, B5 = {w[:5] for w in A}, {w[:5] for w in B}
    return len(A5 & B5) / min(len(A5), len(B5))


def num(s):
    m = re.match(r"\s*(\d+[а-д]?)", s or "")
    return m.group(1) if m else ""


def load_scan(fond):
    rows = []
    if fond == "237":
        for part, pat in ((1, "read_*.txt"), (2, "read2_*.txt")):
            for f in sorted(glob.glob(f"output/gaso237_opis1_scan_2026-11-30/{pat}")):
                for ln in open(f, encoding="utf-8"):
                    p = [x.strip() for x in ln.split("|")]
                    if len(p) >= 5 and re.match(r"\d", p[0]):
                        rows.append({"page": int(re.match(r"\d+", p[0]).group()), "old": p[2], "arch": p[3], "t": p[4]})
    elif fond == "428":
        for f in ("read_428.txt", "read_428_rest.txt"):
            for ln in open(f"output/gaso428_opis1_scan_2026-11-30/{f}", encoding="utf-8"):
                p = [x.strip() for x in ln.split("|")]
                if len(p) >= 5 and re.match(r"\d", p[0]):
                    rows.append({"page": int(re.match(r"\d+", p[0]).group()), "old": p[2], "arch": p[3], "t": p[4]})
    else:
        for ln in open("output/gaso814_check_2026-11-30/read_814.txt", encoding="utf-8"):
            p = [x.strip() for x in ln.split("|")]
            if len(p) >= 4 and re.match(r"\d", p[0]):
                for pg in re.findall(r"\d+", p[0].split("(")[0]):
                    rows.append({"page": int(pg), "old": "", "arch": p[1], "t": p[3]})
    return rows


def main():
    done = set()
    for f in ("237", "428", "814"):
        for line in open(f"output/fix_gaso{f}_ed_hr_2026-11-30.jsonl", encoding="utf-8"):
            done.add(json.loads(line)["page_id"])
    src = {"237": ("output/gaso237_opis1_scan_2026-11-30/сверка_ед_хр_ф237.csv"),
           "428": ("output/gaso428_opis1_scan_2026-11-30/сверка_ед_хр_ф428.csv"),
           "814": ("output/gaso814_check_2026-11-30/сверка_ед_хр_ф814.csv")}
    out = []
    for fond, path in src.items():
        scan = load_scan(fond)
        rows = [x for x in csv.DictReader(open(path, encoding="utf-8-sig")) if x["итог"] != "верно" and x["page_id"] not in done]
        for x in rows:
            pg = int(x["стр"]) if x["стр"] else None
            cands = [s for s in scan if pg and abs(s["page"] - pg) <= 1]
            ed_nums = re.findall(r"\d+[а-д]?", x["ед_каталог"])
            by_old = [s for s in cands if num(s["old"]) and num(s["old"]) in ed_nums[:1] and wsim(s["t"], x["заголовок"]) >= 0.3]
            scored = sorted(((wsim(s["t"], x["заголовок"]), s) for s in cands), key=lambda t: -t[0])
            best, second = (scored[0] if scored else (0, None)), (scored[1][0] if len(scored) > 1 else 0)
            if len(by_old) == 1:
                s, how = by_old[0], "по старому номеру"
            elif best[1] is not None and best[0] >= 0.5 and best[0] - second >= 0.25:
                s, how = best[1], f"по названиям ({best[0]:.2f} против {second:.2f})"
            else:
                s, how = None, f"не решено (лучшее {best[0]:.2f}, второе {second:.2f})"
            new = num(s["arch"]) if s else ""
            sure = bool(s) and new and "?" not in s["arch"]
            out.append({"фонд": fond, "page_id": x["page_id"], "стр": x["стр"], "ед_каталог": x["ед_каталог"],
                        "новый": new if sure else "", "как": how if sure else (how if not s else how + "; номер на скане неуверенный"),
                        "строка_скана": (s["t"] if s else ""), "номер_на_скане": (s["arch"] if s else ""),
                        "заголовок": x["заголовок"][:110]})
    # один новый номер — одной записи
    from collections import Counter
    cnt = Counter((o["фонд"], o["новый"]) for o in out if o["новый"])
    for o in out:
        if o["новый"] and cnt[(o["фонд"], o["новый"])] > 1:
            o["как"] += "; номер выпал двум записям — не правим"
            o["новый"] = ""
    with open("output/gaso_left81_2026-11-30.csv", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(out[0]))
        w.writeheader()
        w.writerows(out)
    print("всего", len(out), "| решено", sum(bool(o["новый"]) for o in out),
          {k: sum(1 for o in out if o["фонд"] == k and o["новый"]) for k in src})
    for o in out:
        print(f"  {o['фонд']} стр{o['стр']} {o['ед_каталог'][:14]:>14} → {o['новый'] or '—':>6} | {o['как'][:45]} | {o['заголовок'][:40]} || {o['строка_скана'][:35]}")


if __name__ == "__main__":
    main()
