"""Остаток улова 16–20.11 «территория не названа»: карточки, где наша губерния названа в СНИППЕТЕ (30.11.2026).

Решение владельца 30.11.2026: «да, проверь 250 и внеси» — из 6 734 записей «нет территории»
(`output/gate_ulov_2026-11-21.jsonl`) вносятся только те, где наша губерния — предмет документа.
Территориальный гейт по «заголовок + сниппет» даёт 292 срабатывания, но много ложных: фамилии
(«Ем. Ярославский», «Кутузов-Смоленский»), место издания («Пермь :»), название описи коллекции
(«Опись № 4. Смоленская – Ярославская губернии»). Поэтому решает модель по смыслу.

Вопрос модели на каждую карточку: (1) наша ли губерния (Калужская, Смоленская, Ярославская,
Пермская) — территория, которую ОПИСЫВАЕТ документ; (2) класс — карта / статистика / прочее
(вносим карты и статистику, правило 11.11); (3) административный уровень; (4) годы содержания.

  python scripts/ulov_snippet_triage_2026_11_30.py run      # → output/upload_2026-11-30-ulov/triaged.jsonl
  python scripts/ulov_snippet_triage_2026_11_30.py package  # → paket_k_zalivke.jsonl (только «вносить»)
"""
import argparse
import json
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, r"D:\IG Dropbox\Andy PoohV\Project\Claude\scripts\lib")
from common import anthropic_client, fix_stdout, load_env  # noqa: E402
import territory_gate as tg  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "output" / "gate_ulov_2026-11-21.jsonl"
WORK = ROOT / "output" / "upload_2026-11-30-ulov"
TRI = WORK / "triaged.jsonl"
PAK = WORK / "paket_k_zalivke.jsonl"
MODEL = "claude-sonnet-5-5"
PER = 20
#: ручной просмотр 71 «вносить» 30.11: ложные — о Москве (Титов, «московские раскольники») и общий атлас 1812 г.
MANUAL_NO = ("Дневные дозорные записи о московских раскольниках", "История нашествия императора Наполеона")

SYSTEM = """Ты отбираешь исторические источники для каталога проекта ИГИС по четырём губерниям:
Калужской, Смоленской, Ярославской, Пермской (включая их уезды, города, заводы, дачи; Пермская
губерния — и Екатеринбург, Чердынь, Соликамск и т. д.). Граница по времени — по 1941 г. включительно.
В каталог идут КАРТЫ (планы, атласы, листы съёмок, межевые планы) и СТАТИСТИКА (списки населённых
мест, переписи, памятные книжки, обзоры губерний, оценочно-статистические и земские сборники,
сметы и отчёты с цифрами по территории). Не идут: художественная, мемуарная, биографическая
литература, исследования XXI в., периодика без статистики, иконы, портреты, архитектурные чертежи
отдельных зданий без территории, книги о людях.

Для каждой карточки реши:
  our: какая наша губерния — ПРЕДМЕТ документа (не фамилия автора/редактора, не место издания,
       не название описи коллекции, где документ лежит, не упоминание мимоходом). Если ни одна — null;
  cls: "карта" | "статистика" | "прочее";
  level: охват самого документа — "Губерния" | "Уезд" | "Волость" | "Нас. пункт" | "Дача" | "нет";
  y_lo, y_hi: годы СОДЕРЖАНИЯ (сведений), если видны; иначе null;
  verdict: "вносить" (our не null, cls карта/статистика, сведения не позже 1941) или "нет";
  why: одна короткая фраза.
Ответ — только JSON: {"items":[{"key":..., "our":..., "cls":..., "level":..., "y_lo":..., "y_hi":..., "verdict":..., "why":...}]}"""


def pick() -> list[dict]:
    out = []
    for x in map(json.loads, SRC.open(encoding="utf-8")):
        if x["terr_verdict"] != "нет":
            continue
        v, _ = tg.classify(f"{x.get('zagolovok_polnyi') or ''} {x.get('snippet') or ''}")
        if v == "наша":
            out.append(x)
    return out


def parse(t: str) -> dict:
    t = t.strip().removeprefix("```json").removeprefix("```").removesuffix("```").strip()
    try:
        return json.loads(t)
    except json.JSONDecodeError:
        return json.loads(t[t.find("{"):t.rfind("}") + 1])


def run() -> None:
    WORK.mkdir(parents=True, exist_ok=True)
    rs = pick()
    have = {json.loads(x)["key"] for x in TRI.open(encoding="utf-8")} if TRI.exists() else set()
    todo = [r for r in rs if r["key"] not in have]
    print(f"отобрано гейтом {len(rs)}, к разбору {len(todo)}", flush=True)
    cl = anthropic_client()
    with TRI.open("a", encoding="utf-8", newline="\n") as f:
        for g in range(0, len(todo), PER):
            chunk = todo[g:g + PER]
            lst = "\n".join(f"- key {r['key']} | заголовок: {(r.get('zagolovok_polnyi') or r['zagolovok'])[:400]} | "
                            f"описание: {(r.get('snippet') or '')[:500]}" for r in chunk)
            m = cl.messages.create(model=MODEL, max_tokens=8000, system=SYSTEM,
                                   messages=[{"role": "user", "content": lst + "\nВерни JSON."}])
            d = {it["key"]: it for it in parse("".join(c.text for c in m.content if c.type == "text"))["items"]}
            for r in chunk:
                f.write(json.dumps({**r, "triage": d.get(r["key"], {"verdict": "нет ответа"})}, ensure_ascii=False) + "\n")
            f.flush()
            print(f"  {g + len(chunk)}/{len(todo)}", flush=True)
    rows = [json.loads(x) for x in TRI.open(encoding="utf-8")]
    print("вердикт:", Counter(r["triage"].get("verdict") for r in rows))
    print("класс у «вносить»:", Counter(r["triage"].get("cls") for r in rows if r["triage"].get("verdict") == "вносить"))
    print("губерния у «вносить»:", Counter(r["triage"].get("our") for r in rows if r["triage"].get("verdict") == "вносить"))


def package() -> None:
    n = 0
    with PAK.open("w", encoding="utf-8", newline="\n") as f:
        for r in map(json.loads, TRI.open(encoding="utf-8")):
            t = r.pop("triage")
            ttl = r.get("zagolovok_polnyi") or r.get("zagolovok") or ""
            if t.get("verdict") != "вносить" or any(m in ttl for m in MANUAL_NO):
                continue
            our = t["our"] if str(t["our"]).endswith("губерния") else f"{t['our']} губерния"
            lo, hi = t.get("y_lo"), t.get("y_hi") or t.get("y_lo")
            r.update({"terr_verdict": "наша (по описанию карточки)", "class": t["cls"],
                      "level": t.get("level") or "нет", "terr_class": our,
                      "год_нижний": lo, "год_верхний": hi, "год_источник": "по описанию карточки (модель)" if lo else "",
                      "triage_why": t.get("why", ""),
                      "terr_src": "по описанию карточки (гейт + модель)",
                      "note": f"Улов добора 16–20.11.2026; территория названа в описании карточки, отбор 30.11.2026 "
                              f"(гейт по описанию + модель + просмотр); класс «{t['cls']}»"})
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
            n += 1
    print(f"в пакет: {n} → {PAK}")


if __name__ == "__main__":
    fix_stdout()
    load_env()
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["run", "package"])
    {"run": run, "package": package}[ap.parse_args().cmd]()
