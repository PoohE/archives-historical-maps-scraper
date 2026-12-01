"""Адаптер ГАСО-Урал ф. 59, 24, 55 → notion_import.csv для моста (26.11.2026).

Вход: output/gaso_ural/package_59_24_55.jsonl (распознанные описи, Vision на Винки 25.11) +
output/upload_2026-11-26_gaso/typed.jsonl (разметка одним проходом 26.11).
Правила и колонки — из build_import_2026_11_11.py (импортируются, не копируются).

Решения владельца 26.11.2026:
  * губерния, не названная в заголовке, — по фондообразователю («г. Екатеринбург Пермской
    губернии» → Пермская), КРОМЕ дел, где назван завод/округ/уезд другой губернии: список
    `Граф инфрастуктуры\\заводы_вне_Пермской_ГАСО-Урал_2026-11-26.csv` («годится» владельца);
    такие дела — отсев с записью решения; названия с пометкой «?» — отложены до проверки;
  * ложные срабатывания гейта по фамилиям и прилагательным («Демидов» → Смоленская,
    «Козельских», «Боровском» → Калужская) не считаются названием губернии: губерния из
    гейта принимается, только если модель прочла её в заголовке (поле terr);
  * планы ЦЕЛЫХ ГОРОДОВ (A6 со словом «город»/«г.») — статус «отклонено» (правило
    «планы городов отклоняем», исключение — только серии; здесь серий нет).

  python build_import_gaso_2026_11_26.py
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

OUT = b.OUT
SRC = OUT / "gaso_ural" / "package_59_24_55.jsonl"
WORK = OUT / "upload_2026-11-26_gaso"
TYPED = WORK / "typed.jsonl"
CODES = OUT / "upload_2026-11-11" / "type_codes.json"
FOREIGN_CSV = Path(r"D:\Yandex.Disk\History&Geography\Граф инфрастуктуры\заводы_вне_Пермской_ГАСО-Урал_2026-11-26.csv")
TODAY = "2026-11-26"
PERM_HINT = ["Пермская губерния"]
CITY = re.compile(r"\bгород|\bг\.\s*[А-ЯЁ]", re.I)
YEARS = re.compile(r"(?<!\d)(1[6-9]\d{2})(?!\d)")
STEM = {"Пермская": "перм", "Смоленская": "смолен", "Калужская": "калуж", "Ярославская": "ярослав"}
RECOG = "25.11.2026"
PERM_UEZD = re.compile(r"перм|екатеринбург|верхотур|камышлов|шадрин|ирбит|красноуфим|осинск|кунгур|оханск|соликам|чердын")
LINKMAP: dict[str, str] = {}   # 01.12, оп. 14 ф. 59: свой путь сканов на портале (lists/3499/…), карта номер → адрес
RUN = "gaso2611_review_run"

# 01.12: тот же адаптер для ф. 59 оп. 14 —
#   python build_import_gaso_2026_11_26.py --op14
if "--op14" in sys.argv:
    SRC = OUT / "gaso_ural" / "package_59_14.jsonl"
    WORK = OUT / "upload_2026-12-01_gaso59_14"
    TYPED = WORK / "typed.jsonl"
    TODAY, RECOG, RUN = "2026-12-01", "01.12.2026", "gaso0112_review_run"
    LINKMAP = json.loads((OUT / "gaso_ural" / "scans_59_14_map.json").read_text(encoding="utf-8"))


def foreign_names() -> dict[str, tuple[str, str]]:
    out = {}
    with FOREIGN_CSV.open(encoding="utf-8-sig") as f:
        for r in csv.DictReader(f, delimiter=";"):
            if r["губерния"] not in ("Пермская", "не определено"):
                out[r["имя в заголовке"]] = (r["губерния"], r["уверенность"])
    return out


def main() -> None:  # noqa: PLR0912, PLR0915
    fix_stdout()
    load_env(b.ENV)
    stem_index, _g, _r = b.tr.load_indexes(b.api, b.TERR_DB, b.REG_DB)
    codes = json.loads(CODES.read_text(encoding="utf-8"))
    src = [json.loads(x) for x in SRC.open(encoding="utf-8") if x.strip()]
    typed = [json.loads(x) for x in TYPED.open(encoding="utf-8") if x.strip()]
    assert len(src) == len(typed), "пакет и разметка разной длины"
    foreign = foreign_names()
    frx = re.compile(r"\b(" + "|".join(map(re.escape, sorted(foreign, key=len, reverse=True))) + r")\b")

    rows, rels, dropped, stat = [], [], [], Counter()

    def drop(t, r, why, kind):
        stat[kind] += 1
        dropped.append({"n": t["n"], "fond": r["fond"], "opis": r["opis"], "delo": r["delo"],
                        "title": t["title"][:300], "code": t.get("code"), "why": why, "kind": kind})

    last_dates: dict[tuple, str] = {}
    for t, r in zip(typed, src):
        t = {**t, "title": str(t.get("title") or r.get("title") or "")}
        # даты: машинописные I/О вместо 1/0 и знак «то же» (") — по строке выше той же описи
        raw = str(r.get("dates") or "").strip()
        key_op = (r["fond"], r.get("opis"))
        ditto = raw in ('"', "«", "»", "„", "''", "-\"-", "то же")
        dates_fixed = last_dates.get(key_op, "") if ditto else re.sub(
            r"(?<![\dА-Яа-яA-Za-z])[1IІ][6-9IІ][\dIІО]{2}(?!\d)",
            lambda m: m.group(0).translate(str.maketrans("IІО", "110")), raw.replace("I8", "18").replace("I9", "19").replace("I7", "17"))
        if not ditto and YEARS.search(dates_fixed):
            last_dates[key_op] = dates_fixed
        code = str(t.get("code") or "None")
        if code == "None":
            drop(t, r, "разметка не получена (битый ответ модели) — переразметить", "отложено: нет разметки")
            continue
        if code not in codes:
            drop(t, r, "модель: не относится ни к одному типу каталога", "отсев: не наш тип")
            continue

        scope = r.get("scope")
        terr_model = str(t.get("terr") or "").strip()
        tl = terr_model.lower().replace("ё", "е")
        gubs = [g for g in (r.get("gub") or []) if STEM.get(g, "#") in tl]   # губерния, реально прочитанная в заголовке
        if scope == "чужая":
            drop(t, r, "территориальный гейт: в заголовке названа территория вне четырёх губерний", "отсев: чужая территория (гейт)")
            continue
        # 01.12, оп. 14: гейт не знает уездов Оренбургской, Уфимской, Вятской губерний и Тургайской обл.
        # («Челябинский уезд», «Глазовский уезд») — 466 таких дел ушли бы в Пермскую «по фондообразователю».
        # Правило 26.11 то же: назван уезд другой губернии → отсев. Пермская — по её уездам.
        if LINKMAP and terr_model and not gubs and not PERM_UEZD.search(tl):
            drop(t, r, f"в заголовке названа территория вне четырёх губерний: «{terr_model[:80]}» (прочитано моделью)",
                 "отсев: чужая территория (заголовок, модель)")
            continue
        m = frx.search(t["title"])
        if m and not gubs:
            g, sure = foreign[m.group(1)]
            if g == "?":
                drop(t, r, f"назван «{m.group(1)}» — губерния не установлена, нужна проверка", "отложено: «?» в списке заводов")
            else:
                drop(t, r, f"назван «{m.group(1)}» — {g} губерния (список заводов вне Пермской, 26.11)",
                     f"отсев: завод/округ {g} губернии")
            continue

        row = dict.fromkeys(b.COLUMNS + b.PROV_COLUMNS, "")
        row.update({"Автор внесения": "Агент", "Дата внесения": TODAY, "Статус приёмки": "кандидат",
                    "Язык": "Русский", "DC Type": b.dc_type(code), "Название источника": t["title"][:1900]})
        level = str(t.get("level") or "")
        if level in ("Губерния", "Уезд", "Волость", "Нас. пункт", "Дача"):
            row["Административный уровень"] = level
            row["Административный уровень: источник значения"] = "из заголовка"
        else:
            row["Административный уровень: источник значения"] = "не установлен"

        fond = str(r["fond"])
        delo = str(r.get("delo") or "")
        if re.fullmatch(r"[IІlО\d]+", delo) and re.search(r"\d", delo):  # машинописные I/l/О вместо 1/0
            delo = delo.translate(str.maketrans("IІlО", "1110"))
            r = {**r, "delo": delo}
        row["Фонд"], row["Опись"], row["Единица хранения"] = fond, str(r.get("opis") or ""), delo
        row["Описание"] = f"{r.get('fond_name') or ''} Крайние даты по описи: {r.get('dates') or '—'}."[:1900]
        page = str(r.get("page") or "")
        img = LINKMAP.get(page.split("/")[-1]) if LINKMAP else f"upload/images/lists_auto/{page}.jpg"
        row["Ссылка на онлайн-архив"] = (f"{b.GASO_BASE}/{img}#ф{fond}-о{r.get('opis')}-д{r.get('delo')}"
                                         if page and img else "")
        note = ["Ссылка ведёт на СКАН СТРАНИЦЫ ОПИСИ: портал ГАСО-Урал записей дел не публикует, дела не оцифрованы.",
                f"Опись распознана моделью по скану {RECOG} — заголовок сверять с образом."]
        row["Статус доступа"] = "Только метаданные"
        sh, size = b.sheets_and_size(r.get("sheets"))
        row["Листы / страницы"], row["Размер листа (мм)"] = sh, size
        if r.get("old_no"):
            note.append(f"Старый номер дела: {r['old_no']}.")
        if r.get("handwritten"):
            note.append("Часть значений в описи вписана ОТ РУКИ: " + ", ".join(map(str, r["handwritten"]))[:200] + ".")
        if r.get("title_expanded"):
            note.append("Заголовок развёрнут из конвенции «То же» предыдущей строки описи — проверить при сверке.")
        if r.get("year_fix"):
            note.append(f"Исправлена опечатка века в датах описи: {r['year_fix']}.")
        if r.get("note"):
            note.append(f"Примечание описи: {r['note']}.")

        lo, hi, ysrc = r.get("year_lo"), r.get("year_hi"), r.get("year_src")
        if not lo and dates_fixed:
            yy = [int(y) for y in YEARS.findall(dates_fixed)]
            if yy:
                lo, hi, ysrc = min(yy), max(yy), "из описи"
                if ditto:
                    note.append(f"Даты в описи даны знаком «то же» — взяты по строке выше: {dates_fixed}.")
                    stat["год: по строке выше («то же»)"] += 1
                else:
                    note.append(f"Даты описи с машинописными «I/О» вместо цифр прочитаны как: {dates_fixed}.")
                    stat["год: восстановлен из «I/О»"] += 1
        if lo and not (1600 <= int(lo) <= 1940) or hi and not (1600 <= int(hi) <= 1940) or r.get("year_suspect"):
            note.append(f"Год по описи сомнителен ({r.get('dates')}) — в поля года не писан, сверить с образом.")
            lo = hi = None
            ysrc = "нет"
            stat["год: сомнителен, не писан"] += 1
        if lo:
            row["Год создания (нижняя)"] = str(lo)
        if hi:
            row["Год создания (верхняя)"] = str(hi)
        row["Год: источник значения"] = b.YEAR_SRC.get(str(ysrc), "нет")
        if lo and int(lo) > 1917:
            row["Статус приёмки"] = "отклонено"
            note.append("Отклонено: дело позже 1917 г. — за границей отбора каталога.")
            stat["отклонено: позже 1917"] += 1

        if code.startswith("A") and r.get("scale"):
            row["Масштаб (знаменатель)"] = str(r["scale"])
            row["Оригинальный масштаб"] = str(r.get("scale_raw") or "")[:200]
            row["Масштаб: источник значения"] = b.SCALE_SRC.get(str(r.get("scale_src")), "не установлен")
        else:
            row["Масштаб: источник значения"] = "не установлен"
            if r.get("scale") and not code.startswith("A"):
                note.append("Масштаб в описи указан, но тип источника не картографический — в числовое поле не писан.")

        title_ok = bool(terr_model) and (b.title_terr_resolves(terr_model, stem_index) or bool(gubs))
        hints: list[str] = []
        if scope == "общая" and not title_ok:
            hints = ["Европейская Россия"]
            row["Территория: источник значения"] = "по правилу межгубернских"
            note.append("Охват шире одной губернии — территория «Европейская Россия» по правилу межгубернских карт.")
        elif title_ok:
            row["Территория: источник значения"] = "из заголовка"
        else:
            hints = PERM_HINT
            row["Территория: источник значения"] = "по фондообразователю"
            note.append("Территория определена ПО ФОНДООБРАЗОВАТЕЛЮ (Уральское горное правление/управление, "
                        "г. Екатеринбург Пермской губернии): в заголовке дела она не названа.")
            if [g for g in (r.get("gub") or []) if g != "Пермская"] and not gubs:
                note.append(f"Гейт нашёл в заголовке «{', '.join(r['gub'])}», но это не название губернии "
                            "(фамилия или прилагательное) — не учтено.")
                stat["снято ложное срабатывание гейта"] += 1

        if code == "A6" and CITY.search(t["title"]):
            row["Статус приёмки"] = "отклонено"
            note.append("Отклонено по правилу владельца «планы городов отклоняем» (не входит в серию).")
            stat["отклонено: план города"] += 1

        note.append(f"Тип и уровень размечены моделью {TODAY} одним проходом (код {code}).")
        row["Примечания"] = " ".join(note)[:1900]
        rows.append(row)
        rels.append({"url": row["Ссылка на онлайн-архив"], "relations": [
            {"property": "Архив хранения", "source_label": b.HOLDER["gaso"]},
            {"property": "Тип источника", "target_url": "https://www.notion.so/" + codes[code].replace("-", "")}],
            "territory_hints": hints})
        stat["вносим"] += 1
        stat[f"код {code}"] += 1
        stat[f"территория: {row['Территория: источник значения']}"] += 1

    seen: Counter = Counter()  # одинаковый шифр на одной странице описи (дело описано двумя строками) — разводим якорем
    for row, rel in zip(rows, rels):
        u = row["Ссылка на онлайн-архив"]
        seen[u] += 1
        if seen[u] > 1:
            row["Ссылка на онлайн-архив"] = rel["url"] = f"{u}-{seen[u]}"
            row["Примечания"] = (row["Примечания"] + f" В описи это дело описано несколькими строками (строка {seen[u]}).")[:1900]
    d = WORK / RUN
    d.mkdir(parents=True, exist_ok=True)
    with (d / "notion_import.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=b.COLUMNS + b.PROV_COLUMNS)
        w.writeheader()
        w.writerows(rows)
    (d / "export_review.json").write_text(json.dumps({"records": rels}, ensure_ascii=False, indent=1), encoding="utf-8")
    with (WORK / "dropped.jsonl").open("w", encoding="utf-8") as f:
        for x in dropped:
            f.write(json.dumps(x, ensure_ascii=False) + "\n")
    urls = Counter(r["Ссылка на онлайн-архив"] for r in rows)
    print(f"к внесению {len(rows)} → {d}\nотсев/отложено {len(dropped)} → {WORK / 'dropped.jsonl'}")
    print(f"дублей ссылки: {sum(v - 1 for v in urls.values() if v > 1)}; пустых ссылок: {urls.get('', 0)}")
    for k, v in sorted(stat.items(), key=lambda z: -z[1]):
        print(f"  {v:6d}  {k}")


if __name__ == "__main__":
    main()
