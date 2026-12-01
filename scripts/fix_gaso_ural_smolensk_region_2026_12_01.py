"""ГАСО-Урал: ложная «Смоленская область» в «Современных регионах» (замечание article-37, 01.12.2026).

Гейт по заголовку принял название прииска («Смоленский прииск», «Одигитрие-Смоленский») за губернию.
Снимаем «Смоленская область» из «Современных регионов» (и «Смоленская губерния» из «Охватываемой территории»,
если есть) у записей ф. 59, где Смоленск — имя прииска. Исключение — план г. Поречья Смоленской губ.
(д. 8283 оп. 5-1): там губерния настоящая. Журнал — по page id, отметка в «Примечаниях», сверка опросом.

  python scripts/fix_gaso_ural_smolensk_region_2026_12_01.py [--dry-run]
"""
import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import fix_uezd_linkage_2026_11_29 as fx  # noqa: E402

CUR = Path(r"D:\Dropbox\Project\Pooh\19 Каталогизация исторических источников России"
           r"\Представленность исторических картографических источников\данные\текущий.csv")
J = ROOT / "output" / "fix_gaso_ural_smolensk_2026-12-01.jsonl"
KEEP = {"4240ba89-eabe-8159-aa95-c3fef6458450"}  # план г. Поречья Смоленской губ.
NOTE = (" 01.12.2026: снята «Смоленская область»/«Смоленская губерния» — «Смоленский» здесь имя прииска, "
        "не губерния (замечание сессии анализа).")


def title_of(page: dict) -> str:
    return "".join(x["plain_text"] for v in page["properties"].values() if v["type"] == "title" for x in v["title"])


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    dry = "--dry-run" in sys.argv
    fx.TOKEN = fx.token()
    csv.field_size_limit(10**9)
    ids = [r["page_id"] for r in csv.DictReader(CUR.open(encoding="utf-8-sig"))
           if r.get("Архив [авто]") == "ГАСО-Урал" and "Смолен" in (r.get("Современные регионы", "") + r.get("Охватываемая территория", ""))
           and r["page_id"] not in KEEP]
    print("к правке:", len(ids))
    names: dict[str, str] = {}

    def nm(i: str) -> str:
        if i not in names:
            names[i] = title_of(fx.api("GET", f"/pages/{i}"))
        return names[i]

    done = 0
    with J.open("a", encoding="utf-8") as log:
        for pid in ids:
            p = fx.api("GET", f"/pages/{pid}")["properties"]
            reg = [r["id"] for r in p["Современные регионы"]["relation"]]
            ter = [r["id"] for r in p["Охватываемая территория"]["relation"]]
            reg2 = [i for i in reg if "Смолен" not in nm(i)]
            ter2 = [i for i in ter if "Смолен" not in nm(i)]
            if reg2 == reg and ter2 == ter:
                continue
            note = "".join(x["plain_text"] for x in p["Примечания"]["rich_text"])
            print(" ", pid, [nm(i) for i in reg], "→", [nm(i) for i in reg2])
            if dry:
                continue
            fx.api("PATCH", f"/pages/{pid}", {"properties": {
                "Современные регионы": {"relation": [{"id": i} for i in reg2]},
                "Охватываемая территория": {"relation": [{"id": i} for i in ter2]},
                "Примечания": {"rich_text": [{"text": {"content": (note + NOTE)[:1990]}}]}}})
            log.write(json.dumps({"page_id": pid, "regions_before": reg, "regions_after": reg2,
                                  "terr_before": ter, "terr_after": ter2, "date": "2026-12-01"}) + "\n")
            done += 1
    if dry:
        return
    left = 0
    for pid in ids:
        p = fx.api("GET", f"/pages/{pid}")["properties"]
        if any("Смолен" in nm(r["id"]) for r in p["Современные регионы"]["relation"] + p["Охватываемая территория"]["relation"]):
            left += 1
    print(f"исправлено {done}; СВЕРКА ОПРОСОМ: со Смоленской осталось {left} из {len(ids)}")


if __name__ == "__main__":
    main()
