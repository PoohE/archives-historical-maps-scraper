"""Строка 4.31 — Ростовский уезд: поиск печатных изданий из описи коллег в библиотеках (01.12.2026).

Архивная часть (ГАЯО) автоматически не ищется: поиск, перечни фондов и описей af.yar-archives.ru закрыты
капчей «Я не робот» — её не обходим. Здесь — печатные позиции, Яндекс Search API по сайтам библиотек
(движок `series_library_sweep.run_query`).

  python scripts/rostov431_search_2026_12_01.py   # → output/rostov431_2026-12-01/search.jsonl
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from series_library_sweep import run_query  # noqa: E402

OUT = Path(__file__).resolve().parents[1] / "output" / "rostov431_2026-12-01"
SITES = ["rusneb.ru", "search.rsl.ru", "prlib.ru", "elib.shpl.ru", "elib.rgo.ru"]
ITEMS = {
    "S01": ["Список населенных мест Ярославской губернии 1857", "Ярославская губерния список населенных мест 1865"],
    "S03": ["Экономическое положение Ростовского уезда в 1880"],
    "S04": ["Труды Ярославского губернского статистического комитета выпуск 3", "Труды Ярославского губернского статистического комитета выпуск 8",
            "Труды Ярославского губернского статистического комитета выпуск 10"],
    "S05": ["Титов Сведения о кустарных промыслах Ростовского уезда 1879", "Труды комиссии по исследованию кустарной промышленности выпуск 6"],
    "S06": ["Оценка пашни Ростовского уезда", "Оценка пашни Ростовского уезда выпуск 101 Ярославское губернское земство"],
    "K09": ["Карта Ростовского уезда 1850", "Карта Ярославской губернии Ростовского уезда 1850"],
    "K07": ["План Большой Суздальской дороги Ростовский уезд"],
    "K11": ["Лесной атлас Ростовского уезда 1846"],
    "K12": ["Менде топографическая межевая карта Ярославской губернии", "Межевой атлас Ярославской губернии Менде"],
}


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    OUT.mkdir(parents=True, exist_ok=True)
    with (OUT / "search.jsonl").open("w", encoding="utf-8") as f:
        for item, phrases in ITEMS.items():
            seen = set()
            for ph in phrases:
                for site in SITES:
                    for r in run_query(f"site:{site} {ph}", results=10):
                        u = r.get("url") or r.get("link")
                        if not u or u in seen:
                            continue
                        seen.add(u)
                        f.write(json.dumps({"item": item, "q": ph, "site": site, "url": u,
                                            "title": r.get("title"), "snippet": (r.get("snippet") or r.get("passage") or "")[:300]},
                                           ensure_ascii=False) + "\n")
            print(item, "найдено ссылок:", len(seen), flush=True)


if __name__ == "__main__":
    main()
