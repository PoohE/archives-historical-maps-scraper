"""Склейка частей выгрузки каталога (notion_catalog_export.py с окнами --start/--end) в один слепок.

Зачем: полная выгрузка идёт больше часа и её может снять система; части по окнам created_time
выгружаются отдельно и склеиваются здесь. Повторы по page_id убираются, главнее более поздняя
часть (она свежее). Потоково, без загрузки файлов в память.

  python scripts/merge_catalog_exports.py output/notion_catalog_A.csv output/notion_catalog_B.csv [...]

Выход: output/notion_catalog_<метка последней части>_merged.csv / _merged_baseline.jsonl /
_merged_relations.json (справочники — из последней части).
"""
import csv
import json
import shutil
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
csv.field_size_limit(10**9)


def main() -> None:
    parts = [Path(p) for p in sys.argv[1:]]
    if len(parts) < 2:
        sys.exit("нужно минимум две части")
    stem = str(parts[-1])[:-4]
    out_csv = Path(stem + "_merged.csv")
    out_jsonl = Path(stem + "_merged_baseline.jsonl")

    # page_id более поздних частей: из ранних такие строки не берём
    ids = []
    for p in parts:
        with p.open(encoding="utf-8-sig", newline="") as f:
            ids.append({r["page_id"] for r in csv.DictReader(f)})
    later = [set().union(*ids[i + 1:]) if i + 1 < len(ids) else set() for i in range(len(ids))]

    header = None
    total = bad = 0
    with out_csv.open("w", encoding="utf-8-sig", newline="") as fo:
        w = None
        for p, skip in zip(parts, later):
            took = 0
            with p.open(encoding="utf-8-sig", newline="") as f:
                rd = csv.DictReader(f)
                if header is None:
                    header = rd.fieldnames
                    w = csv.DictWriter(fo, fieldnames=header)
                    w.writeheader()
                elif rd.fieldnames != header:
                    sys.exit(f"разные колонки у {p.name}")
                for r in rd:
                    if None in r or any(v is None for v in r.values()):
                        bad += 1  # оборванная последняя строка недописанной части
                        continue
                    if r["page_id"] in skip:
                        continue
                    w.writerow(r)
                    took += 1
            total += took
            print(f"{p.name}: строк {len(ids[parts.index(p)])}, взято {took}")
    print(f"CSV: {total} записей, оборванных строк пропущено {bad} -> {out_csv.name}")

    seen: set[str] = set()
    n = broken = 0
    with out_jsonl.open("w", encoding="utf-8", newline="\n") as fo:
        for p in reversed(parts):  # с поздней части: её версия главнее
            src = Path(str(p)[:-4] + "_baseline.jsonl")
            with src.open(encoding="utf-8") as f:
                for line in f:
                    try:
                        pid = json.loads(line)["page_id"]
                    except (ValueError, KeyError):
                        broken += 1
                        continue
                    if pid in seen:
                        continue
                    seen.add(pid)
                    fo.write(line if line.endswith("\n") else line + "\n")
                    n += 1
    print(f"JSONL: {n} записей, битых строк {broken} -> {out_jsonl.name}")
    shutil.copyfile(str(parts[-1])[:-4] + "_relations.json", stem + "_merged_relations.json")
    if n != total:
        sys.exit(f"РАСХОЖДЕНИЕ: CSV {total} против JSONL {n}")
    print("числа CSV и JSONL совпадают")


if __name__ == "__main__":
    main()
