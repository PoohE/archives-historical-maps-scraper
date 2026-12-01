"""Разметка дел ГАСО-Урал ф. 59, 24, 55 ОДНИМ проходом (решение владельца 26.11.2026: удешевить до ~$40).

Вместо двух проходов classify_for_upload.py (класс+уровень, затем тип) — один запрос даёт
класс, уровень, территорию из заголовка и код типа, без поля «почему». Правила и типология —
те же, что при заливке 11.11 (импортируются из classify_for_upload.py, не переписываются).

  python gaso_ural_classify_2026_11_26.py pilot        # эталон 30 (класс/уровень) + сверка типа с разметкой 11.11
  python gaso_ural_classify_2026_11_26.py estimate     # смета на 25 реальных делах
  python gaso_ural_classify_2026_11_26.py submit       # пакетно, потоком; учёт отправленного в sent.jsonl
  python gaso_ural_classify_2026_11_26.py collect      # → typed.jsonl в формате адаптера (class, level, terr, code)
"""
import argparse
import json
import random
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, r"D:\IG Dropbox\Andy PoohV\Project\Claude\scripts\lib")
import classify_for_upload as c  # noqa: E402

from common import anthropic_client, fix_stdout, load_env  # noqa: E402

MODEL = "claude-sonnet-5-5"
PER_REQ = 25
OUT = Path(__file__).resolve().parents[1] / "output"
WORK = OUT / "upload_2026-11-26_gaso"
SRC = OUT / "gaso_ural" / "package_59_24_55.jsonl"
SENT = WORK / "sent.jsonl"
BATCH = WORK / "batches.json"
RESULT = WORK / "typed.jsonl"
PACK = "gaso2611"

SYSTEM = c.SYSTEM.split("Отвечай ТОЛЬКО")[0] + """4. code — тип по типологии каталога, РОВНО ОДИН код или "нет":
""" + c.SYSTEM2.split("Типы каталога:")[1].split("Отвечай ТОЛЬКО")[0] + """
Отвечай ТОЛЬКО массивом JSON, без пояснений и markdown-обёртки, по объекту на каждый
входной заголовок, в том же порядке; поле terr — пустая строка, если территории в заголовке нет:
[{"i": <номер>, "class": "...", "level": "...", "terr": "...", "code": "A3"|...|"нет"}]
"""


def body(items: list[tuple[int, str, str]]) -> str:
    return "\n".join(f"{i}. ЗАГОЛОВОК: {t}" + (f"\n   ФОНД/СЕРИЯ: {x[:120]}" if x else "") for i, t, x in items)


def ask(cl, items):
    m = cl.messages.create(model=MODEL, max_tokens=8000, system=SYSTEM,
                           messages=[{"role": "user", "content": body(items)}])
    return json.loads(c.strip_fence(c.answer_text(m))), m.usage


def rows() -> list[dict]:
    return [json.loads(x) for x in SRC.open(encoding="utf-8") if x.strip()]


def pilot() -> None:
    load_env()
    cl = anthropic_client()
    items = [(i, t, c.GOLD_CTX.get(i, "")) for i, (t, _, _) in enumerate(c.GOLD)]
    got = {}
    for k in range(0, len(items), PER_REQ):
        for r in ask(cl, items[k:k + PER_REQ])[0]:
            got[int(r["i"])] = r
    okc = sum(str(got.get(i, {}).get("class")) == ec for i, (_, ec, _) in enumerate(c.GOLD))
    okl = sum(str(got.get(i, {}).get("level")) == el for i, (_, _, el) in enumerate(c.GOLD))
    print(f"ЭТАЛОН: класс {okc}/30, уровень {okl}/30  (двухпроходный 26.11: 30/26; 11.11: 30/29)")
    old = [json.loads(x) for x in (OUT / "upload_2026-11-21" / "typed.jsonl").open(encoding="utf-8")]
    old = [r for r in old if r.get("code")]  # разметка 21.11 двумя проходами (11.11 перезаписана)
    random.seed(11)
    smp = random.sample(old, 100)
    got2 = {}
    for k in range(0, 100, PER_REQ):
        for r in ask(cl, [(k + j, s["title"], s.get("ctx", "")) for j, s in enumerate(smp[k:k + PER_REQ])])[0]:
            got2[int(r["i"])] = r
    same = sum(str(got2.get(i, {}).get("code")) == str(s["code"]) for i, s in enumerate(smp))
    yes_no = sum((str(got2.get(i, {}).get("code")) == "нет") == (str(s["code"]) == "нет") for i, s in enumerate(smp))
    print(f"ТИП против двухпроходной разметки 21.11 (100 записей): код совпал {same}/100; «наше / не наше» совпало {yes_no}/100")
    WORK.mkdir(parents=True, exist_ok=True)
    (WORK / "pilot_onepass.json").write_text(json.dumps({"class_ok": okc, "level_ok": okl, "code_same": same,
                                                         "keep_same": yes_no}, ensure_ascii=False), encoding="utf-8")


def estimate() -> None:
    load_env()
    cl = anthropic_client()
    rs = rows()
    random.seed(7)
    smp = random.sample(rs, PER_REQ)
    res, u = ask(cl, [(j, r["title"], r["fond_name"]) for j, r in enumerate(smp)])
    cost = len(rs) / PER_REQ * (u.input_tokens * 1 + u.output_tokens * 5) / 1e6
    print(f"на 25 дел: вход {u.input_tokens}, выход {u.output_tokens}; смета на {len(rs)} дел ≈ ${cost:.0f}")
    print("типы в образце:", Counter(x["code"] for x in res))


def submit() -> None:
    load_env()
    cl = anthropic_client()
    rs = rows()
    WORK.mkdir(parents=True, exist_ok=True)
    sent = {json.loads(x)["k"] for x in SENT.open(encoding="utf-8")} if SENT.exists() else set()
    ks = [k for k in range(0, len(rs), PER_REQ) if k not in sent]
    print(f"запросов к отправке: {len(ks)} (уже отправлено: {len(sent)})", flush=True)
    for g in range(0, len(ks), 100):
        grp = ks[g:g + 100]
        reqs = [{"custom_id": f"g{k}", "params": {"model": MODEL, "max_tokens": 8000, "system": SYSTEM, "messages": [
            {"role": "user", "content": body([(k + j, r["title"], r["fond_name"]) for j, r in enumerate(rs[k:k + PER_REQ])])}]}}
            for k in grp]
        b = cl.messages.batches.create(requests=reqs)
        old = json.loads(BATCH.read_text(encoding="utf-8")) if BATCH.exists() else []
        BATCH.write_text(json.dumps(old + [{"id": b.id, "n": len(grp)}], indent=1), encoding="utf-8")
        with SENT.open("a", encoding="utf-8") as f:
            for k in grp:
                f.write(json.dumps({"k": k, "batch": b.id}) + "\n")
        print(f"  пакет {b.id}: {len(grp)} запросов, отправлено {g + len(grp)}/{len(ks)}", flush=True)


def collect() -> None:
    load_env()
    cl = anthropic_client()
    rs = rows()
    got: dict[int, dict] = {}
    pending = bad = 0
    for b in json.loads(BATCH.read_text(encoding="utf-8")):
        if cl.messages.batches.retrieve(b["id"]).processing_status != "ended":
            pending += 1
            continue
        for res in cl.messages.batches.results(b["id"]):
            try:
                for it in json.loads(c.strip_fence(c.answer_text(res.result.message))):
                    got[int(it["i"])] = it
            except Exception:  # noqa: BLE001 — битый ответ считаем, разбираем отдельно
                bad += 1
    print(f"пакетов в работе: {pending}; битых ответов: {bad}; размечено {len(got)} из {len(rs)}")
    if pending:
        return
    with RESULT.open("w", encoding="utf-8", newline="\n") as f:
        for i, r in enumerate(rs):
            g = got.get(i) or {}
            f.write(json.dumps({"pack": PACK, "n": i, "title": r["title"], "ctx": r["fond_name"],
                                "class": g.get("class"), "level": g.get("level"), "terr": g.get("terr"),
                                "code": g.get("code")}, ensure_ascii=False) + "\n")
    print("тип:", Counter(str((got.get(i) or {}).get("code")) for i in range(len(rs))).most_common())
    print("→", RESULT)


if __name__ == "__main__":
    fix_stdout()
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["pilot", "estimate", "submit", "collect"])
    # другой пакет тем же разметчиком (правило второго раза, 27.11: ГАКО):
    #   --src output/gako_opisi_2026-11-26/package.jsonl --work output/upload_2026-11-27_gako --pack gako2711
    ap.add_argument("--src")
    ap.add_argument("--work")
    ap.add_argument("--pack", default="gaso2611")
    a = ap.parse_args()
    if a.src:
        SRC = Path(a.src).resolve()
    if a.work:
        WORK = Path(a.work).resolve()
        SENT, BATCH, RESULT = WORK / "sent.jsonl", WORK / "batches.json", WORK / "typed.jsonl"
    PACK = a.pack
    {"pilot": pilot, "estimate": estimate, "submit": submit, "collect": collect}[a.cmd]()
