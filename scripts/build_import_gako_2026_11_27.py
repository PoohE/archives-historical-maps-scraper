"""Адаптер ГАКО (описи межевых учреждений Калужской губ.) → notion_import.csv для моста (27.11.2026).

Вход: output/gako_opisi_2026-11-26/package.jsonl (5 888 дел, gako_package_2026_11_27.py) +
output/upload_2026-11-27_gako/typed.jsonl (разметка одним проходом, gaso_ural_classify --src …).
Правила и колонки — из build_import_2026_11_11.py.

Решения владельца 27.11.2026:
  * тип однотипных межевых дел — по фондообразователю, а не по модели (модель разнесла
    «Дело об отмежевании…» по B8/B11/C1 случайно): фонды уездных межевых контор и канцелярий
    XVIII в. → C1 «Материалы Генерального межевания» (дело позже 1800 г. → B11); посреднические
    комиссии и Калужский межевой архив XIX в. → B11. Картографию (A*) и отсев модели не трогаем;
  * ссылки на онлайн-архив у ГАКО нет (страниц дел в сети нет, сайт архива не открываем) —
    поле пустое, ключ записи — служебная колонка «_key» (шифр), шифр и скан описи — в примечании.

  python scripts/build_import_gako_2026_11_27.py
"""
import csv
import json
import re
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_import_2026_11_11 as b  # noqa: E402

from common import fix_stdout, load_env  # noqa: E402
from territory_gate import classify  # noqa: E402

OUT = b.OUT
SRC = OUT / "gako_opisi_2026-11-26" / "package.jsonl"
WORK = OUT / "upload_2026-11-27_gako"
TYPED = WORK / "typed.jsonl"
CODES = OUT / "upload_2026-11-11" / "type_codes.json"
TODAY = "2026-11-27"
HOLDER = "ГАКО"
F18 = {"60", "75", "180", "181", "189", "190", "232", "234", "381", "382", "1167"}
F19 = {"334", "469", "656", "657", "740"}
CITY = re.compile(r"\bгород|\bгор\.\s*[А-ЯЁ]|\bг\.\s*[А-ЯЁ]", re.I)
SAME = re.compile(r"^\s*(?:то\s*же|тоже|-\s*\"?-|„|\")[\s,.:;-]*", re.I)
#: уезды Калужской губ.: основа в заголовке (любой падеж, перенос «Ко-зельского» склеен не всегда) →
#: точное название в справочнике территорий
UEZD_FULL = {"Боровский": "Боровский уезд", "Жиздринский": "Жиздринский уезд", "Калужский": "Калужский уезд",
             "Козельский": "Козельский уезд", "Лихвинский": "Лихвинский уезд",
             "Малоярославецкий": "Малоярославецкий уезд", "Медынский": "Медынский уезд",
             "Мещовский": "Мещовский уезд", "Мосальский": "Мосальский уезд",
             "Перемышльский": "Перемышльский уезд", "Серпейский": "Серпейский уезд (до реформы)",
             "Тарусский": "Тарусский уезд"}
UEZD_RX = [(re.compile(rf"\b{s}[а-я]*\s+уезд", re.I), UEZD_FULL[u]) for s, u in (
    ("Боровск", "Боровский"), ("Жиздрин", "Жиздринский"), ("Калужск", "Калужский"), ("Козельск", "Козельский"),
    ("Лихвинск", "Лихвинский"), ("Малоярославецк", "Малоярославецкий"), ("Медынск", "Медынский"),
    ("Мещ[ео]вск", "Мещовский"), ("М[ао]сальск", "Мосальский"),
    ("Перемышльск", "Перемышльский"), ("Серпейск", "Серпейский"), ("Тарусск", "Тарусский"))]


def main() -> None:  # noqa: PLR0912, PLR0915
    fix_stdout()
    load_env(b.ENV)
    codes = json.loads(CODES.read_text(encoding="utf-8"))
    src = [json.loads(x) for x in SRC.open(encoding="utf-8") if x.strip()]
    typed = [json.loads(x) for x in TYPED.open(encoding="utf-8") if x.strip()]
    assert len(src) == len(typed), "пакет и разметка разной длины"
    rows, rels, dropped, stat = [], [], [], Counter()
    last_full: dict[tuple, str] = {}

    def drop(r, code, why, kind):
        stat[kind] += 1
        dropped.append({"fond": r["fond"], "opis": r["opis"], "delo": r["delo"], "title": r["title"][:300],
                        "code": code, "why": why, "kind": kind})

    for t, r in zip(typed, src):
        key_op = (r["fond"], r["opis"], r.get("tom"))
        title, expanded = r["title"].strip(), False
        if SAME.match(title) and last_full.get(key_op):
            tail = SAME.sub("", title).strip(" ,.;:-")
            title, expanded = (f"{last_full[key_op]} — {tail}" if tail else last_full[key_op]), True
            stat["заголовок развёрнут из «то же»"] += 1
        elif not SAME.match(title):
            last_full[key_op] = title

        code = str(t.get("code") or "None")
        model_code = code
        if code in ("B8", "B11", "C1"):
            lo = r.get("year_lo")
            if r["fond"] in F18:
                code = "C1" if (lo is None or lo <= 1800) else "B11"
            elif r["fond"] in F19:
                code = "B11"
        if code != model_code:
            stat[f"тип по правилу: {model_code}→{code}"] += 1
        if code not in codes:
            drop(r, code, "модель: не относится ни к одному типу каталога", "отсев: не наш тип")
            continue
        # «Воронежского уезда» в делах Перемышльской и Калужской контор — ошибка чтения
        # «Воротынского» (Воротынский уезд Калужской провинции, упразднён в 1777): соседние
        # дела тех же описей названы «Воротынского уезда». Не отсев, а пометка (27.11.2026).
        voronezh = bool(re.search(r"Воронежск\w*\s+уезд", title))
        if voronezh:
            note_vor = ("В описи распознано «Воронежского уезда» — вероятно, «Воротынского» (соседние дела "
                        "описи — Воротынский уезд); сверить со сканом.")
            stat["«Воронежский» → вероятно Воротынский, оставлено"] += 1
        if not voronezh and classify(title)[0] == "чужая":
            drop(r, code, "территориальный гейт: названа территория вне четырёх губерний",
                 "отсев: чужая территория (гейт)")
            continue

        fond, opis, delo = r["fond"], r["opis"], str(r.get("delo") or "")
        tom = f", т. {r['tom']}" if r.get("tom") else ""
        shifr = f"ГАКО, ф. {fond}, оп. {opis}{tom}, д. {delo or 'б/н'}"
        row = dict.fromkeys(b.COLUMNS + b.PROV_COLUMNS, "")
        row.update({"Автор внесения": "Агент", "Дата внесения": TODAY, "Статус приёмки": "кандидат",
                    "Язык": "Русский", "DC Type": b.dc_type(code), "Название источника": title[:1900],
                    "Фонд": f"Ф-{fond}", "Опись": opis + (f" т. {r['tom']}" if r.get("tom") else ""),
                    "Единица хранения": delo, "Статус доступа": "Только метаданные"})
        level = str(t.get("level") or "")
        if level in ("Губерния", "Уезд", "Волость", "Нас. пункт", "Дача"):
            row["Административный уровень"] = level
            row["Административный уровень: источник значения"] = "из заголовка"
        else:
            row["Административный уровень: источник значения"] = "не установлен"
        row["Описание"] = f"{r['fond_name']}. Крайние даты по описи: {r.get('dates') or '—'}."[:1900]
        sh, size = b.sheets_and_size(r.get("sheets"))
        row["Листы / страницы"], row["Размер листа (мм)"] = sh, size
        scans = ", ".join(r["scan"])
        note = [f"Шифр: {shifr}. Онлайн-страниц дел у ГАКО нет: запись по скану описи, присланному архивом "
                f"(«{r['folder']}», файл {scans}).",
                "Опись распознана моделью 26.11.2026 — заголовок сверять с образом."]
        if r.get("old_no"):
            note.append(f"Прежний номер дела: {r['old_no']}.")
        if r.get("svyazka"):
            note.append(f"Связка: {r['svyazka']}.")
        if len(r["scan"]) > 1:
            note.append("Запись описи перенесена со страницы на страницу — склеена.")
        if expanded:
            note.append("Заголовок развёрнут из «то же» предыдущей строки описи — проверить при сверке.")
        if voronezh:
            note.append(note_vor)
        if r.get("doubt"):
            note.append("Неуверенно прочитано: " + "; ".join(map(str, r["doubt"]))[:300] + ".")

        lo, hi = r.get("year_lo"), r.get("year_hi")
        if r.get("year_suspect"):
            note.append(f"Год по описи сомнителен ({r.get('dates')}) — в поля года не писан.")
            lo = hi = None
            stat["год: сомнителен, не писан"] += 1
        if lo:
            row["Год создания (нижняя)"], row["Год создания (верхняя)"] = str(lo), str(hi)
        row["Год: источник значения"] = b.YEAR_SRC.get("из описи" if lo else "нет", "нет")
        if lo and int(lo) > 1917:
            row["Статус приёмки"] = "отклонено"
            note.append("Отклонено: дело позже 1917 г. — за границей отбора каталога.")
            stat["отклонено: позже 1917"] += 1
        row["Масштаб: источник значения"] = "не установлен"

        # ⚠️ Уезд передаём ПОЛНЫМ названием справочника («Медынский уезд»): индекс моста хранит
        # stem полного имени, и «Медынского»/«Медынский» без слова «уезд» не находится —
        # прочие пакеты из-за этого привязывали только губернию (найдено 27.11.2026).
        in_title = [full for rx, full in UEZD_RX if rx.search(title)]
        if in_title:
            hints = [*in_title, "Калужская губерния"]
            row["Территория: источник значения"] = "из заголовка"
        else:
            hints = [UEZD_FULL[u] for u in r["uezd"]] + ["Калужская губерния"]
            row["Территория: источник значения"] = "по фондообразователю"
            note.append(f"Территория по фондообразователю ({r['fond_name']}): в заголовке дела не названа.")
        if code == "A6" and CITY.search(title):
            row["Статус приёмки"] = "отклонено"
            note.append("Отклонено по правилу владельца «планы городов отклоняем».")
            stat["отклонено: план города"] += 1
        why = (f" (по правилу фондообразователя 27.11; модель дала {model_code})" if code != model_code
               else " (разметка моделью 27.11)")
        note.append(f"Тип: {code}{why}.")
        row["Примечания"] = " ".join(note)[:1900]
        row["_key"] = f"gako:{fond}/{opis}" + (f"/т{r['tom']}" if r.get("tom") else "") + f"/{delo or 'бн'}"
        rows.append(row)
        rels.append({"url": row["_key"], "relations": [
            {"property": "Архив хранения", "source_label": HOLDER},
            {"property": "Тип источника", "target_url": "https://www.notion.so/" + codes[code].replace("-", "")}],
            "territory_hints": hints})
        stat["вносим"] += 1
        stat[f"код {code}"] += 1
        stat[f"территория: {row['Территория: источник значения']}"] += 1

    seen: Counter = Counter()  # один номер дела дважды (повтор/литера) — разводим ключ
    for row, rel in zip(rows, rels):
        base = row["_key"]
        seen[base] += 1
        if seen[base] > 1:
            row["_key"] = rel["url"] = f"{base}-{seen[base]}"
            row["Примечания"] = (row["Примечания"] + f" Номер дела повторяется в описи (строка {seen[base]})"
                                 " — сверить со сканом.")[:1900]
            stat["повтор номера дела"] += 1
    d = WORK / "gako2711_review_run"
    d.mkdir(parents=True, exist_ok=True)
    with (d / "notion_import.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=b.COLUMNS + b.PROV_COLUMNS + ["_key"])
        w.writeheader()
        w.writerows(rows)
    (d / "export_review.json").write_text(json.dumps({"records": rels}, ensure_ascii=False, indent=1),
                                          encoding="utf-8")
    with (WORK / "dropped.jsonl").open("w", encoding="utf-8") as f:
        for x in dropped:
            f.write(json.dumps(x, ensure_ascii=False) + "\n")
    keys = Counter(r["_key"] for r in rows)
    print(f"к внесению {len(rows)} → {d}\nотсев {len(dropped)} → {WORK / 'dropped.jsonl'}; "
          f"дублей ключа {sum(v - 1 for v in keys.values() if v > 1)}")
    for k, v in sorted(stat.items(), key=lambda z: -z[1]):
        print(f"  {v:6d}  {k}")


if __name__ == "__main__":
    main()
