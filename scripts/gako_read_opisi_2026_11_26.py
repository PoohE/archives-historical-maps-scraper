"""Распознавание рукописных описей ГАКО (Калужская) пакетным Vision — 26.11.2026, решение владельца.

Вход: source/Калужские_описи/<Ф-N опись №M [том K] …>/*.jpg — 1 520 сканов, 30 описей, 18 фондов
(уездные межевые конторы генерального межевания, Калужский межевой архив ф. 469, посредническая
комиссия ф. 334, посредники ф. 656/657/740). Описи рукописные (советская скоропись, фиолетовые
чернила), графы: № по описи · прежний № · содержание дела · крайние даты · кол. листов · № связки.
Заголовок дела часто переходит со страницы на страницу — первая строка без номера помечается
как продолжение.

Отправка потоком по 100 страниц; учёт отправленного — sent.jsonl (повторный submit не платит дважды).
custom_id — номер страницы в manifest.jsonl (только ASCII, кириллица в id Batch API запрещена).

  python gako_read_opisi_2026_11_26.py manifest
  python gako_read_opisi_2026_11_26.py pilot [--n 10]   # синхронно, для сверки глазами
  python gako_read_opisi_2026_11_26.py submit
  python gako_read_opisi_2026_11_26.py collect          # → output/gako_opisi_2026-11-26/opisi_rows.jsonl
"""
import argparse
import base64
import io
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, r"D:\IG Dropbox\Andy PoohV\Project\Claude\scripts\lib")
from common import anthropic_client, fix_stdout, load_env  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "source" / "Калужские_описи"
WORK = ROOT / "output" / "gako_opisi_2026-11-26"
MAN = WORK / "manifest.jsonl"
SENT = WORK / "sent.jsonl"
BATCH = WORK / "batches.json"
OUT = WORK / "opisi_rows.jsonl"
MODEL = "claude-sonnet-5-5"

SYSTEM = """Ты читаешь СКАН СТРАНИЦЫ РУКОПИСНОЙ АРХИВНОЙ ОПИСИ Государственного архива
Калужской области. Опись составлена в советское время скорописью (обычно фиолетовые чернила)
по делам межевых учреждений XVIII–XIX вв. (межевые конторы, межевой архив, посредники
по полюбовному размежеванию).

Типичные графы: № по описи · прежний № (№ по инвентарю) · содержание дела · крайние даты ·
количество листов · № связки. Набор граф на конкретной странице может отличаться — читай
по шапке, если она есть.

Отвечай ТОЛЬКО одним объектом JSON, без пояснений и без markdown-обёртки:
{
 "page_kind": "опись" | "титул" | "предисловие" | "указатель" | "итоговая запись" | "иное",
 "rows": [
   {"delo": "№ по описи или null",
    "old_no": "прежний № или null",
    "title": "содержание дела ДОСЛОВНО, перенесённые строки склеены, орфография сохранена",
    "dates": "крайние даты как написано",
    "sheets": "кол. листов или null",
    "svyazka": "№ связки или null",
    "continued": true, если это продолжение дела с ПРЕДЫДУЩЕЙ страницы (строка без номера вверху), иначе false,
    "cut": true, если заголовок обрывается внизу страницы и продолжается на следующей, иначе false,
    "doubt": ["слова или графы, прочитанные неуверенно"]}
 ],
 "total": "итоговая запись описи дословно, если есть («В опись внесено … дел»), иначе null",
 "unreadable": ["что не удалось прочитать"]
}

ЖЁСТКИЕ ПРАВИЛА.
1. НИЧЕГО НЕ ДОДУМЫВАЙ. Не можешь прочесть слово — ставь […] на его месте и укажи в "doubt".
   Фамилии, названия селений и пустошей переписывай буква в букву, как видишь, не «исправляй»
   под знакомое написание.
2. Сокращения не раскрывай, дореформенную и советскую орфографию не правь.
3. «св.1» в последней графе — это № связки, не число листов.
4. Даты — как написаны («20 мая 1766», «29 янв 1838 – 16 июля 1839»).
5. Если страница не опись (титул, лист-заверитель, итоговая запись) — "rows": [] и верный page_kind;
   итоговую запись перепиши в "total"."""

RX = re.compile(r"Ф-(\d+)\s+опись\s+№\s*(\d+)(?:\s+том\s+(\d+))?")


def manifest() -> None:
    WORK.mkdir(parents=True, exist_ok=True)
    rows = []
    for d in sorted(p for p in SRC.iterdir() if p.is_dir()):
        m = RX.search(d.name)
        if not m:
            print("  ⚠️ не разобрано имя папки:", d.name)
            continue
        fond, opis, tom = m.group(1), m.group(2), m.group(3)
        for f in sorted(p for p in d.iterdir() if p.suffix.lower() == ".jpg"):
            rows.append({"i": len(rows), "fond": fond, "opis": opis, "tom": tom, "folder": d.name, "file": f.name})
    MAN.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
    print(f"страниц: {len(rows)}, описей: {len({(r['fond'], r['opis'], r['tom']) for r in rows})}, "
          f"фондов: {len({r['fond'] for r in rows})} → {MAN}")


def man() -> list[dict]:
    return [json.loads(x) for x in MAN.open(encoding="utf-8")]


def image_b64(r: dict) -> str:
    """Уменьшаем до 2000 px по длинной стороне: сервис всё равно сжимает, а пакет легче."""
    from PIL import Image
    im = Image.open(SRC / r["folder"] / r["file"]).convert("RGB")
    im.thumbnail((2000, 2000))
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=88)
    return base64.b64encode(buf.getvalue()).decode()


def req(r: dict) -> dict:
    tom = f", том {r['tom']}" if r["tom"] else ""
    return {"model": MODEL, "max_tokens": 16000, "system": SYSTEM, "messages": [{"role": "user", "content": [
        {"type": "image", "source": {"type": "base64", "media_type": "image/jpeg", "data": image_b64(r)}},
        {"type": "text", "text": f"ГАКО, ф. {r['fond']}, оп. {r['opis']}{tom}; файл {r['file']}. "
                                 f"Папка: {r['folder']}. Верни JSON по схеме."}]}]}


def parse(txt: str) -> dict:
    txt = txt.strip().removeprefix("```json").removeprefix("```").removesuffix("```").strip()
    try:
        return json.loads(txt)
    except json.JSONDecodeError:
        a, b = txt.find("{"), txt.rfind("}")
        return json.loads(txt[a:b + 1])


def text_of(msg) -> str:
    return "".join(c.text for c in msg.content if getattr(c, "type", "") == "text")


def pilot(n: int) -> None:
    cl = anthropic_client()
    rs = man()
    step = max(1, len(rs) // n)
    pick = [rs[k] for k in range(3, len(rs), step)][:n]
    tin = tout = 0
    with (WORK / "pilot.jsonl").open("w", encoding="utf-8") as f:
        for r in pick:
            m = cl.messages.create(**req(r))
            tin += m.usage.input_tokens
            tout += m.usage.output_tokens
            d = parse(text_of(m))
            f.write(json.dumps({**r, **d}, ensure_ascii=False) + "\n")
            print(f"  {r['i']:4d} ф.{r['fond']} оп.{r['opis']} {r['file']}: {d.get('page_kind')}, "
                  f"строк {len(d.get('rows') or [])}", flush=True)
    per = (tin * 1 + tout * 5) / 1e6 / len(pick)
    print(f"вход {tin}, выход {tout} на {len(pick)} стр.; смета пакетом на {len(rs)} стр. ≈ ${per * len(rs):.1f}")


def submit() -> None:
    cl = anthropic_client()
    rs = man()
    sent = {json.loads(x)["i"] for x in SENT.open(encoding="utf-8")} if SENT.exists() else set()
    todo = [r for r in rs if r["i"] not in sent]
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
    rs = {r["i"]: r for r in man()}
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
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["manifest", "pilot", "submit", "collect"])
    ap.add_argument("--n", type=int, default=10)
    a = ap.parse_args()
    if a.cmd != "manifest":
        load_env()
    {"manifest": manifest, "pilot": lambda: pilot(a.n), "submit": submit, "collect": collect}[a.cmd]()
