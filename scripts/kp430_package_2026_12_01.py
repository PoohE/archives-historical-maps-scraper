"""Строка 4.30 «Книжные памятники» (вторая партия 1 106, после починки ключа КП): пакет к внесению после разбора моделью и просмотра (01.12.2026).

Вход — output/kp429_2026-12-01/triaged.jsonl (929 добранных: нет 815, обзор 80, наша 26, знаки 8).
Просмотр снял 9: вид завода (литография, не карта), учебник географии Пермской губ. 1910, «Путеводитель по Уралу»,
«Путешествие в Чердынь и Соликамск» (путевые записки), годовой отчёт Талашкинской школы, «Ежегодник Бленджини»,
землеописания и география всех частей света / главнейших государств (Пятунин, Гейм, «повествовательное
землеописание»). Территория: наша → губерния; обзор и знаки → «Европейская Россия».
Выход — output/upload_2026-12-01-kp429/paket_k_zalivke.jsonl для build_import_2026_11_21.py.
"""
import json
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "output" / "kp430_2026-12-01" / "triaged.jsonl"
OUT = ROOT / "output" / "upload_2026-12-01-kp430" / "paket_k_zalivke.jsonl"
EUR = "https://www.notion.so/3f80ba89eabe816ea713ebd7c24143c5"
DROP = ("Вид на железоделательный завод", "Учебник географии", "Путеводитель по Уралу", "Путешествие в города Чердынь",
        "Талашкинской", "Ежегодник Бленджини", "всех четырех частей света", "Новейшая география. Ч. 3 - Пятунин",
        "главнейших государств", "Первые опыты военной статистики",
        # 01.12, просмотр партии 4.30: планы городов вне серии (правило 24.11), медицина/климат города, не наша
        # губерния (Нижегородская и Ока), шрифты типографии, «Великая Татария», календарь
        "План гор. Смоленска", "План города Ярославля", "Климат Перми", "земской медицины", "Нижегородская губерния и Ока",
        "Образцы шрифтов типографии", "Великой Татарии", "Географический месяцослов")


def known_titles() -> set:
    import csv
    import glob
    csv.field_size_limit(10**9)
    norm = lambda t: re.sub(r"[^а-яёa-z0-9]", "", t.lower())[:60]  # noqa: E731
    out = set()
    for x in csv.DictReader(open(sorted(glob.glob(str(ROOT / "output/notion_catalog_*_merged.csv")))[-1], encoding="utf-8-sig")):
        if "НЭБ" in x["Архив хранения"] or "Национальная электронная" in x["Архив хранения"]:
            out.add(norm(x["Название источника"]))
    return out


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    st = Counter()
    global KNOWN, SEEN
    KNOWN, SEEN = known_titles(), set()
    with OUT.open("w", encoding="utf-8", newline="\n") as f:
        for r in map(json.loads, SRC.open(encoding="utf-8")):
            t, v = r["triage"], r["triage"].get("verdict")
            if v not in ("наша", "обзор", "знаки"):
                continue
            title = (r.get("zagolovok_polnyi") or r["zagolovok"]).replace(" | НЭБ Книжные памятники", "").strip()
            if re.sub(r"[^а-яёa-z0-9]", "", title.lower())[:60] in KNOWN or title in SEEN:
                st["уже есть у НЭБ/КП"] += 1
                continue
            SEEN.add(title)
            if any(d in title for d in DROP):
                st["снято просмотром"] += 1
                continue
            our = t.get("our")
            terr = (our if str(our).endswith("губерния") else f"{our} губерния") if v == "наша" and our else None
            y = r.get("god_izdaniya")
            y = int(y) if str(y or "").isdigit() else None
            cls = "знаки" if v == "знаки" else ("карта" if re.search(r"(?i)карт|атлас|план|часть .*уезда|tabula|carte|karte|charte|mappa|европейская часть|^рсфср$|треангуляц|московия", title) else "статистика")
            f.write(json.dumps({
                "key": r["key"], "holder": "НЭБ", "url": r["url"], "istochnik_kartochki": r["url"], "zagolovok_polnyi": title,
                "год_нижний": y, "год_верхний": y, "год_источник": "из карточки" if y else "", "class": cls,
                "level": (t.get("level") or "Губерния") if terr else "нет", "terr_class": terr,
                "terr_url": None if terr else EUR,
                "terr_src": "по названию (модель + просмотр)" if terr else "обзорный источник — Европейская Россия",
                "note": (f"«Книжные памятники» НЭБ (строка 4.29: карточки выпали из очереди добора 16.11 — ключ КП не распознавался), "
                         f"добор и разбор 01.12.2026 по решению владельца; вердикт «{v}». {t.get('why', '')}"),
            }, ensure_ascii=False) + "\n")
            st[v] += 1
    print(dict(st), "→", OUT)


if __name__ == "__main__":
    main()
