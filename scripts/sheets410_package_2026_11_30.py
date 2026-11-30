"""Набор 4.10: пакет к внесению после разбора моделью и ручного просмотра (30.11.2026).

Вход — output/sheets410_2026-11-30/triaged.jsonl (вердикты наша / обзор / знаки / нет).
Ручной просмотр 66 отобранных снял 7 (по правилам скоупа и прецеденту набора улова 30.11):
  * «План города Ярославля» — отдельный план города вне серии (правило 24.11 «планы городов отклоняем»);
  * два учебных атласа А. Ильина и «Атлас командира РККА» — учебные/общие, не источник по нашим губерниям;
  * две карты войны 1812 г. («театра войны», «от Немана до Москвы») — общие, как атлас 1812 в улове 30.11;
  * «Плановый архив Министерства земледелия (1837-1918)» — описание фонда РГИА ф. 1350, дела которого уже в каталоге.
«Акты писцового дела» модель отнесла к «знакам» — это публикация писцовых актов, переведено в «обзор».
Территория: наша → губерния; обзор и знаки → «Европейская Россия» (как у 12 принятых изданий знаков).
Выход — output/upload_2026-11-30-sheets410/paket_k_zalivke.jsonl для build_import_2026_11_21.py.
"""
import json
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "output" / "sheets410_2026-11-30" / "triaged.jsonl"
OUT = ROOT / "output" / "upload_2026-11-30-sheets410" / "paket_k_zalivke.jsonl"
EUR = "https://www.notion.so/3f80ba89eabe816ea713ebd7c24143c5"  # «Европейская Россия»
EXCLUDE = ("План города Ярославля", "атлас по географии России", "учебный атлас географии России",
           "Атлас командира РККА", "Карта театра войны 1812", "Карта войны 1812 года", "Плановый архив Министерства земледелия")
RECLASS = {"Акты писцового дела": "обзор"}
HOLDER = {"РГБ": "РГБ", "ПБ": "ПрБ", "КП": "НЭБ"}  # ключи ARCHIVE в build_import_2026_11_21.py


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    stat = Counter()
    with OUT.open("w", encoding="utf-8", newline="\n") as f:
        for r in map(json.loads, SRC.open(encoding="utf-8")):
            t, nf = r["triage"], r["notion_fields"]
            title = nf.get("Название источника", "")
            v = next((nv for k, nv in RECLASS.items() if k in title), t.get("verdict"))
            if v not in ("наша", "обзор", "знаки"):
                continue
            if any(e.lower() in title.lower() for e in EXCLUDE):
                stat["снято просмотром"] += 1
                continue
            our = t.get("our")
            terr = (our if str(our).endswith("губерния") else f"{our} губерния") if v == "наша" else None
            lo = nf.get("Год создания (нижняя)")
            if not lo:
                m = re.search(r"\b(1[6-9]\d\d)\b", title + " " + str(nf.get("Описание", "")))
                lo = int(m.group(1)) if m else None
            holder = HOLDER.get(r["holder"]) or nf.get("Архив хранения")
            cls = "знаки" if v == "знаки" else ("статистика" if "атлас" not in title.lower() and "карт" not in title.lower() else "карта")
            f.write(json.dumps({
                "key": r["key"], "holder": holder, "url": r["url"], "istochnik_kartochki": r["url"],
                "zagolovok_polnyi": title, "shelf": nf.get("Библиотечный шифр") or "",
                "год_нижний": lo, "год_верхний": lo, "год_источник": "из карточки" if lo else "",
                "class": cls, "level": (t.get("level") or "Губерния") if terr else "нет", "terr_class": terr,
                "terr_url": None if terr else EUR,
                "terr_src": "по описанию карточки (модель)" if terr else "обзорный источник — Европейская Россия",
                "note": (f"Набор 4.10 «листы без территории в заголовке» (добор 08.11.2026), разбор 30.11.2026: модель + "
                         f"просмотр; вердикт «{v}»{' — ' + terr if terr else ''}. {t.get('why', '')}"),
            }, ensure_ascii=False) + "\n")
            stat[v] += 1
    print(dict(stat), "→", OUT)


if __name__ == "__main__":
    main()
