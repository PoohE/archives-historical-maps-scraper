"""Набор 4.11 «карточка не добрана, ждало подъёма РГО» (974) — разбор 30.11.2026.

Решение владельца 30.11.2026: «разбери набор РГО 974».
Что выяснилось: из 974 239 уже в каталоге; 115 — серии чужих территорий (Кавказ, Омский округ);
остальные карточки ДОБРАНЫ ещё 09–13.11 (`output/work_2026-11-08/rgo_package.jsonl`, `neb_package.jsonl`)
и классифицированы 11.11 (`output/upload_2026-11-11/classified.jsonl`), но не внесены: территория в
заголовке не названа. Здесь — смысловой разбор карт и статистики без «чужой» территории:
  наша  — предмет документа — наша губерния (Калужская, Смоленская, Ярославская, Пермская);
  обзор — издание по всей империи / Европейской России с губернским разрезом, куда входят наши губернии
          (решение владельца 21.11: вносим с территорией «Европейская Россия»);
  нет   — чужая территория, иностранное, современное (после 1941), учебное, не источник.
Вход: output/rgo411_2026-11-30/merged.json (сводка набора с классом 11.11 и вердиктом гейта).

  python scripts/rgo411_triage_2026_11_30.py run
"""
import json
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, r"D:\IG Dropbox\Andy PoohV\Project\Claude\scripts\lib")
from common import anthropic_client, fix_stdout, load_env  # noqa: E402
from ulov_snippet_triage_2026_11_30 import parse  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / "output" / "rgo411_2026-11-30"
SRC, TRI = WORK / "merged.json", WORK / "triaged.jsonl"
MODEL = "claude-sonnet-5-5"
PER = 20

SYSTEM = """Ты отбираешь исторические источники для каталога проекта ИГИС по четырём губерниям:
Калужской, Смоленской, Ярославской, Пермской (с уездами, городами, заводами). Граница — по 1941 г.
включительно. В каталог идут КАРТЫ и СТАТИСТИКА (описания с цифрами, переписи, писцовые и межевые книги,
списки населённых мест). Карточка из библиотеки (РГО или НЭБ): название, описание, год.

Для каждой карточки реши verdict:
  "наша"  — предмет документа — наша губерния, её уезд, город или завод;
  "обзор" — карта/атлас/статистика по всей Российской империи или Европейской России с губернским
            разрезом, куда входят наши губернии (генеральные атласы империи, атлас 1745, «Российский атлас
            из 43 карт», погубернские сводки, писцовые книги по нескольким губерниям, если среди них наша);
  "нет"   — чужая территория (другие губернии без наших, Кавказ, Сибирь, Дальний Восток, Царство Польское,
            зарубежье), иностранные издания о других странах, издания после 1941 г., учебные пособия,
            справочники об условных знаках, не источник.
Также: our — какая наша губерния (для "наша") или null; level — "Губерния" | "Уезд" | "Волость" | "Нас. пункт" |
"Дача" | "нет"; why — одна короткая фраза.
Ответ — только JSON: {"items":[{"key":..., "verdict":..., "our":..., "level":..., "why":...}]}"""


def run() -> None:
    rs = [x for x in json.load(SRC.open(encoding="utf-8"))
          if x["class"] in ("карта", "статистика") and x["gate_t"] != "чужая"]
    have = {json.loads(x)["key"] for x in TRI.open(encoding="utf-8")} if TRI.exists() else set()
    todo = [r for r in rs if r["key"] not in have]
    print(f"к разбору {len(todo)} из {len(rs)}", flush=True)
    cl = anthropic_client()
    with TRI.open("a", encoding="utf-8", newline="\n") as f:
        for g in range(0, len(todo), PER):
            chunk = todo[g:g + PER]
            lst = "\n".join(f"- key {r['key']} | {r['pack']} | название: {(r.get('title') or '')[:300]} | "
                            f"описание: {str(r.get('description') or r.get('series') or '')[:400]} | год: {r.get('year_lo')}"
                            for r in chunk)
            m = cl.messages.create(model=MODEL, max_tokens=8000, system=SYSTEM,
                                   messages=[{"role": "user", "content": lst + "\nВерни JSON."}])
            d = {it["key"]: it for it in parse("".join(c.text for c in m.content if c.type == "text"))["items"]}
            for r in chunk:
                f.write(json.dumps({**r, "triage": d.get(r["key"], {"verdict": "нет ответа"})}, ensure_ascii=False) + "\n")
            f.flush()
    rows = [json.loads(x) for x in TRI.open(encoding="utf-8")]
    print("вердикт:", Counter(r["triage"].get("verdict") for r in rows))


if __name__ == "__main__":
    fix_stdout()
    load_env()
    run()
