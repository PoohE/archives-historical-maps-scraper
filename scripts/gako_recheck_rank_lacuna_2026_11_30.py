"""ГАКО (кандидаты пакета 27.11): повторное чтение дел с «поручиком» и с лакунами «[…]» — 30.11.2026.

Повод: выборка 50 записей — в 2 из 50 «подпоручика» описи распознавание записало как «поручика»,
пропущено «гвардии», у части дел вместо читаемой фамилии стоит лакуна «[…]».
Решение владельца: «проверь поручиков и лакуны в ГАКО».

Независимый читатель — Opus 5.5 (первичное распознавание делал Sonnet 5.5). На каждую страницу описи —
один запрос: скан + список дел этой страницы с текущим названием каталога; модель переписывает
название каждого дела со скана заново, буква в букву, отдельно — чин(ы) и восстановленные лакуны.
Решение о правке принимает report по сравнению, а не модель.

  python scripts/gako_recheck_rank_lacuna_2026_11_30.py plan            # → output/gako_recheck_2026-11-30/plan.jsonl
  python scripts/gako_recheck_rank_lacuna_2026_11_30.py pilot --pages … # синхронно, сверка с выборкой 50
  python scripts/gako_recheck_rank_lacuna_2026_11_30.py submit | collect | report
"""
import argparse
import base64
import csv
import io
import json
import re
import sys
import zipfile
from pathlib import Path

sys.path.insert(0, r"D:\IG Dropbox\Andy PoohV\Project\Claude\scripts\lib")
from common import anthropic_client, fix_stdout, load_env  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / "output" / "gako_recheck_2026-11-30"
PLAN, SENT, BATCH, OUT = (WORK / n for n in ("plan.jsonl", "sent.jsonl", "batches.json", "read.jsonl"))
ZIP = r"D:\Yandex.Disk\History&Geography\Распознование\Архивы\ГАКО\Калужские_описи.zip"
MODEL = "claude-opus-5-5"
POR = re.compile(r"(?<![а-яё])поручи(к|ц)", re.I)

SYSTEM = """Ты сверяешь каталог с оригиналом: перед тобой скан страницы рукописной архивной описи
Государственного архива Калужской области (советская скоропись, графы: № по описи, содержание дела, даты,
листы, связка) и список дел этой страницы с названиями из каталога. Названия в каталоге распознаны
другой моделью и могут содержать ошибки.

Для КАЖДОГО дела из списка найди его на скане по номеру и перепиши графу «содержание» ЗАНОВО со скана,
буква в букву, в современной орфографии без переносов строк. Не подстраивайся под текст каталога.
Особое внимание:
 * чины и звания перед именами: «поручик», «подпоручик», «гвардии поручик», «генерал-поручик»,
   «поручица/подпоручица» (жена), «отставной» — пиши ровно как в описи;
 * места, где в каталоге стоит «[…]»: если на скане слово читается — впиши его; если действительно не
   читается (стёрто, срезано, закрыто) — оставь «[…]».
Если дело начинается на этой странице, а продолжается на следующей, перепиши видимую часть и поставь
"continued": true. Если дела с таким номером на скане нет — "found": false.

Ответ — только JSON:
{"items": [{"key": "<key из списка>", "found": true, "title": "<название со скана>",
            "ranks": ["<каждый чин/звание при каждом лице, как в описи>"],
            "lacunae": [{"catalog": "<фрагмент каталога вокруг […]>", "scan": "<как на скане или […]>"}],
            "continued": false, "confidence": "высокая|средняя|низкая", "note": "<коротко, если есть сомнение>"}]}"""


def load_catalog() -> list[dict]:
    """Кандидаты ГАКО с текущим названием (слепок 29.11 + склейка переносов 30.11)."""
    csv.field_size_limit(10**9)
    new = {}
    for x in open(ROOT / "output" / "fix_gako_hyphen_uezd_2026-11-30.jsonl", encoding="utf-8"):
        e = json.loads(x)
        new[e["page_id"]] = e["стало_название"]
    out = []
    for x in csv.DictReader(open(ROOT / "output" / "notion_catalog_20261129_121559_merged.csv", encoding="utf-8-sig")):
        if x["Статус приёмки"] == "кандидат" and "Калужской" in x["Архив хранения"]:
            out.append({"page_id": x["page_id"], "t0": x["Название источника"], "title": new.get(x["page_id"], x["Название источника"])})
    return out


def needs(t: str) -> list[str]:
    why = []
    rk = [t[max(0, m.start() - 12):m.end()] for m in POR.finditer(t)]
    if [s for s in rk if not re.search(r"генерал[\s-]*поруч|подпоруч", s, re.I)]:
        why.append("поручик")
    if "[…" in t:
        why.append("лакуна")
    return why


def plan() -> None:
    WORK.mkdir(parents=True, exist_ok=True)
    pk = [json.loads(x) for x in open(ROOT / "output" / "gako_opisi_2026-11-26" / "package.jsonl", encoding="utf-8")]
    by_t = {}
    for p in pk:
        by_t.setdefault(p["title"].strip(), []).append(p)
    pages, miss = {}, []
    for r in load_catalog():
        why = needs(r["title"])
        if not why:
            continue
        c = by_t.get(r["t0"].strip())
        if not c or len(c) != 1:
            miss.append(r["page_id"])
            continue
        p = c[0]
        item = {"key": r["page_id"][-8:], "page_id": r["page_id"], "delo": p["delo"], "fond": p["fond"], "opis": p["opis"],
                "title": r["title"], "why": why}
        for s in p["scan"]:
            pages.setdefault((p["folder"], s), []).append(item)
    with PLAN.open("w", encoding="utf-8") as f:
        for i, ((folder, scan), items) in enumerate(sorted(pages.items())):
            f.write(json.dumps({"i": i, "folder": folder, "file": scan, "items": items}, ensure_ascii=False) + "\n")
    n_items = len({it["page_id"] for v in pages.values() for it in v})
    print(f"страниц {len(pages)}, дел {n_items}; не сопоставлено с пакетом {len(miss)}: {miss}")


def plan_rows() -> list[dict]:
    return [json.loads(x) for x in PLAN.open(encoding="utf-8")]


_Z = None


def image_b64(r: dict) -> str:
    global _Z
    from PIL import Image
    _Z = _Z or zipfile.ZipFile(ZIP)
    im = Image.open(io.BytesIO(_Z.read(f"Калужские_описи/{r['folder']}/{r['file']}"))).convert("RGB")
    im.thumbnail((2000, 2000))
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=88)
    return base64.b64encode(buf.getvalue()).decode()


def req(r: dict) -> dict:
    lst = "\n".join(f"- key {it['key']}: дело № {it['delo']} — «{it['title']}»" for it in r["items"])
    return {"model": MODEL, "max_tokens": 8000, "system": SYSTEM, "messages": [{"role": "user", "content": [
        {"type": "image", "source": {"type": "base64", "media_type": "image/jpeg", "data": image_b64(r)}},
        {"type": "text", "text": f"Файл {r['file']} (папка {r['folder']}). Дела этой страницы из каталога:\n{lst}\nВерни JSON."}]}]}


def parse(txt: str) -> dict:
    txt = txt.strip().removeprefix("```json").removeprefix("```").removesuffix("```").strip()
    try:
        return json.loads(txt)
    except json.JSONDecodeError:
        a, b = txt.find("{"), txt.rfind("}")
        return json.loads(txt[a:b + 1])


def text_of(msg) -> str:
    return "".join(c.text for c in msg.content if getattr(c, "type", "") == "text")


def pilot(keys: list[str]) -> None:
    """Синхронно по страницам, где лежат указанные page_id (для сверки с размеченной выборкой)."""
    cl = anthropic_client()
    rs = [r for r in plan_rows() if any(it["page_id"] in keys for it in r["items"])]
    tin = tout = 0
    with (WORK / "pilot.jsonl").open("w", encoding="utf-8") as f:
        for r in rs:
            m = cl.messages.create(**req(r))
            tin += m.usage.input_tokens
            tout += m.usage.output_tokens
            d = parse(text_of(m))
            f.write(json.dumps({**r, **d}, ensure_ascii=False) + "\n")
            for it in d.get("items", []):
                src = next((x for x in r["items"] if x["key"] == it["key"]), None)
                if src and src["page_id"] in keys:
                    print(f"\n[{src['page_id']}] каталог: {src['title'][:220]}\n   скан:    {it.get('title', '')[:220]}\n"
                          f"   чины {it.get('ranks')} лакуны {it.get('lacunae')} {it.get('confidence')} {it.get('note', '')}")
    n = len(plan_rows())
    per = (tin * 2 + tout * 10) / 1e6 / max(1, len(rs))  # Opus 5.5 пакетом: $2 / $10 за 1 млн
    print(f"\nвход {tin}, выход {tout} на {len(rs)} стр.; смета пакетом на {n} стр. ≈ ${per * n:.0f}")


def submit() -> None:
    cl = anthropic_client()
    sent = {json.loads(x)["i"] for x in SENT.open(encoding="utf-8")} if SENT.exists() else set()
    todo = [r for r in plan_rows() if r["i"] not in sent]
    print(f"к отправке страниц: {len(todo)} (уже отправлено: {len(sent)})", flush=True)
    for g in range(0, len(todo), 100):
        chunk = todo[g:g + 100]
        b = cl.messages.batches.create(requests=[{"custom_id": f"p{r['i']}", "params": req(r)} for r in chunk])
        old = json.loads(BATCH.read_text(encoding="utf-8")) if BATCH.exists() else []
        BATCH.write_text(json.dumps(old + [{"id": b.id, "n": len(chunk)}], indent=1), encoding="utf-8")
        with SENT.open("a", encoding="utf-8") as f:
            for r in chunk:
                f.write(json.dumps({"i": r["i"], "batch": b.id}) + "\n")
        print(f"  пакет {b.id}: {len(chunk)} стр., всего {g + len(chunk)}/{len(todo)}", flush=True)


def collect() -> None:
    cl = anthropic_client()
    rs = {r["i"]: r for r in plan_rows()}
    have = {json.loads(x)["i"] for x in OUT.open(encoding="utf-8")} if OUT.exists() else set()
    pend = ok = err = 0
    with OUT.open("a", encoding="utf-8") as f:
        for b in json.loads(BATCH.read_text(encoding="utf-8")):
            if cl.messages.batches.retrieve(b["id"]).processing_status != "ended":
                pend += 1
                continue
            for res in cl.messages.batches.results(b["id"]):
                i = int(res.custom_id[1:])
                if i in have:
                    continue
                have.add(i)
                if res.result.type != "succeeded":
                    f.write(json.dumps({**rs[i], "error": res.result.type}, ensure_ascii=False) + "\n")
                    err += 1
                    continue
                raw = text_of(res.result.message)
                try:
                    f.write(json.dumps({**rs[i], **parse(raw)}, ensure_ascii=False) + "\n")
                    ok += 1
                except json.JSONDecodeError:
                    f.write(json.dumps({**rs[i], "error": "не JSON", "raw": raw}, ensure_ascii=False) + "\n")
                    err += 1
    print(f"пакетов в работе: {pend}; новых страниц: ок {ok}, ошибок {err}; всего в файле {len(have)} из {len(rs)}")


if __name__ == "__main__":
    fix_stdout()
    load_env()
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["plan", "pilot", "submit", "collect"])
    ap.add_argument("--pages", nargs="*", default=[])
    a = ap.parse_args()
    {"plan": plan, "submit": submit, "collect": collect}.get(a.cmd, lambda: pilot(a.pages))()
