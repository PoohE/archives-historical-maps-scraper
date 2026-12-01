"""Пакет дел ГАКО из распознанных описей (26–27.11.2026): по строке на дело.

Вход: output/gako_opisi_2026-11-26/opisi_rows.jsonl (Vision, по строке описи на странице).
Выход: output/gako_opisi_2026-11-26/package.jsonl — формат как у ГАСО-Урал (title, fond_name,
dates, year_lo/hi, sheets, …) + uezd по фондообразователю и scan (файл скана описи).

Склейка: запись, начатая на странице с cut=true, продолжается первой строкой следующей
страницы той же описи (continued=true, без номера дела) — текст и пустые поля дополняются.

  python scripts/gako_package_2026_11_27.py
"""
import json
import re
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / "output" / "gako_opisi_2026-11-26"
SRC = WORK / "opisi_rows.jsonl"
OUT = WORK / "package.jsonl"
YEARS = re.compile(r"(?<!\d)(1[6-9]\d{2})(?!\d)")
#: уезд по названию фондообразователя (папка описи); губернские учреждения — без уезда
UEZD = [("Жиздрин", "Жиздринский"), ("Медын", "Медынский"), ("Перемышл", "Перемышльский"),
        ("Мосаль", "Мосальский"), ("Малоярослав", "Малоярославецкий"), ("Серпейск", "Серпейский"),
        ("Тарус", "Тарусский"), ("Козель", "Козельский"), ("Боров", "Боровский"),
        ("Меще", "Мещовский"), ("Мещо", "Мещовский"), ("Калужская уездная", "Калужский")]


def fond_name(folder: str) -> str:
    """«Ф-180 опись №1 Медынская уездная межевая контора 1760,…» → «Медынская уездная межевая контора»."""
    s = re.sub(r"^Ф-\d+\s+опись\s+№\s*\d+(\s+том\s+\d+)?\s*", "", folder)
    return re.split(r"\s+\d{4}", s)[0].strip(" .,;")


def uezds(name: str) -> list[str]:
    out = []
    for stem, u in UEZD:
        if stem in name and u not in out:
            out.append(u)
    return out


def join(a: str, b: str) -> str:
    a, b = (a or "").rstrip(), (b or "").lstrip()
    if a.endswith("-") and b[:1].islower():
        return a[:-1] + b
    return (a + " " + b).strip()


def main() -> None:
    pages = sorted((json.loads(x) for x in SRC.open(encoding="utf-8")), key=lambda r: r["i"])
    pack: list[dict] = []
    open_case: dict[tuple, dict] = {}
    stat: Counter = Counter()
    for p in pages:
        key = (p["fond"], p["opis"], p.get("tom"))
        for x in p.get("rows") or []:
            if x.get("continued") and not x.get("delo") and key in open_case:
                c = open_case[key]
                c["title"] = join(c["title"], x.get("title"))
                for f in ("dates", "sheets", "svyazka", "old_no"):
                    if not c.get(f) and x.get(f):
                        c[f] = x[f]
                c["doubt"] += x.get("doubt") or []
                c["scan"] += [p["file"]]
                stat["склеено переносов"] += 1
                if not x.get("cut"):
                    open_case.pop(key, None)
                continue
            if x.get("continued") and not x.get("delo"):
                stat["продолжение без начала (отдельной строкой)"] += 1
            name = fond_name(p["folder"])
            c = {"arch": "ГАКО (Калуга)", "fond": p["fond"], "fond_name": name, "opis": p["opis"],
                 "tom": p.get("tom"), "delo": (str(x.get("delo")).strip() if x.get("delo") else None),
                 "old_no": x.get("old_no"), "title": (x.get("title") or "").strip(), "dates": x.get("dates"),
                 "sheets": x.get("sheets"), "svyazka": x.get("svyazka"), "doubt": list(x.get("doubt") or []),
                 "uezd": uezds(name), "scan": [p["file"]], "folder": p["folder"]}
            pack.append(c)
            if x.get("cut"):
                open_case[key] = c
            else:
                open_case.pop(key, None)
    for c in pack:
        ys = sorted({int(y) for y in YEARS.findall(str(c.get("dates") or ""))})
        c["year_lo"], c["year_hi"] = (ys[0], ys[-1]) if ys else (None, None)
        c["year_src"] = "из описи" if ys else "нет"
        c["year_suspect"] = bool(ys) and not (1600 <= ys[0] and ys[-1] <= 1940)
    with OUT.open("w", encoding="utf-8", newline="\n") as f:
        for c in pack:
            f.write(json.dumps(c, ensure_ascii=False) + "\n")
    print(f"ДЕЛ: {len(pack)}  ({dict(stat)})")
    print(f"с номером дела {sum(1 for c in pack if c['delo'])}, с годом {sum(1 for c in pack if c['year_lo'])}, "
          f"без заголовка {sum(1 for c in pack if not c['title'])}, уезд по фондообразователю {sum(1 for c in pack if c['uezd'])}")
    for k, v in sorted(Counter((c["fond"], c["opis"], c["fond_name"], tuple(c["uezd"])) for c in pack).items(),
                       key=lambda z: int(z[0][0])):
        print(f"  {v:5d}  ф.{k[0]} оп.{k[1]}  {k[2]}  {list(k[3])}")
    print("→", OUT)


if __name__ == "__main__":
    main()
