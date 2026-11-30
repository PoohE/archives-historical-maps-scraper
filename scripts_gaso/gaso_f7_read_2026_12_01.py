"""ГАСО (Смоленск) ф. 7 «Смоленская губернская земская управа», оп. 1, 3, 4 — распознавание описей Claude пакетом (01.12.2026).

Решение владельца 01.12.2026: «распознай моделью Claude здесь». Описи машинописные (с водяным знаком «ОГКУ ГАСО»),
текстового слоя нет; 768 страниц. Графы: № дела · заголовок · крайние даты · листы (в шапке «1:2:3:4:5:6»).
Модель — Sonnet 5.5 пакетом (Batch API, половина цены); пилот — синхронно на нескольких страницах.
Вход — C:\\arch\\output\\gaso_2026-12-01b\\7_*.pdf (локальная папка, не Я.Диск). Выход — output/gaso_f7_2026-12-01/.

  python -B scripts_gaso/gaso_f7_read_2026_12_01.py pilot --pages 7_1:5,7_1:100,7_3:50,7_4:120
  python -B scripts_gaso/gaso_f7_read_2026_12_01.py submit | collect
"""
import argparse
import base64
import io
import json
import sys
from pathlib import Path

sys.path.insert(0, r"D:\IG Dropbox\Andy PoohV\Project\Claude\scripts\lib")
from common import anthropic_client, fix_stdout, load_env  # noqa: E402

SRC = Path(r"C:\arch\output\gaso_2026-12-01b")
ROOT = Path(__file__).resolve().parents[1]
W = ROOT / "output" / "gaso_f7_2026-12-01"
SENT, BATCH, OUT = W / "sent.jsonl", W / "batches.json", W / "rows.jsonl"
MODEL = "claude-sonnet-5-5"
SYSTEM = """Ты читаешь скан страницы МАШИНОПИСНОЙ архивной описи Государственного архива Смоленской области,
фонд 7 «Смоленская губернская земская управа». Поверх текста — водяной знак «ОГКУ ГАСО», его игнорируй.
Графы описи: № дела по описи; заголовок дела; крайние даты; количество листов (иногда ещё прежний номер и примечание).
Перепиши ВСЕ дела страницы. Если первая строка без номера — это продолжение дела с прошлой страницы
("continued": true). Буквы в машинописи: «I» в цифрах — это «1», «0» и «О» различай по смыслу.
Если страница не опись (титул, предисловие, лист-заверитель) — "page_kind": "не опись", rows пустой; если там
есть заголовок раздела описи (год, отдел) — запиши в "section".
Ответ — только JSON: {"page_kind": "опись|не опись", "section": "...", "rows": [{"delo": "16", "title": "...",
"dates": "20 апреля 1889 года", "sheets": "1", "continued": false, "doubt": ["что прочитано неуверенно"]}]}"""


def pages() -> list[tuple[str, int]]:
    import fitz
    out = []
    for f in sorted(SRC.glob("7_*.pdf")):
        out += [(f.stem, i) for i in range(fitz.open(f).page_count)]
    return out


def image_b64(stem: str, i: int) -> str:
    import fitz
    from PIL import Image
    pix = fitz.open(SRC / f"{stem}.pdf")[i].get_pixmap(dpi=150)
    im = Image.open(io.BytesIO(pix.tobytes("png"))).convert("L")
    im.thumbnail((2000, 2000))
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=85)
    return base64.b64encode(buf.getvalue()).decode()


def req(stem: str, i: int) -> dict:
    opis = stem.split("_")[1]
    return {"model": MODEL, "max_tokens": 8000, "system": SYSTEM, "messages": [{"role": "user", "content": [
        {"type": "image", "source": {"type": "base64", "media_type": "image/jpeg", "data": image_b64(stem, i)}},
        {"type": "text", "text": f"ГАСО, ф. 7, оп. {opis}; страница файла {i + 1}. Верни JSON."}]}]}


def parse(txt: str) -> dict:
    txt = txt.strip().removeprefix("```json").removeprefix("```").removesuffix("```").strip()
    try:
        return json.loads(txt)
    except json.JSONDecodeError:
        return json.loads(txt[txt.find("{"):txt.rfind("}") + 1])


def text_of(msg) -> str:
    return "".join(c.text for c in msg.content if getattr(c, "type", "") == "text")


def pilot(spec: str) -> None:
    cl = anthropic_client()
    tin = tout = 0
    for s in spec.split(","):
        stem, i = s.split(":")
        m = cl.messages.create(**req(stem, int(i)))
        tin += m.usage.input_tokens
        tout += m.usage.output_tokens
        d = parse(text_of(m))
        print(f"\n== {stem} стр. {int(i) + 1}: {d.get('page_kind')} {d.get('section', '')}")
        for r in d.get("rows", [])[:12]:
            print(f"  {r.get('delo')} | {r.get('title', '')[:110]} | {r.get('dates')} | {r.get('sheets')} | {r.get('doubt') or ''}")
    n = len(spec.split(","))
    total = len(pages())
    per = (tin * 1.5 + tout * 7.5) / 1e6 / n  # Sonnet 5.5 пакетом — половина от $3/$15
    print(f"\nвход {tin}, выход {tout} на {n} стр.; смета пакетом на {total} стр. ≈ ${per * total:.1f}")


def submit() -> None:
    W.mkdir(parents=True, exist_ok=True)
    cl = anthropic_client()
    sent = {json.loads(x)["id"] for x in SENT.open(encoding="utf-8")} if SENT.exists() else set()
    todo = [p for p in pages() if f"{p[0]}-{p[1]}" not in sent]
    print(f"к отправке {len(todo)} (уже {len(sent)})", flush=True)
    for g in range(0, len(todo), 100):
        chunk = todo[g:g + 100]
        b = cl.messages.batches.create(requests=[{"custom_id": f"{s}-{i}", "params": req(s, i)} for s, i in chunk])
        old = json.loads(BATCH.read_text(encoding="utf-8")) if BATCH.exists() else []
        BATCH.write_text(json.dumps(old + [{"id": b.id, "n": len(chunk)}], indent=1), encoding="utf-8")
        with SENT.open("a", encoding="utf-8") as f:
            for s, i in chunk:
                f.write(json.dumps({"id": f"{s}-{i}", "batch": b.id}) + "\n")
        print(f"  пакет {b.id}: {len(chunk)} стр., всего {g + len(chunk)}/{len(todo)}", flush=True)


def collect() -> None:
    cl = anthropic_client()
    have = {json.loads(x)["id"] for x in OUT.open(encoding="utf-8")} if OUT.exists() else set()
    pend = ok = err = 0
    with OUT.open("a", encoding="utf-8") as f:
        for b in json.loads(BATCH.read_text(encoding="utf-8")):
            if cl.messages.batches.retrieve(b["id"]).processing_status != "ended":
                pend += 1
                continue
            for res in cl.messages.batches.results(b["id"]):
                if res.custom_id in have:
                    continue
                have.add(res.custom_id)
                stem, i = res.custom_id.rsplit("-", 1)
                base = {"id": res.custom_id, "file": stem, "page": int(i) + 1, "opis": stem.split("_")[1]}
                if res.result.type != "succeeded":
                    f.write(json.dumps({**base, "error": res.result.type}, ensure_ascii=False) + "\n")
                    err += 1
                    continue
                raw = text_of(res.result.message)
                try:
                    f.write(json.dumps({**base, **parse(raw)}, ensure_ascii=False) + "\n")
                    ok += 1
                except json.JSONDecodeError:
                    f.write(json.dumps({**base, "error": "не JSON", "raw": raw}, ensure_ascii=False) + "\n")
                    err += 1
    print(f"пакетов в работе: {pend}; новых страниц: ок {ok}, ошибок {err}; всего {len(have)}")


if __name__ == "__main__":
    fix_stdout()
    load_env()
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["pilot", "submit", "collect"])
    ap.add_argument("--pages", default="7_1:5,7_1:100,7_3:50,7_4:120")
    a = ap.parse_args()
    {"pilot": lambda: pilot(a.pages), "submit": submit, "collect": collect}[a.cmd]()
