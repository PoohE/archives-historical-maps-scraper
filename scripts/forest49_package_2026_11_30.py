"""Набор 4.9: пакет к внесению после разбора, добора карточек и просмотра (30.11.2026).

Вход — output/forest49_2026-11-30/{triaged,harvested}.jsonl. Просмотр снял:
  * НЭБ-копии записей РГБ (000199_000009_<id> = РГБ 01<id>) — 3 пары;
  * страницу выставки РНБ (expositions.nlr.ru) — не карточка;
  * нормативные тексты без описания территории: «Порядок отпуска лесных материалов крестьянам…»,
    «Сборник узаконений… уставов горных» (Скоров).
Карточка РНБ-Primo не добиралась (robots: Disallow) — вносится с заголовком из выдачи.
Территория — губерния по вердикту модели; «Леса Западной области» (Арнольд) — Смоленская.
Выход — output/upload_2026-11-30-forest49/paket_k_zalivke.jsonl для build_import_2026_11_21.py.
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
W = ROOT / "output" / "forest49_2026-11-30"
OUT = ROOT / "output" / "upload_2026-11-30-forest49" / "paket_k_zalivke.jsonl"
DROP = ("000199_000009_009202276", "000199_000009_003606509", "000199_000009_003666668", "expositions.nlr.ru")
DROP_TITLE = ("Порядок отпуска лесных материалов", "Сборник узаконений и распоряжений")
OUR_FIX = {"Леса Западной области": "Смоленская"}
HOLDER = {"primo.nlr.ru": "РНБ-В"}


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    tri = {r["url"]: r for r in map(json.loads, (W / "triaged.jsonl").open(encoding="utf-8"))}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    n = 0
    with OUT.open("w", encoding="utf-8", newline="\n") as f:
        for h in map(json.loads, (W / "harvested.jsonl").open(encoding="utf-8")):
            title = re.sub(r"\s*\|\s*НЭБ \[.*$", "", h.get("zagolovok_polnyi") or h.get("zagolovok") or "").strip()
            title = re.sub(r"\s*-\s*Российская Национальная Библиотека$", "", title)
            if any(d in h["url"] for d in DROP) or any(d in title for d in DROP_TITLE):
                continue
            t = tri[h["url"]]["triage"]
            our = next((v for k, v in OUR_FIX.items() if k in title), t.get("our"))
            terr = f"{our} губерния" if our else None
            bare = re.sub(r"\(\d{4}-\d{4}\)", "", title)  # годы жизни автора — не год издания (грабля 21.11)
            years = [int(y) for y in re.findall(r"\b(1[6-9]\d\d)\b", bare) if int(y) <= 1941]
            lo = min(years) if years else None
            f.write(json.dumps({
                "key": h["key"], "holder": HOLDER.get(h["holder"], h["holder"]), "url": h["url"], "istochnik_kartochki": h["url"],
                "zagolovok_polnyi": title, "shelf": h.get("shifr") or h.get("shelf") or "",
                "год_нижний": lo, "год_верхний": lo, "год_источник": "из заголовка" if lo else "",
                "class": "карта" if re.match(r"(Калужская губерния\. )?(План|Карта|Атлас)", title) else "статистика",
                "level": "Губерния" if terr else "нет", "terr_class": terr,
                "terr_url": None if terr else "https://www.notion.so/3f80ba89eabe816ea713ebd7c24143c5",
                "terr_src": "по описанию карточки (модель)" if terr else "обзорный источник — Европейская Россия",
                "note": f"Набор 4.9 «лес, новые из прогона 09.11», разбор 30.11.2026: модель + добор карточки + просмотр; "
                        f"{terr or 'обзорный'}. {t.get('why', '')}",
            }, ensure_ascii=False) + "\n")
            n += 1
    print(f"в пакет: {n} → {OUT}")


if __name__ == "__main__":
    main()
