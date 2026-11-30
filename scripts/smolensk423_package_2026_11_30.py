"""Набор 4.23 «Смоленская ОУНБ: ряд губернского статкомитета» (54) → пакет к внесению (30.11.2026).

Решение владельца 30.11.2026 («да» на предложение начать со смоленских 54). Вход —
`output/smolensk_package_20261022/НА_ЗАЛИВКУ_ряд_губстаткомитета.jsonl` (гейт 22.10 «принято»: пространственное
описание + наша территория). Сверено 30.11 по ссылкам: ни одного в каталоге (СОУНБ в каталоге 43 других записи);
копии тех же изданий от ГПИБ/РГБ/ПрБ/НЭБ есть — экземпляр СОУНБ отдельная запись, как принято для других держателей.
Доступ у СОУНБ — по паролю → «Ограниченный доступ» (как у 43 записей СОУНБ в каталоге).
Выход — output/upload_2026-11-30-smolensk423/paket_k_zalivke.jsonl для build_import_2026_11_21.py.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "output" / "smolensk_package_20261022" / "НА_ЗАЛИВКУ_ряд_губстаткомитета.jsonl"
OUT = ROOT / "output" / "upload_2026-11-30-smolensk423" / "paket_k_zalivke.jsonl"
SOUNB = "Смоленская областная универсальная научная библиотека им. А.Т. Твардовского (СОУНБ)"


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    n = 0
    with OUT.open("w", encoding="utf-8", newline="\n") as f:
        for r in map(json.loads, SRC.open(encoding="utf-8")):
            y = int(r["god"]) if str(r.get("god", "")).isdigit() else None
            f.write(json.dumps({
                "key": f"СОУНБ:{r['nomer']}", "holder": SOUNB, "url": r["url"], "istochnik_kartochki": r["url"],
                "zagolovok_polnyi": r["zagolovok"].split(" / ")[0].strip(),
                "год_нижний": y, "год_верхний": y, "год_источник": "из карточки" if y else "",
                "class": "статистика", "level": "Губерния", "terr_class": "Смоленская губерния",
                "terr_src": "по заголовку (гейт 22.10)",
                "access": "Ограниченный доступ" if r.get("dostup") == "по паролю" else "Открытый доступ",
                "note": ("Набор 4.23 «Смоленская ОУНБ: ряд губернского статкомитета» (пакет 22.10.2026, гейт — пространственное "
                         f"описание + территория проекта), внесено 30.11.2026 по решению владельца. Доступ на сайте СОУНБ: "
                         f"{r.get('dostup') or 'открыт'}. Копии этого издания у других держателей: {r.get('dubl_v_drugom_pakete') or '—'}."),
            }, ensure_ascii=False) + "\n")
            n += 1
    print(f"в пакет: {n} → {OUT}")


if __name__ == "__main__":
    main()
