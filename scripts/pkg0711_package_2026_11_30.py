"""Набор 4.18 «Пакет 07.11, на человека» (`series_package_20261107/package_still_human.jsonl`, 83) — пакет 30.11.2026.

Решение владельца 30.11.2026: «разбери пакет 07.11 83». 31 уже в каталоге (по ссылке/id, включая заливки 30.11),
44 добраны карточкой (`harvest_cards.py`, `output/pkg0711_2026-11-30/harvested.jsonl`), разбор — просмотр по одной:
  ВНОСИМ (20):
   * знаки и инструкции по 1941 г. — 10 (1853, 1870, 1886, 1907, 1912, 1914, 1924, 1929, 1937, знаки канцелярии
     генерал-квартирмейстера); территория «Европейская Россия», как у прежних изданий знаков;
   * обзорные атласы — 6: Атлас Российский 1745 (две копии РНБ через НЭБ), Российский атлас 1792/1793 и 1800,
     Atlas général 1795–1801. ⚠️ Пять из них и «Atlas russicus» (из набора 4.11) 30.11 ошибочно сняты как дубли:
     регулярка id НЭБ не брала заглавные буквы («RU_NLR…») и сводила разные записи к общему префиксу;
   * Генеральная карта Смоленской губернии на уезды (РНБ-Primo, robots — карточка не добиралась, заголовок из выдачи);
   * карты Московии XVII в. из Картфонда РГО — Герритс 1614, Блау 1635 и 1643 (в карточке РГО названия нет, только
     имя файла; название дано описательно, с пометкой).
  НЕ ВНОСИМ (24): знаки после 1941 г. (1946–2020, 12), закавказские межевые инструкции (3), чужие наместничества и
  губернии (Тобольское ×2, Рижское, Курское, Тобольская, Крым), «Собрание карт для путешествия» 1787, научный
  аппарат и репринт атласа 1800 (2012), «Охрана природы… в атласах» (1986).
Выход — output/upload_2026-11-30-pkg0711/paket_k_zalivke.jsonl для build_import_2026_11_21.py.
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HARV = ROOT / "output" / "pkg0711_2026-11-30" / "harvested.jsonl"
RGO411 = ROOT / "output" / "rgo411_2026-11-30" / "triaged.jsonl"
OUT = ROOT / "output" / "upload_2026-11-30-pkg0711" / "paket_k_zalivke.jsonl"
EUR = "https://www.notion.so/3f80ba89eabe816ea713ebd7c24143c5"
ZNAKI = ("BIBL_A_010696241", "rc_2590103", "v19_rc_1350055", "v19_rc_1522664", "v19_rc_1816843", "v19_rc_2112848",
         "F81E7334", "218758", "227241", "229195")
ATLAS = ("A1_32036", "A1_33550", "A1_33556", "DIGIT_67005", "BIBL_A_011505829")
OLD_MAPS = {"212900": ("Герритс Г. Карта Московии, 1614 (в карточке Картфонда РГО названия нет — файл 7451.pdf)", 1614),
            "212902": ("Блау В. Карта Московии, 1635 (в карточке Картфонда РГО названия нет — файл 7452.pdf)", 1635),
            "212745": ("Блау В. Карта Московии, 1643 (в карточке Картфонда РГО названия нет — файл 7098.pdf)", 1643)}
SMOL = "07NLR_LMS010112872"
HOLDER = {"РНБ": "РНБ-В"}


def clean(t: str) -> str:
    t = re.sub(r"\s*\|\s*НЭБ \[.*$", "", t)
    return re.sub(r"\s*—\s*(читать|книга автора).*$", "", t).strip()


def year(t: str):
    ys = [int(y) for y in re.findall(r"\b(1[6-9]\d\d)\b", t) if int(y) <= 1941]
    return min(ys) if ys else None


def rec(key, holder, url, title, y, kind, terr=None):
    return {"key": key, "holder": HOLDER.get(holder, holder), "url": url, "istochnik_kartochki": url,
            "zagolovok_polnyi": title, "год_нижний": y, "год_верхний": y, "год_источник": "из карточки" if y else "",
            "class": "знаки" if kind == "знаки" else "карта", "level": "Губерния" if terr else "нет",
            "terr_class": terr, "terr_url": None if terr else EUR,
            "terr_src": "по заголовку" if terr else "обзорный источник — Европейская Россия",
            "note": f"Набор 4.18 «пакет 07.11, на человека», разбор по одной 30.11.2026 по решению владельца; {kind}."}


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    out = []
    for h in map(json.loads, HARV.open(encoding="utf-8")):
        u, t = h["url"], clean(h.get("zagolovok_polnyi") or h.get("zagolovok") or "")
        hy = h.get("год_нижний") or h.get("year") or h.get("god")
        y = int(hy) if str(hy or "").isdigit() and int(hy) <= 1941 else year(t)
        tail = u.rstrip("/").rsplit("/", 1)[-1]
        if any(z in u for z in ZNAKI):
            out.append(rec(h["key"], h["holder"], u, t, y, "знаки"))
        elif any(a in u for a in ATLAS):
            out.append(rec(h["key"], h["holder"], u, t, y, "обзорный атлас"))
        elif tail in OLD_MAPS:
            out.append(rec(h["key"], h["holder"], u, *OLD_MAPS[tail], "обзорная карта Московии XVII в."))
        elif SMOL in u:
            out.append(rec(h["key"], h["holder"], u, "Генеральная карта Смоленской губернии на уезды разделенная", None,
                           "карта нашей губернии", "Смоленская губерния"))
    for r in map(json.loads, RGO411.open(encoding="utf-8")):  # «Atlas russicus» 1745, ошибочно снятый в 4.11
        if "DIGIT_103574" in r["url"]:
            out.append(rec(r["key"], "НЭБ", r["url"], r["title"], 1745, "обзорный атлас (возврат из набора 4.11)"))
    with OUT.open("w", encoding="utf-8", newline="\n") as f:
        for o in out:
            f.write(json.dumps(o, ensure_ascii=False) + "\n")
    print(f"в пакет: {len(out)} → {OUT}")


if __name__ == "__main__":
    main()
