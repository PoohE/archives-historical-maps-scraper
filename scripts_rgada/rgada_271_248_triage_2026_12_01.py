"""РГАДА ф. 271 (Берг-коллегия) и ф. 248 (Сенат) — разбор дел моделью (реестр 2.26, 2.5; 01.12.2026).

Решение владельца 01.12: «ф. 271 и 248 — сразу» (без сметы на распознавание: база дел уже собрана с сайта
РГАДА, читаем заголовки). Ф. 271 — 2 789 дел (6 частей оп. 1): заголовок описывает СВЯЗКУ документов, карта
может прятаться внутри — поэтому разбираются все, не только 124 с картографическим словом. Ф. 248 — 360
уникальных документов, найденных поиском по «ландкарт/карта/план/чертёж».

Модель (Sonnet 5.5, Batch API) для каждого дела: verdict наша/обзор/нет, kind — что в деле (карта/план,
текстовый источник, только переписка о съёмке), our — губерния, level, why.

  python scripts_rgada/rgada_271_248_triage_2026_12_01.py submit | collect
"""
import argparse
import glob
import json
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, r"D:\IG Dropbox\Andy PoohV\Project\Claude\scripts\lib")
from common import anthropic_client, fix_stdout, load_env  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "output" / "rgada_poisk"
W = ROOT / "output" / "rgada_271_248_2026-12-01"
ITEMS, BATCH, OUT = W / "items.jsonl", W / "batches.json", W / "triaged.jsonl"
MODEL = "claude-sonnet-5-5"
PER = 20

SYSTEM = """Ты отбираешь архивные дела РГАДА для каталога исторических источников проекта ИГИС по четырём губерниям:
Пермской, Смоленской, Калужской, Ярославской (в границах XIX в.; для XVIII в. — их территории в тогдашних
губерниях и провинциях: Соликамская, Пермская, Вятская провинции Сибирской/Казанской губ. — только земли будущей
Пермской губ.; Смоленская губ.; Калуга, Ярославль, Переславль-Залесский, Углич, Ростов — в Московской губ.).
Заводы Урала: Екатеринбург, Невьянск, Нижний Тагил, Кушва, Полевской, Сысерть, Ирбит, Верхотурье, Кунгур, Пыскор,
Ягошиха (Пермь), Мотовилиха, Юговские, Чердынь, Соликамск, Усолье — Пермская губ.; Златоуст, Сатка, Кыштым,
Каслинский, Миасс, Белорецк, Оренбургские, Уфимские заводы — НЕ наши.
В каталог идут КАРТЫ, ПЛАНЫ, ЧЕРТЕЖИ местности (заводов, рудников, дач, лесов, рек, городов — кроме чертежей машин и
зданий), а также ТЕКСТОВЫЕ ИСТОЧНИКИ с географическим содержанием: описания, ведомости, табели заводов и рудников с
цифрами, переписные и межевые книги, экономические описания.

Для каждого дела:
  kind:  "карта" — в деле (по заголовку) есть карта, ландкарта, план, чертёж местности, профиль, геодезическое описание;
         "текст" — ведомость, описание, табель, перепись с цифрами по территории (без карты);
         "переписка" — только делопроизводство: жалование, командирование, указы, челобитные, следствия; карта лишь упомянута;
         "прочее" — чертежи машин/зданий, финансы, кадры, всё остальное;
  verdict: "наша" — kind карта или текст И территория наша;
           "обзор" — kind карта или текст по всей России / многим губерниям, куда входят наши (генеральная ландкарта,
                    ведомость всех заводов империи);
           "нет" — переписка/прочее, или чужая территория (Сибирь, Олонец, Нерчинск, Оренбург, Уфа, Казань без наших и т.п.);
  our:   губерния (Пермская/Смоленская/Калужская/Ярославская) или null; level — "Губерния"|"Уезд"|"Нас. пункт"|"Дача"|"нет";
  why:   одна короткая фраза.
Если связка содержит много документов и хотя бы один — карта/план по нашей территории, это "наша" (kind "карта").
Ответ — только JSON: {"items":[{"key":..., "kind":..., "verdict":..., "our":..., "level":..., "why":...}]}"""


def build_items() -> list[dict]:
    out = []
    for r in map(json.loads, (SRC / "dela_f271.jsonl").open(encoding="utf-8")):
        t = " ".join(x for x in (r.get("zagolovok"), r.get("dokument"), r.get("primechanie")) if x)
        out.append({"key": f"271|{r['opis']}|{r['nomer']}", "fond": "271", "opis": r["opis"], "delo": r["nomer"],
                    "dates": r.get("data"), "listov": r.get("listov"), "title": t})
    seen = set()
    for f in sorted(glob.glob(str(SRC / "dela_f248_*.jsonl"))):
        for r in map(json.loads, open(f, encoding="utf-8")):
            k = f"248|{r['opis']}|{r['nomer']}{r.get('litera') or ''}|{r.get('nomer_dok')}"
            if k in seen:
                continue
            seen.add(k)
            out.append({"key": k, "fond": "248", "opis": r["opis"], "delo": f"{r['nomer']}{r.get('litera') or ''}",
                        "doc": r.get("nomer_dok"), "sheets": r.get("listy"), "dates": r.get("data"),
                        "title": f"{r.get('zagolovok_dok') or ''} [в составе: {r.get('zagolovok') or ''}]"})
    return out


def submit() -> None:
    W.mkdir(parents=True, exist_ok=True)
    items = build_items()
    with ITEMS.open("w", encoding="utf-8") as f:
        for x in items:
            f.write(json.dumps(x, ensure_ascii=False) + "\n")
    reqs = []
    for g in range(0, len(items), PER):
        ch = items[g:g + PER]
        lst = "\n".join(f"- key {x['key']} | даты: {x.get('dates')} | {x['title'][:1500]}" for x in ch)
        reqs.append({"custom_id": f"g{g}", "params": {"model": MODEL, "max_tokens": 6000, "system": SYSTEM,
                     "messages": [{"role": "user", "content": lst + "\nВерни JSON (кавычки внутри строк экранируй)."}]}})
    b = anthropic_client().messages.batches.create(requests=reqs)
    BATCH.write_text(json.dumps([{"id": b.id, "n": len(reqs)}]), encoding="utf-8")
    print(f"дел {len(items)} (ф. 271: {sum(x['fond'] == '271' for x in items)}, ф. 248: {sum(x['fond'] == '248' for x in items)});"
          f" запросов {len(reqs)} → пакет {b.id}")


def parse(txt: str) -> dict:
    txt = txt.strip().removeprefix("```json").removeprefix("```").removesuffix("```").strip()
    return json.loads(txt[txt.find("{"):txt.rfind("}") + 1])


def collect() -> None:
    cl = anthropic_client()
    items = {x["key"]: x for x in map(json.loads, ITEMS.open(encoding="utf-8"))}
    got: dict[str, dict] = {}
    for b in json.loads(BATCH.read_text(encoding="utf-8")):
        st = cl.messages.batches.retrieve(b["id"]).processing_status
        if st != "ended":
            print("пакет ещё в работе:", st)
            return
        for res in cl.messages.batches.results(b["id"]):
            if res.result.type != "succeeded":
                continue
            try:
                d = parse("".join(c.text for c in res.result.message.content if c.type == "text"))
            except json.JSONDecodeError:
                continue
            for it in d.get("items", []):
                got[str(it.get("key"))] = it
    with OUT.open("w", encoding="utf-8") as f:
        for k, x in items.items():
            f.write(json.dumps({**x, "triage": got.get(k, {"verdict": "нет ответа"})}, ensure_ascii=False) + "\n")
    rows = [json.loads(x) for x in OUT.open(encoding="utf-8")]
    for fond in ("271", "248"):
        rr = [r for r in rows if r["fond"] == fond]
        print(f"ф. {fond}: {len(rr)}; вердикт {dict(Counter(r['triage'].get('verdict') for r in rr))}; "
              f"вид {dict(Counter(r['triage'].get('kind') for r in rr))}")
    print("→", OUT)


if __name__ == "__main__":
    fix_stdout()
    load_env()
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["submit", "collect"])
    {"submit": submit, "collect": collect}[ap.parse_args().cmd]()
