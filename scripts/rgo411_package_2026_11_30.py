"""Набор 4.11: пакет из 10 записей к внесению (решение владельца 30.11.2026 «да, внеси и переведи в принято»).

Вход — output/rgo411_2026-11-30/triaged.jsonl; отбор — по ссылкам после сверки с каталогом и просмотра
(см. PROGRESS 30.11). Выход — output/upload_2026-11-30-rgo411/paket_k_zalivke.jsonl для build_import_2026_11_21.py.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "output" / "rgo411_2026-11-30" / "triaged.jsonl"
OUT = ROOT / "output" / "upload_2026-11-30-rgo411" / "paket_k_zalivke.jsonl"
EUR = "https://www.notion.so/3f80ba89eabe816ea713ebd7c24143c5"  # «Европейская Россия»
PICK = {  # хвост ссылки → территория (None — обзорная)
    "123456789/234245": None, "123456789/234424": None, "123456789/234041": None, "123456789/212930": None,
    "123456789/236591": None, "123456789/227304": None, "123456789/236622": "Пермская губерния",
    "000202_000006_252024": None, "000202_000006_252025": None, "000202_000006_1276933": None,
}


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    n = 0
    with OUT.open("w", encoding="utf-8", newline="\n") as f:
        for r in map(json.loads, SRC.open(encoding="utf-8")):
            tail = next((k for k in PICK if r["url"].rstrip("/").endswith(k)), None)
            if not tail:
                continue
            t = r["triage"]
            title = r.get("title") or ""
            if title.endswith(".pdf"):  # у РГО вместо названия — имя файла; название — из описания
                title = (r.get("description") or "").split(". 1 л.")[0]
            terr = PICK[tail]
            lo = int(r["year_lo"]) if r.get("year_lo") else None
            hi = int(r["year_hi"]) if r.get("year_hi") else lo
            f.write(json.dumps({
                "key": r["key"], "holder": "РГО" if r["pack"] == "rgo" else "НЭБ", "url": r["url"],
                "istochnik_kartochki": r["url"], "zagolovok_polnyi": title, "shelf": r.get("shelf") or "",
                "scale": r.get("scale"), "scale_src": r.get("scale_src") or "",
                "год_нижний": lo, "год_верхний": hi, "год_источник": "из карточки" if lo else "",
                "class": r["class"], "level": "Губерния" if terr else "нет", "terr_class": terr,
                "terr_url": None if terr else EUR,
                "terr_src": "по описанию карточки (модель)" if terr else "обзорный источник — Европейская Россия",
                "note": (f"Набор 4.11 (карточки РГО/НЭБ, добор 09–13.11.2026), разбор 30.11.2026: модель + просмотр; "
                         f"{'наша — ' + terr if terr else 'обзорный — Европейская Россия'}; класс «{r['class']}». {t.get('why', '')}"),
            }, ensure_ascii=False) + "\n")
            n += 1
    print(f"в пакет: {n} → {OUT}")


if __name__ == "__main__":
    main()
