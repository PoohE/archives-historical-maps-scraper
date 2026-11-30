"""Условные знаки и инструкции из наборов 30.11 → пакет к внесению (решение владельца 30.11.2026).

Владелец: «Все, что связано с условными знаками, вноси, все» и «закавказские межевые инструкции тоже вноси» —
граница 1941 г. и территориальный фильтр к изданиям знаков и межевых инструкций НЕ применяются.
Вход — output/znaki_2026-11-30/candidates.jsonl (`znaki_collect_2026_11_30.py`, 56). Просмотр снял 8 не о знаках:
автореферат о селекции ржи, ландкарта Якутского уезда, учебный атлас «Мир» (приёмы классного черчения), четыре карты
ГАЯО чужих губерний (только пояснения к условным знакам на самой карте), инструкция по геологической съёмке.
Территория — «Европейская Россия» (как у прежних изданий знаков). Выход — output/upload_2026-11-30-znaki/.
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "output" / "znaki_2026-11-30" / "candidates.jsonl"
OUT = ROOT / "output" / "upload_2026-11-30-znaki" / "paket_k_zalivke.jsonl"
EUR = "https://www.notion.so/3f80ba89eabe816ea713ebd7c24143c5"
DROP = ("озимой ржи", "Якутского уезда", "Учебный географический атлас", "пояснениями к условным знакам", "Геологическая карта Туркестанского",
        "геологической съемке четвертичных")
HOLDER = {"neb": "НЭБ", "rgo": "РГО", "ПБ": "ПрБ"}


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    n = 0
    with OUT.open("w", encoding="utf-8", newline="\n") as f:
        for r in map(json.loads, SRC.open(encoding="utf-8")):
            if any(d in r["title"] for d in DROP):
                continue
            t = re.sub(r"\s*\|\s*НЭБ \[.*$", "", r["title"])
            t = re.sub(r"\s*—\s*(читать|книга автора).*$", "", t).strip()
            ys = [int(y) for y in re.findall(r"\b(1[6-9]\d\d|20[0-2]\d)\b", f"{r['title']} {r['desc']}")]
            y = min(ys) if ys else None
            f.write(json.dumps({
                "key": r["url"], "holder": HOLDER.get(r["holder"], r["holder"]), "url": r["url"], "istochnik_kartochki": r["url"],
                "zagolovok_polnyi": t, "год_нижний": y, "год_верхний": y, "год_источник": "из карточки" if y else "",
                "class": "знаки", "level": "нет", "terr_class": None, "terr_url": EUR,
                "terr_src": "издание условных знаков / инструкция — Европейская Россия",
                "note": (f"Условные знаки и инструкции (набор {r['src']}), внесено 30.11.2026 по решению владельца «всё, что "
                         "связано с условными знаками, вносить» — без границы 1941 г. и территориального фильтра; "
                         "материал главы 5А пособия и статьи о преемственности знаков."),
            }, ensure_ascii=False) + "\n")
            n += 1
    print(f"в пакет: {n} → {OUT}")


if __name__ == "__main__":
    main()
