"""РГВИА (сбор УИАД 04.10): разбор картографических дел моделью — наша / обзор / нет (реестр 1.7, 2.27; 01.12.2026).

Решение владельца 01.12: разбирать ≈28 тыс. картографических дел, кроме ф. 349 (чертежи крепостей и зданий) и
карт мира (ф. 425, 426, 427) — они в очередь. Прежний отбор (октябрь) брал территорию по названию губернии в
заголовке и не ловил обзорные карты (Европейская Россия, военные округа, дороги нескольких губерний) и уездные
карты без названия губернии. Дела, уже внесённые в каталог (по ссылке), не отправляются.

  python scripts_rosarchive/rgvia_maps_triage_2026_12_01.py submit | collect
"""
import argparse
import csv
import json
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, r"D:\IG Dropbox\Andy PoohV\Project\Claude\scripts\lib")
from common import anthropic_client, fix_stdout, load_env  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "output" / "uiad_rgvia_maps_20261004" / "records_retagged.jsonl"
W = ROOT / "output" / "rgvia_triage_2026-12-01"
ITEMS, BATCH, OUT = W / "items.jsonl", W / "batches.json", W / "triaged.jsonl"
CUR = Path(r"D:\Dropbox\Project\Pooh\19 Каталогизация исторических источников России"
           r"\Представленность исторических картографических источников\данные\текущий.csv")
SKIP_FUNDS = {"349", "425", "426", "427"}
MODEL = "claude-sonnet-5-5"
PER = 40

SYSTEM = """Ты отбираешь дела Российского государственного военно-исторического архива (РГВИА) для каталога
исторических источников проекта ИГИС по четырём губерниям: Калужской, Смоленской, Ярославской, Пермской
(с их уездами, городами, заводами, реками). Граница — по 1941 г. включительно.
В каталог идут КАРТЫ, ПЛАНЫ, АТЛАСЫ, СЪЁМКИ местности (губернии, уезда, города, селения, дачи, дорог, рек) и
ТЕКСТОВЫЕ источники о территории (военно-статистические и топографические описания, описания путей, ведомости
с цифрами). НЕ идут: чертежи зданий, укреплений, машин; планы сражений и театров войн за пределами наших губерний;
делопроизводство (награды, кадры, переписка без карты).
Уезды и города: Калужская — Калуга, Боровск, Козельск, Лихвин, Малоярославец, Медынь, Мещовск, Мосальск, Перемышль,
Таруса, Жиздра, Сухиничи; Смоленская — Смоленск, Вязьма, Гжатск, Дорогобуж, Духовщина, Ельня, Поречье, Рославль,
Сычёвка, Юхнов, Белый, Красный; Ярославская — Ярославль, Ростов (Великий, НЕ Ростов-на-Дону), Рыбинск, Углич, Молога,
Мышкин, Данилов, Любим, Пошехонье, Романов-Борисоглебск; Пермская — Пермь, Екатеринбург, Ирбит, Камышлов,
Красноуфимск, Кунгур, Оса, Оханск, Соликамск, Чердынь, Шадринск, Верхотурье. Отечественная война 1812 г. на
территории Смоленской и Калужской губ. (Смоленск, Бородино — Московская!, Малоярославец, Тарутино — Калужская) — наша.
verdict:
  "наша"  — предмет — наша губерния, её уезд, город, селение, местность;
  "обзор" — карта/описание всей России, Европейской России, военного округа или группы губерний, куда входят наши
            (генеральные карты России, карты путей сообщения Европейской России, военно-статистические обозрения
            империи, серии листов, покрывающие наши губернии);
  "нет"   — всё прочее (чужая территория, зарубежье, чертежи построек, делопроизводство).
our — губерния для "наша" или null; level — "Губерния"|"Уезд"|"Нас. пункт"|"Дача"|"нет"; kind — "карта"|"текст"; why — коротко.
Ответ — только JSON: {"items":[{"key":..., "verdict":..., "our":..., "level":..., "kind":..., "why":...}]}"""


def catalog_urls() -> set[str]:
    csv.field_size_limit(10**9)
    return {r["Ссылка на онлайн-архив"].rstrip("/") for r in csv.DictReader(CUR.open(encoding="utf-8-sig"))
            if "РГВИА" in r.get("Архив [авто]", "")}


def submit() -> None:
    W.mkdir(parents=True, exist_ok=True)
    have = catalog_urls()
    items = []
    for r in map(json.loads, SRC.open(encoding="utf-8")):
        if r["is_map"] != "true" or r["fund"] in SKIP_FUNDS or r["url"].rstrip("/") in have:
            continue
        items.append({"key": f"k{len(items)}", **r})
    with ITEMS.open("w", encoding="utf-8") as f:
        for x in items:
            f.write(json.dumps(x, ensure_ascii=False) + "\n")
    reqs = []
    for g in range(0, len(items), PER):
        ch = items[g:g + PER]
        lst = "\n".join(f"- key {x['key']} | ф. {x['fund']} {x['fund_title'][-60:]} | {x['title'][:500]}" for x in ch)
        reqs.append({"custom_id": f"g{g}", "params": {"model": MODEL, "max_tokens": 8000, "system": SYSTEM,
                     "messages": [{"role": "user", "content": lst + "\nВерни JSON."}]}})
    cl = anthropic_client()
    ids = []
    for g in range(0, len(reqs), 2000):
        b = cl.messages.batches.create(requests=reqs[g:g + 2000])
        ids.append({"id": b.id, "n": len(reqs[g:g + 2000])})
    BATCH.write_text(json.dumps(ids), encoding="utf-8")
    print(f"дел {len(items)} (в каталоге уже {len(have)} — не отправлены); запросов {len(reqs)}; пакеты {[i['id'] for i in ids]}")


def collect() -> None:
    cl = anthropic_client()
    got: dict[str, dict] = {}
    for b in json.loads(BATCH.read_text(encoding="utf-8")):
        st = cl.messages.batches.retrieve(b["id"]).processing_status
        if st != "ended":
            print("пакет ещё в работе:", b["id"], st)
            return
        for res in cl.messages.batches.results(b["id"]):
            if res.result.type != "succeeded":
                continue
            txt = "".join(c.text for c in res.result.message.content if c.type == "text").strip()
            txt = txt.removeprefix("```json").removeprefix("```").removesuffix("```")
            try:
                for it in json.loads(txt[txt.find("{"):txt.rfind("}") + 1]).get("items", []):
                    got[str(it.get("key"))] = it
            except json.JSONDecodeError:
                continue
    rows = []
    with OUT.open("w", encoding="utf-8") as f:
        for x in map(json.loads, ITEMS.open(encoding="utf-8")):
            x["triage"] = got.get(x["key"], {"verdict": "нет ответа"})
            rows.append(x)
            f.write(json.dumps(x, ensure_ascii=False) + "\n")
    print("вердикт:", Counter(r["triage"].get("verdict") for r in rows))
    print("наша по губерниям:", Counter(r["triage"].get("our") for r in rows if r["triage"].get("verdict") == "наша"))
    print("по фондам (наша+обзор):", Counter(r["fund"] for r in rows if r["triage"].get("verdict") in ("наша", "обзор")).most_common(12))


if __name__ == "__main__":
    fix_stdout()
    load_env()
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["submit", "collect"])
    {"submit": submit, "collect": collect}[ap.parse_args().cmd]()
