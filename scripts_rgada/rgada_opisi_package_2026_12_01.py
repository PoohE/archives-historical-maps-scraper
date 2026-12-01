"""РГАДА ф. 1355–1357: распознанные описи → пакет моста (решение владельца 01.12.2026: «да»).

Берутся строки с губернией из четырёх наших (поле gub, проставленное моделью по разделу описи). Дубли — по шифру
(фонд + опись + номер дела, с раскрытием диапазонов «378–379» у уже внесённых). Строки без номера дела — не вносятся.
Тип — по правилу фонда (как у уже внесённых записей): ф. 1355 — B6; ф. 1356 — план города A6, губернский атлас/план A1,
иначе A2; ф. 1357 — экономические примечания B6, описание города B10, карты/планы A2.

  python scripts_rgada/rgada_opisi_package_2026_12_01.py
"""
import csv
import json
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
W = ROOT / "output" / "rgada_opisi_2026-12-01"
OUT = W / "review_run"
CUR = Path(r"D:\Dropbox\Project\Pooh\19 Каталогизация исторических источников России"
           r"\Представленность исторических картографических источников\данные\текущий.csv")
SAMPLE = ROOT / "output" / "upload_2026-11-16" / "belinka_review_run" / "notion_import.csv"
TYPE_REL = ROOT / "output" / "notion_catalog_20261024_181943_relations.json"
ARCH = "Российский государственный архив древних актов (РГАДА)"
GUB = {"Калуж": ("Калужская", "3920ba89eabe81beaf09c20fea0fb910"), "Перм": ("Пермская", "3920ba89eabe8108a1aae715a5891796"),
       "Смолен": ("Смоленская", "3920ba89eabe815a87d3f5d067caf24a"), "Ярослав": ("Ярославская", "3920ba89eabe819abd11e27ba6a2ac05")}
FNAME = {"1355": "Экономические примечания к планам дач Генерального межевания",
         "1356": "Губернские, уездные и городские атласы, карты и планы Генерального межевания",
         "1357": "Материалы отделения начальника геодезических работ по составлению атласа России ген.-майора Менде"}
YEARS = re.compile(r"(?<!\d)(1[6-9]\d{2})(?!\d)")


def have_keys() -> set[tuple[str, str, int]]:
    csv.field_size_limit(10**9)
    out = set()
    for r in csv.DictReader(CUR.open(encoding="utf-8-sig")):
        if r.get("Архив [авто]") != "РГАДА" or r["Фонд"] not in FNAME:
            continue
        op = re.match(r"\d+", r["Опись"] or "")
        for a, b in re.findall(r"(\d+)(?:\s*[–-]\s*(\d+))?", r["Единица хранения"] or ""):
            for n in range(int(a), int(b or a) + 1):
                out.add((r["Фонд"], op.group() if op else "", n))
    return out


def code_of(f: str, title: str) -> tuple[str, str]:
    t = title.lower()
    if f == "1355":
        return "B6", "Уезд"
    if f == "1356":
        if re.search(r"план\w*\s+(гор|г\.|посад|слобод)|городск", t):
            return "A6", "Нас. пункт"
        if re.search(r"губернск|генеральн\w+ карт\w+ губерн", t):
            return "A1", "Губерния"
        return "A2", "Уезд"
    if "экономическ" in t:
        return "B6", "Уезд"
    if re.search(r"описани\w+ город", t):
        return "B10", "Нас. пункт"
    return "A2", "Уезд"


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    cols = next(csv.reader(SAMPLE.open(encoding="utf-8-sig")))
    tps = json.loads(TYPE_REL.read_text(encoding="utf-8"))["Тип источника"]
    have = have_keys()
    lines, recs, stat, seen = [], [], Counter(), set()
    for pg in map(json.loads, (W / "rows.jsonl").open(encoding="utf-8")):
        code_op = pg["opis_code"]
        f, op = code_op.split("-")[0], re.search(r"opis_(\d+)", code_op).group(1)
        if (f, op) == ("1356", "1"):
            # 01.12: машинописный № здесь — порядковый внутри губернии (1, 2, 3…), а номер ед. хр. (1374…) вписан
            # от руки мелко под ним и в доступном разрешении не читается. По нашим губерниям опись уже в каталоге
            # (413 записей с верными номерами) — не вносим, иначе дубли с неверным шифром.
            stat["ф. 1356 оп. 1 — пропущена (порядковые номера)"] += len(pg.get("rows") or [])
            continue
        for r in pg.get("rows") or []:
            g = next((v for k, v in GUB.items() if k.lower() in str(r.get("gub") or "").lower()), None)
            if not g:
                continue
            m = re.match(r"\d+", str(r.get("delo") or ""))
            if not m:
                stat["нет номера дела — не вносим"] += 1
                continue
            n = int(m.group())
            if (f, op, n) in have:
                stat["уже в каталоге"] += 1
                continue
            if (f, op, n) in seen:
                stat["повтор строки в распознавании"] += 1
                continue
            seen.add((f, op, n))
            title = re.sub(r"\s+", " ", str(r.get("title") or "")).strip()
            if re.fullmatch(r"[А-ЯЁ][\w\-]+\s+(у\.|уезд)\.?", title):
                stat["заголовок раздела, не дело"] += 1
                continue
            uezd = str(r.get("uezd") or "").strip()
            code, level = code_of(f, title)
            place = f"{g[0]} губ." + (f", {uezd} у." if uezd and uezd.lower() not in title.lower() else "")
            ln = dict.fromkeys(cols, "")
            ln.update({"Название источника": f"{title} ({place})"[:1900],
                       "Ссылка на онлайн-архив": f"http://rgada.info/poisk/index2.php?str={code_op}#стр{pg['page']}-д{n}",
                       "Место хранения": ARCH, "Статус доступа": "Только метаданные",
                       "Фонд": f, "Опись": op, "Единица хранения": str(r.get("delo")),
                       "Описание": f"РГАДА ф. {f} «{FNAME[f]}», оп. {op}. Даты по описи: {r.get('dates') or '—'}.",
                       "Административный уровень": level, "Административный уровень: источник значения": "по заголовку (модель)",
                       "Территория: источник значения": "из заголовка"})
            if r.get("sheets"):
                ln["Листы / страницы"] = str(r["sheets"])[:100]
            ys = [int(y) for y in YEARS.findall(str(r.get("dates") or ""))]
            if ys and min(ys) >= 1700 and max(ys) <= 1917:
                ln["Год создания (нижняя)"], ln["Год создания (верхняя)"] = str(min(ys)), str(max(ys))
                ln["Год: источник значения"] = "по крайним датам описи"
            note = [f"Опись РГАДА распознана моделью по образу 01.12.2026 (стр. {pg['page']}); решение владельца 01.12 "
                    "(смета согласована Алейниковым). Заголовок сверять с образом описи.",
                    f"Тип {code} — по правилу фонда."]
            if (f, op) != ("1355", "1"):
                note.append("Номер дела прочитан по мелкому образу описи, где две колонки номеров (порядковый и номер "
                            "дела), — шифр сверить по странице описи (ссылка). Решение владельца 01.12: вносить с пометкой.")
            if r.get("handwritten"):
                note.append("Помета от руки: " + ", ".join(map(str, r["handwritten"]))[:200] + ".")
            if r.get("doubt"):
                note.append("Неуверенно прочитано: " + ", ".join(map(str, r["doubt"]))[:200] + ".")
            ln["Примечания"] = " ".join(note)[:1900]
            lines.append(ln)
            recs.append({"url": ln["Ссылка на онлайн-архив"], "relations": [
                {"property": "Архив хранения", "source_label": ARCH},
                {"property": "Охватываемая территория", "target_url": "https://www.notion.so/" + g[1]},
                {"property": "Тип источника", "target_url": "https://www.notion.so/" + tps[code].replace("-", "")}],
                "territory_hints": []})
            stat[f"вносим ф. {f}"] += 1
            stat[f"код {code}"] += 1
    OUT.mkdir(parents=True, exist_ok=True)
    with (OUT / "notion_import.csv").open("w", encoding="utf-8-sig", newline="") as fo:
        w = csv.DictWriter(fo, fieldnames=cols)
        w.writeheader()
        w.writerows(lines)
    (OUT / "export_review.json").write_text(json.dumps({"records": recs}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"к внесению {len(lines)} → {OUT}")
    for k, v in sorted(stat.items(), key=lambda x: -x[1]):
        print(f"  {v:5d} {k}")


if __name__ == "__main__":
    main()
