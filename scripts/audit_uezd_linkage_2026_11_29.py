"""Проверка привязки уезда в каталоге по выгрузке (29.11.2026). Только чтение, в Notion не ходит.

Повод: мост (modules/territory_resolve.py) ищет имя из заголовка («Боровского») по стему «боров»,
а индекс справочника хранит стем ПОЛНОГО названия («боровский уезд») — такие пары не сходятся.
Скрипт считает записи, где в заголовке назван уезд из справочника, а в поле
«Охватываемая территория» этого уезда нет.

  python scripts/audit_uezd_linkage_2026_11_29.py output/notion_catalog_<метка>.csv

Выход: output/audit_uezd_linkage_<дата>.csv (записи с пропуском) + сводка в stdout.
"""
import csv
import json
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "modules"))
import territory_resolve as tr  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8")
csv.field_size_limit(10**9)


def base_stem(name: str) -> str:
    """«Серпейский уезд (до реформы)» → «серпей»; «Юхновский» → «юхнов»."""
    return tr.stem(name.split()[0])


def main() -> None:
    src = Path(sys.argv[1])
    rel = json.loads(Path(str(src)[:-4] + "_relations.json").read_text(encoding="utf-8"))
    terr_names = list(rel["Охватываемая территория"])
    # как индекс моста видит справочник
    bridge_index = {tr.stem(n) for n in terr_names}
    # уезды справочника: имя содержит «уезд» либо это голое прилагательное на -ский/-цкий
    uezd = {}
    for n in terr_names:
        first = n.split()[0]
        if "уезд" in n.lower() or first.lower().endswith(("ский", "цкий", "ской")):
            uezd.setdefault(base_stem(n), []).append(n)
    print(f"справочник территорий: {len(terr_names)} названий, из них уездов {sum(map(len, uezd.values()))}")
    print("мост находит по имени из заголовка:",
          sum(1 for b in uezd if b in bridge_index), "из", len(uezd), "основ уездов")

    total = named = missing = 0
    by_arch, by_month, by_src = Counter(), Counter(), Counter()
    named_arch = Counter()
    out_rows = []
    for r in csv.DictReader(src.open(encoding="utf-8-sig", newline="")):
        total += 1
        title = r.get("Название источника", "")
        url = r.get("Ссылка на онлайн-архив", "")
        names = tr.territory_names(title, tr.is_rgada(title, url))
        want = {tr.stem(n) for n in names if tr.stem(n) in uezd}
        if not want:
            continue
        named += 1
        arch = r.get("Архив хранения", "") or "(пусто)"
        named_arch[arch] += 1
        have = {base_stem(t) for t in r.get("Охватываемая территория", "").split(";") if t.strip()}
        lost = sorted(want - have)
        if not lost:
            continue
        missing += 1
        by_arch[arch] += 1
        by_month[r.get("Дата внесения", "")[:7]] += 1
        by_src[r.get("Территория: источник значения", "") or "(пусто)"] += 1
        out_rows.append({
            "page_id": r["page_id"], "Архив хранения": arch, "Дата внесения": r.get("Дата внесения", ""),
            "Статус приёмки": r.get("Статус приёмки", ""), "Название источника": title[:300],
            "Охватываемая территория": r.get("Охватываемая территория", ""),
            "Территория: источник значения": r.get("Территория: источник значения", ""),
            "уезды из заголовка, которых нет в поле": "; ".join(uezd[b][0] for b in lost),
            "мост нашёл бы": "; ".join("да" if b in bridge_index else "нет" for b in lost)})

    out = HERE.parent / "output" / "audit_uezd_linkage_2026-11-29.csv"
    with out.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(out_rows[0].keys()))
        w.writeheader()
        w.writerows(out_rows)
    print(f"записей в выгрузке: {total}; уезд справочника назван в заголовке: {named}; "
          f"из них уезда нет в поле: {missing}")
    print("по архивам (пропуск / назван):")
    for a, n in by_arch.most_common(15):
        print(f"  {n:>6} / {named_arch[a]:<6} {a}")
    print("по месяцу внесения:", dict(sorted(by_month.items())))
    print("по «Территория: источник значения»:", dict(by_src.most_common()))
    print("файл:", out)


if __name__ == "__main__":
    main()
