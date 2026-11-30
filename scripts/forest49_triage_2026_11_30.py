"""Набор 4.9 «Лес, новые из прогона 09.11» (157) — разбор 30.11.2026.

Решение владельца 30.11.2026: «разбери набор леса 157».
Вход — `output/forest_package/package_forest.jsonl`, записи src=«сетевой прогон»: только заголовок из выдачи
(часто обрезан «...») и ссылка. Среди них не только карточки, но и разделы сайтов, страницы поиска,
путеводители по фондам, справочные службы — их отсекает модель (вердикт «не запись»).
Вне каталога по ссылке и id РГБ/НЭБ; дальше модель: наша / обзор / нет / не запись.
Отобранным полные названия добираются карточкой (`harvest_cards.py`), затем просмотр и пакет.

  python scripts/forest49_triage_2026_11_30.py run      # → output/forest49_2026-11-30/triaged.jsonl
  python scripts/forest49_triage_2026_11_30.py queue    # → queue.jsonl отобранных для harvest_cards.py
"""
import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, r"D:\IG Dropbox\Andy PoohV\Project\Claude\scripts\lib")
from common import anthropic_client, fix_stdout, load_env  # noqa: E402
from sheets410_triage_2026_11_30 import catalog_keys, norm  # noqa: E402
from ulov_snippet_triage_2026_11_30 import parse  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "output" / "forest_package" / "package_forest.jsonl"
WORK = ROOT / "output" / "forest49_2026-11-30"
TRI, QUEUE = WORK / "triaged.jsonl", WORK / "queue.jsonl"
MODEL = "claude-sonnet-5-5"
HOLDER = {"search.rsl.ru": "РГБ", "rusneb.ru": "НЭБ", "kp.rusneb.ru": "КП", "prlib.ru": "ПрБ", "elib.shpl.ru": "ГПИБ",
          "elib.rgo.ru": "РГО", "vivaldi.nlr.ru": "РНБ-В"}

SYSTEM = """Ты отбираешь исторические источники для каталога проекта ИГИС по четырём губерниям: Калужской,
Смоленской, Ярославской, Пермской. Граница — по 1941 г. включительно. В каталог идут КАРТЫ (в т. ч. планы лесных
дач, лесоустроительные карты) и СТАТИСТИКА (описания лесов и лесничеств с цифрами, таксы, ведомости лесных дач,
оценочно-статистические описания). Дана находка поиска: заголовок из выдачи (может быть обрезан) и ссылка.

verdict:
  "не запись" — ссылка не на карточку одного издания/дела: раздел сайта, страница поиска, путеводитель по фонду,
                справочная служба, новость, оглавление, список обновлений;
  "наша"  — карточка источника по нашей губернии (её уезду, даче, заводу, лесничеству), по 1941 г.;
  "обзор" — источник по всей России / нескольким губерниям, куда входит наша;
  "нет"   — чужая территория, издание после 1941 г. (современные книги о лесах, учебники, ООПТ, экология),
            законодательство и инструкции без территории, биографии, не карта и не статистика.
our — губерния для "наша" или null; why — одна короткая фраза.
Ответ — только JSON: {"items":[{"key":..., "verdict":..., "our":..., "why":...}]}"""


def run() -> None:
    WORK.mkdir(parents=True, exist_ok=True)
    urls, ids = catalog_keys()
    rs = []
    for i, x in enumerate(map(json.loads, SRC.open(encoding="utf-8"))):
        if x["src"] != "сетевой прогон":
            continue
        u = x["url"]
        nid = re.findall(r"catalog/([0-9A-Za-z_]+?)(?:_\d+)?/?$", u)
        rid = ["000199_000009_" + m for m in re.findall(r"record/01(\d{9})", u)]
        if norm(u) in urls or any(n in ids for n in nid + rid):
            continue
        rs.append({**x, "key": f"f{i}"})
    print(f"вне каталога {len(rs)}", flush=True)
    cl = anthropic_client()
    with TRI.open("w", encoding="utf-8", newline="\n") as f:
        for g in range(0, len(rs), 25):
            chunk = rs[g:g + 25]
            lst = "\n".join(f"- key {r['key']} | {r['title'][:200]} | {r['url'][:160]}" for r in chunk)
            m = cl.messages.create(model=MODEL, max_tokens=8000, system=SYSTEM,
                                   messages=[{"role": "user", "content": lst + "\nВерни JSON."}])
            d = {it["key"]: it for it in parse("".join(c.text for c in m.content if c.type == "text"))["items"]}
            for r in chunk:
                f.write(json.dumps({**r, "triage": d.get(r["key"], {"verdict": "нет ответа"})}, ensure_ascii=False) + "\n")
    rows = [json.loads(x) for x in TRI.open(encoding="utf-8")]
    print("вердикт:", Counter(r["triage"].get("verdict") for r in rows))


def queue() -> None:
    n = 0
    with QUEUE.open("w", encoding="utf-8", newline="\n") as f:
        for r in map(json.loads, TRI.open(encoding="utf-8")):
            if r["triage"].get("verdict") not in ("наша", "обзор"):
                continue
            host = re.sub(r"^https?://(www\.)?", "", r["url"]).split("/")[0]
            f.write(json.dumps({"key": r["key"], "holder": HOLDER.get(host, host), "url": r["url"], "seriya": "",
                                "zagolovok": r["title"], "snippet": "", "istochnik": "набор 4.9 (лесной прогон 09.11)"},
                               ensure_ascii=False) + "\n")
            n += 1
    print(f"в очередь добора: {n} → {QUEUE}")


if __name__ == "__main__":
    fix_stdout()
    load_env()
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["run", "queue"])
    {"run": run, "queue": queue}[ap.parse_args().cmd]()
