"""РГАДА ф. 271/248 → пакет моста (22 дела, решение владельца 01.12.2026: «да»).

17 дел с типом каталога из строгого прохода (`typed.jsonl`, code ≠ «нет») + 5 дел-связок, где карта названа
в заголовке (список KEYS_MAP; тип не ставится — «пустое честнее неверного»). Ссылка — на базу дел РГАДА с якорем
шифра (сканов нет, «Только метаданные»). Территория — явной связью: губерния из разбора, обзорные —
«Европейская Россия».

  python scripts_rgada/rgada_271_248_package_2026_12_01.py
  python scripts/notion_upload_candidates.py output/rgada_271_248_2026-12-01/review_run --date 2026-12-01 --assume-new
"""
import csv
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
W = ROOT / "output" / "rgada_271_248_2026-12-01"
OUT = W / "review_run"
SAMPLE = ROOT / "output" / "upload_2026-11-16" / "belinka_review_run" / "notion_import.csv"
TYPE_REL = ROOT / "output" / "notion_catalog_20261024_181943_relations.json"
ARCH = "Российский государственный архив древних актов (РГАДА)"
GUB = {"Пермская": "3920ba89eabe8108a1aae715a5891796", "Смоленская": "3920ba89eabe815a87d3f5d067caf24a",
       "Калужская": "3920ba89eabe81beaf09c20fea0fb910", "Ярославская": "3920ba89eabe819abd11e27ba6a2ac05"}
EVR = "3f80ba89eabe816ea713ebd7c24143c5"
FOND_NAME = {"271": "Берг-коллегия", "248": "Сенат и его учреждения"}
KEYS_MAP = {"271|1. Ч. 2|1133", "271|1. Ч. 3|2151 2151а 2151б", "271|1. Ч. 1|731",
            "248|18|1202|33", "248|18|1205|32"}
YEARS = re.compile(r"(?<!\d)(1[5-9]\d{2})(?!\d)")


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    cols = next(csv.reader(SAMPLE.open(encoding="utf-8-sig")))
    types = json.loads(TYPE_REL.read_text(encoding="utf-8"))["Тип источника"]
    rows = [json.loads(x) for x in (W / "typed.jsonl").open(encoding="utf-8")]
    sel = [r for r in rows if r["type"].get("code") not in ("нет", "нет ответа", None) or r["key"] in KEYS_MAP]
    assert len(sel) == 22, len(sel)
    OUT.mkdir(parents=True, exist_ok=True)
    lines, recs = [], []
    for r in sel:
        t, code = r["triage"], r["type"].get("code")
        opis = r["opis"]
        delo = r["delo"] + (f", док. {r['doc']}" if r.get("doc") else "")
        url = f"https://rgada.info/poisk/db.php#ф{r['fond']}-о{opis.replace(' ', '')}-д{r['delo'].replace(' ', '_')}" + (
            f"-док{r['doc']}" if r.get("doc") else "")
        ln = dict.fromkeys(cols, "")
        title = re.sub(r"\s+", " ", r["title"]).strip()
        ln["Название источника"] = title[:1900]
        ln["Ссылка на онлайн-архив"] = url
        ln["Место хранения"] = ARCH
        ln["Статус доступа"] = "Только метаданные"
        ln["Фонд"], ln["Опись"], ln["Единица хранения"] = r["fond"], opis, delo
        if r.get("sheets") or r.get("listov"):
            ln["Листы / страницы"] = str(r.get("sheets") or r.get("listov"))
        ln["Описание"] = f"РГАДА ф. {r['fond']} «{FOND_NAME[r['fond']]}». Даты по базе дел: {r.get('dates') or '—'}."
        ys = [int(y) for y in YEARS.findall(str(r.get("dates") or ""))]
        if ys:
            ln["Год создания (нижняя)"], ln["Год создания (верхняя)"] = str(min(ys)), str(max(ys))
            if min(ys) == max(ys):
                ln["Год сведений"] = str(ys[0])
            ln["Год: источник значения"] = "из карточки дела"
        if t.get("level") and t["level"] != "нет":
            ln["Административный уровень"] = t["level"]
            ln["Административный уровень: источник значения"] = "по заголовку (модель)"
        our = t.get("our")
        terr = GUB.get(our) if t.get("verdict") == "наша" and our else EVR
        ln["Территория: источник значения"] = "из заголовка" if terr != EVR else "обзорный источник — Европейская Россия"
        note = ["РГАДА, база дел (rgada.info/poisk). Отобрано 01.12.2026 разбором моделью 3 147 дел ф. 271 и 248 "
                "(реестр 2.26, 2.5), решение владельца 01.12. Сканов нет — только метаданные; якорь ссылки — шифр.",
                f"Разбор: {t.get('kind')} / {t.get('verdict')} — {t.get('why')}."]
        if r["key"] in KEYS_MAP:
            note.append("Дело-связка (делопроизводство); карта/план названы в заголовке и могут быть внутри — "
                        "тип источника не проставлен, проверить по делу.")
        else:
            note.append(f"Тип {code} — классификатором типов каталога по заголовку.")
        ln["Примечания"] = " ".join(note)[:1900]
        lines.append(ln)
        rel = [{"property": "Архив хранения", "source_label": ARCH},
               {"property": "Охватываемая территория", "target_url": "https://www.notion.so/" + terr}]
        if r["key"] not in KEYS_MAP and code in types:
            rel.append({"property": "Тип источника", "target_url": "https://www.notion.so/" + types[code].replace("-", "")})
        recs.append({"url": url, "relations": rel, "territory_hints": []})
    assert len({x["Ссылка на онлайн-архив"] for x in lines}) == len(lines), "дубли ссылки"
    with (OUT / "notion_import.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        w.writerows(lines)
    (OUT / "export_review.json").write_text(json.dumps({"records": recs}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"строк {len(lines)} → {OUT}")


if __name__ == "__main__":
    main()
