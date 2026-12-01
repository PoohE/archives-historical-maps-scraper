"""Распознанные описи ГАКО → по таблице Excel на каждую опись + README → zip в source/Калужские_описи.

python scripts/gako_opisi_export_xlsx_2026_11_27.py
Вход: output/gako_opisi_2026-11-26/opisi_rows.jsonl (Claude Vision, 26–27.11.2026).
"""
import collections
import json
import zipfile
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font

ROOT = Path(__file__).resolve().parents[1]
IN = ROOT / "output" / "gako_opisi_2026-11-26" / "opisi_rows.jsonl"
TMP = ROOT / "output" / "gako_opisi_2026-11-26" / "xlsx"
ZIP = ROOT / "source" / "Калужские_описи" / "ГАКО_описи_распознанные_2026-11-27.zip"
COLS = ["Файл скана", "Тип страницы", "№ дела", "Прежний №", "Заголовок дела", "Крайние даты",
        "Листов", "Связка", "Продолжение с пред. стр.", "Обрыв на след. стр.", "Сомнительные места"]
README = """Распознанные описи Государственного архива Калужской области (ГАКО)
Институт географии РАН, проект РНФ 26-17-00347, 27.11.2026

Что это: машинное распознавание (Claude Vision) сканов описей, присланных архивом.
Одна таблица Excel = одна опись (фонд / опись / том). Одна строка = одна запись описи на странице.

Как читать:
- «Файл скана» — имя исходного файла, по нему строку можно сверить со сканом.
- Если запись описи начинается на одной странице и продолжается на другой, она дана двумя
  строками: «Обрыв на след. стр.» = да и «Продолжение с пред. стр.» = да.
- «Сомнительные места» — слова, которые модель прочитала неуверенно; [...] в тексте — неразборчиво.
- Итоговые записи описей («В опись внесено N дел») перенесены как есть (тип страницы «итоговая запись»).

Сверка с итоговыми записями описей: в 15 описях число номеров дел совпало точно, в 11 недобор
от 1 до 17 дел (пропуск строки, литерные номера вида 13а или неверно прочитанный номер) — эти места
требуют сверки со сканом. Текст не редактировался вручную и может содержать ошибки чтения.
"""


def yn(v) -> str:
    return "да" if v else ""


def main() -> None:
    rs = sorted((json.loads(x) for x in IN.open(encoding="utf-8")), key=lambda r: r["i"])
    by = collections.defaultdict(list)
    for r in rs:
        by[(r["fond"], r["opis"], r.get("tom"))].append(r)
    TMP.mkdir(parents=True, exist_ok=True)
    files, n_rows = [], 0
    for (fond, opis, tom), pages in sorted(by.items(), key=lambda z: (int(z[0][0]), int(z[0][1]), str(z[0][2]))):
        wb = Workbook()
        ws = wb.active
        ws.title = "опись"
        ws.append([f"ГАКО, ф. {fond}, оп. {opis}" + (f", т. {tom}" if tom else "") + f" — {pages[0]['folder']}"])
        ws["A1"].font = Font(bold=True)
        ws.append(COLS)
        for c in ws[2]:
            c.font = Font(bold=True)
        for p in pages:
            if p.get("error"):
                ws.append([p["file"], "не распознано"])
                continue
            kind = p.get("page_kind") or ""
            for x in p.get("rows") or []:
                ws.append([p["file"], kind, x.get("delo"), x.get("old_no"), x.get("title"), x.get("dates"),
                           x.get("sheets"), x.get("svyazka"), yn(x.get("continued")), yn(x.get("cut")),
                           "; ".join(x.get("doubt") or [])])
                n_rows += 1
            if p.get("total"):
                ws.append([p["file"], "итоговая запись", None, None, p["total"]])
            if not p.get("rows") and not p.get("total"):
                ws.append([p["file"], kind])
        for col, w in zip("ABCDEFGHIJK", (24, 14, 8, 9, 80, 18, 8, 8, 10, 10, 30)):
            ws.column_dimensions[col].width = w
        for row in ws.iter_rows(min_row=3):
            row[4].alignment = Alignment(wrap_text=True, vertical="top")
        name = f"ГАКО_ф{fond}_оп{opis}" + (f"_т{tom}" if tom else "") + ".xlsx"
        wb.save(TMP / name)
        files.append(TMP / name)
    with zipfile.ZipFile(ZIP, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("README.txt", README)
        for f in files:
            z.write(f, f.name)
    print(f"описей {len(files)}, строк {n_rows}, страниц {len(rs)} → {ZIP} ({ZIP.stat().st_size // 1024} КБ)")


if __name__ == "__main__":
    main()
