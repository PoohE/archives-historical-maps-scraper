"""Набор 4.15 «РГИА ф. 379/387/515» (270, прогон `rgia_funds_379_387_515.py`) — разбор 30.11.2026.

Решение владельца 30.11.2026: «разбери РГИА 270». Правило отбора 11.11: вносим картографические и статистические
источники, прочее делопроизводство — отсев; реестр: «вслепую не вносить — дела указывают на планы и часто содержат
их приложениями». Карточки уже есть (название дела, шифр, годы) — новых запросов к fgurgia.ru не делаем (решение
по robots РГИА, вариант 2 — провенанс).
Модель по ПОЛНОМУ названию дела решает класс: карта (план, карта, атлас — в названии или явно приложены),
статистика (ведомости, данные лесничих для отчётов, ревизские сказки, описи и оценки имений с цифрами,
таксационные описания) или делопроизводство; и территорию — наша губерния / нет.

  python scripts/rgia415_triage_2026_11_30.py run     # → output/rgia415_2026-11-30/triaged.jsonl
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
from sheets410_triage_2026_11_30 import norm  # noqa: E402
from ulov_snippet_triage_2026_11_30 import parse  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "output" / "rgia_funds_379_387_515" / "fund_379_387_515.jsonl"
WORK = ROOT / "output" / "rgia415_2026-11-30"
TRI = WORK / "triaged.jsonl"
MODEL = "claude-sonnet-5-5"

SYSTEM = """Ты отбираешь архивные дела РГИА для каталога исторических источников проекта ИГИС по четырём губерниям:
Калужской, Смоленской, Ярославской, Пермской. Правило: вносятся КАРТОГРАФИЧЕСКИЕ и СТАТИСТИЧЕСКИЕ источники,
прочее делопроизводство — нет.
Для каждого дела по его полному названию реши:
  cls: "карта"  — в деле план, карта, атлас (названы в заголовке: «план», «карта», «с планами», «межевание дачи…»);
       "статистика" — ведомости, сведения и данные лесничих для отчётов, ревизские сказки, описи и оценки
                      имений и дач с цифрами, таксационные/лесоустроительные описания, списки лесничеств с площадями;
       "дело" — переписка, предписания, о продаже, о назначении, об осмотре и ревизии (без ведомостей), прошения;
  our: наша губерния, которой касается дело (если несколько губерний и среди них наша — она), иначе null;
  level: "Губерния" | "Уезд" | "Волость" | "Дача" | "Нас. пункт" | "нет";
  why: одна короткая фраза.
Ответ — только JSON: {"items":[{"key":..., "cls":..., "our":..., "level":..., "why":...}]}"""


def run() -> None:
    WORK.mkdir(parents=True, exist_ok=True)
    csv.field_size_limit(10**9)
    urls, fod = set(), set()
    for x in csv.DictReader(open(ROOT / "output/notion_catalog_20261129_121559_merged.csv", encoding="utf-8-sig")):
        urls.update(norm(u) for u in re.findall(r"https?://\S+", x.get("Ссылка на онлайн-архив", "")))
        if "РГИА" in x["Архив хранения"] or "исторический архив" in x["Архив хранения"]:
            fod.add((x.get("Фонд", "").strip(), x.get("Опись", "").strip(), x.get("Единица хранения", "").strip()))
    rs, seen = [], set()
    for r in map(json.loads, SRC.open(encoding="utf-8")):
        m = re.match(r"Ф\.\s*(\S+)\s+Оп\.\s*(\S+)\s+Д\.\s*(\S+)", r["fund_code"])
        if norm(r["url"]) in urls or (m and m.groups() in fod) or r["url"] in seen:
            continue
        seen.add(r["url"])
        rs.append({**r, "key": r["url"].rsplit("/", 1)[-1]})
    print(f"вне каталога {len(rs)}", flush=True)
    cl = anthropic_client()
    with TRI.open("w", encoding="utf-8", newline="\n") as f:
        for g in range(0, len(rs), 25):
            chunk = rs[g:g + 25]
            lst = "\n".join(f"- key {r['key']} | {r['fund_code']} | {r['year_from']}–{r['year_to']} | {r['title'][:600]}" for r in chunk)
            m = cl.messages.create(model=MODEL, max_tokens=8000, system=SYSTEM,
                                   messages=[{"role": "user", "content": lst + "\nВерни JSON."}])
            d = {str(it["key"]): it for it in parse("".join(c.text for c in m.content if c.type == "text"))["items"]}
            for r in chunk:
                f.write(json.dumps({**r, "triage": d.get(r["key"], {"cls": "нет ответа"})}, ensure_ascii=False) + "\n")
            print(f"  {g + len(chunk)}/{len(rs)}", flush=True)
    rows = [json.loads(x) for x in TRI.open(encoding="utf-8")]
    print("класс:", Counter(r["triage"].get("cls") for r in rows))
    print("наша:", Counter((r["triage"].get("cls"), bool(r["triage"].get("our"))) for r in rows))


if __name__ == "__main__":
    fix_stdout()
    load_env()
    run()
