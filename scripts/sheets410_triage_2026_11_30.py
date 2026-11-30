"""Набор 4.10 «листы без территории в заголовке» (`package_B_sheets.jsonl`, 554) — разбор 30.11.2026.

Решение владельца 30.11.2026: «разбери набор листов без территории 554».
Набор 08.11: серия наша/частично, но губерния в заголовке не названа. Карточки добраны (поля в notion_fields).
Здесь — смысловой разбор моделью (как набор 4.11, `rgo411_triage_2026_11_30.py`), с четвёртым вердиктом:
  наша  — предмет документа — наша губерния (Калужская, Смоленская, Ярославская, Пермская);
  обзор — издание по всей империи / Европейской России с губернским разрезом (решение 21.11 → «Европейская Россия»);
  знаки — официальные условные знаки, образцы шрифтов, наставления и инструкции к составлению русских карт и
          межевых планов по 1941 г. (в каталоге таких 67 принятых — класс уже в скоупе);
  нет   — чужая территория, иностранное о других странах, после 1941 г., не источник.
Записи, которые уже есть в каталоге (по ссылке и идентификатору РГБ/НЭБ), в разбор не идут.

  python scripts/sheets410_triage_2026_11_30.py run
"""
import csv
import json
import re
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, r"D:\IG Dropbox\Andy PoohV\Project\Claude\scripts\lib")
from common import anthropic_client, fix_stdout, load_env  # noqa: E402
from ulov_snippet_triage_2026_11_30 import parse  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "output" / "package_2026-11-08" / "package_B_sheets.jsonl"
WORK = ROOT / "output" / "sheets410_2026-11-30"
TRI = WORK / "triaged.jsonl"
MODEL = "claude-sonnet-5-5"
PER = 20

SYSTEM = """Ты отбираешь исторические источники для каталога проекта ИГИС по четырём губерниям:
Калужской, Смоленской, Ярославской, Пермской (с уездами, городами, заводами). Граница — по 1941 г.
включительно (карты Генштаба РККА — до 1963 г.). В каталог идут КАРТЫ, СТАТИСТИКА (описания с цифрами,
переписи, писцовые и межевые книги, списки населённых мест) и УСЛОВНЫЕ ЗНАКИ / ИНСТРУКЦИИ к составлению карт.
Карточка библиотеки: название, описание, год, серия поиска (серия — метка поиска, не факт о записи).

Для каждой карточки реши verdict:
  "наша"  — предмет документа — наша губерния, её уезд, город, завод (лист серии, где по описанию видна наша
            территория, — тоже наша);
  "обзор" — карта/атлас/статистика по всей Российской империи / Европейской России / СССР с губернским
            (областным) разрезом, куда входят наши губернии; писцовые книги по нескольким губерниям, среди которых наша;
  "знаки" — официальные условные знаки, образцы шрифтов, наставления, инструкции к съёмке и составлению русских
            карт и межевых планов (по 1941 г.);
  "нет"   — чужая территория (другие губернии без наших, Кавказ, Сибирь, Туркестан, Дальний Восток, Польша,
            зарубежье), иностранные издания не о России, издания после 1941 г. (кроме карт РККА до 1963),
            исследования и учебники о карте, речи, публицистика, не источник.
Также: our — наша губерния (для "наша") или null; level — "Губерния" | "Уезд" | "Волость" | "Нас. пункт" |
"Дача" | "нет"; why — одна короткая фраза.
Ответ — только JSON: {"items":[{"key":..., "verdict":..., "our":..., "level":..., "why":...}]}"""


def norm(u: str) -> str:
    return re.sub(r"^https?://(www\.)?", "", (u or "").strip()).rstrip("/")


def catalog_keys() -> tuple[set, set]:
    csv.field_size_limit(10**9)
    urls, ids = set(), set()
    for x in csv.DictReader(open(ROOT / "output/notion_catalog_20261129_121559_merged.csv", encoding="utf-8-sig")):
        s = x.get("Ссылка на онлайн-архив", "")
        urls.update(norm(u) for u in re.findall(r"https?://\S+", s))
        ids.update(re.findall(r"rusneb\.ru/catalog/([0-9A-Za-z_]+)", s))
        ids.update("000199_000009_" + m for m in re.findall(r"record/01(\d{9})", s))
    return urls, ids


def run() -> None:
    WORK.mkdir(parents=True, exist_ok=True)
    urls, ids = catalog_keys()
    rs = []
    for r in map(json.loads, SRC.open(encoding="utf-8")):
        nid = re.findall(r"catalog/([0-9A-Za-z_]+)", r["url"])
        rid = ["000199_000009_" + m for m in re.findall(r"record/01(\d{9})", r["url"])]
        if norm(r["url"]) in urls or any(i in ids for i in nid + rid):
            continue
        rs.append(r)
    have = {json.loads(x)["key"] for x in TRI.open(encoding="utf-8")} if TRI.exists() else set()
    todo = [r for r in rs if r["key"] not in have]
    print(f"вне каталога {len(rs)}, к разбору {len(todo)}", flush=True)
    cl = anthropic_client()
    with TRI.open("a", encoding="utf-8", newline="\n") as f:
        for g in range(0, len(todo), PER):
            chunk = todo[g:g + PER]
            lines = []
            for r in chunk:
                nf = r["notion_fields"]
                lines.append(f"- key {r['key']} | название: {nf.get('Название источника', '')[:300]} | "
                             f"описание: {str(nf.get('Описание', ''))[:400]} | год: {nf.get('Год создания (нижняя)')} | "
                             f"серия поиска: {r['seriya'][:80]}")
            m = cl.messages.create(model=MODEL, max_tokens=8000, system=SYSTEM,
                                   messages=[{"role": "user", "content": "\n".join(lines) + "\nВерни JSON."}])
            d = {it["key"]: it for it in parse("".join(c.text for c in m.content if c.type == "text"))["items"]}
            for r in chunk:
                f.write(json.dumps({**r, "triage": d.get(r["key"], {"verdict": "нет ответа"})}, ensure_ascii=False) + "\n")
            f.flush()
            print(f"  {g + len(chunk)}/{len(todo)}", flush=True)
    rows = [json.loads(x) for x in TRI.open(encoding="utf-8")]
    print("вердикт:", Counter(r["triage"].get("verdict") for r in rows))


if __name__ == "__main__":
    fix_stdout()
    load_env()
    run()
