"""РГАДА ф. 1355, 1356, 1357 — распознавание машинописных описей (Batch API, Sonnet 5.5), 01.12.2026.

Решение: Алейников 01.12 («запускать»), объём сужен владельцем до ф. 1355–1357 (ф. 1354 — в очереди, нужны образы
полного разрешения). Вход — C:\\arch\\output\\rgada_opisi\\<код описи>\\NNNN.jpg (`rgada_opisi_images_2026_12_01.py`).
Выход — output/rgada_opisi_2026-12-01/rows.jsonl (страница → строки описи).

  python scripts_rgada/rgada_opisi_read_2026_12_01.py submit | collect
"""
import argparse
import base64
import io
import json
import sys
from pathlib import Path

sys.path.insert(0, r"D:\IG Dropbox\Andy PoohV\Project\Claude\scripts\lib")
from common import anthropic_client, fix_stdout, load_env  # noqa: E402

SRC = Path(r"C:\arch\output\rgada_opisi")
ROOT = Path(__file__).resolve().parents[1]
W = ROOT / "output" / "rgada_opisi_2026-12-01"
SENT, BATCH, OUT = W / "sent.jsonl", W / "batches.json", W / "rows.jsonl"
FUNDS = ("1355", "1356", "1357")
MODEL = "claude-sonnet-5-5"
SYSTEM = """Ты читаешь скан страницы машинописной (иногда с рукописными пометами) архивной описи РГАДА — фонды
Генерального межевания: ф. 1355 «Экономические примечания к планам дач Генерального межевания», ф. 1356
«Губернские, уездные и городские атласы, карты и планы Генерального межевания», ф. 1357 «Материалы
отделения начальника геодезических работ по составлению атласа России ген.-майора Менде».
Графы описи обычно: № дела (единицы хранения) · заголовок (губерния, уезд, город; что за документ: экономические
примечания, табель, алфавит дач, план, атлас, карта, масштаб) · крайние даты · количество листов.
Перепиши ВСЕ дела страницы. Заголовки разделов описи (название губернии или уезда без номера дела) — запиши
в "section" и продолжай учитывать их: если в строке дела губерния/уезд не названы, подставь в поле "gub"/"uezd"
из ближайшего раздела выше. Строка без номера в начале страницы — продолжение дела с прошлой страницы
("continued": true). Помету от руки помечай в "handwritten". Если страница не опись (титул, предисловие,
указатель, лист-заверитель) — "page_kind": "не опись", rows пустой.
Ответ — только JSON: {"page_kind":"опись|не опись","section":"...","rows":[{"delo":"","title":"","gub":"",
"uezd":"","dates":"","sheets":"","continued":false,"handwritten":[],"doubt":[]}]}"""


def pages() -> list[Path]:
    return sorted(p for d in SRC.iterdir() if d.is_dir() and d.name.split("-")[0] in FUNDS for p in d.glob("*.jpg"))


def cid(p: Path) -> str:
    return f"{p.parent.name}/{p.stem}"


def req(p: Path) -> dict:
    from PIL import Image
    im = Image.open(p).convert("L")
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=88)
    return {"model": MODEL, "max_tokens": 8000, "system": SYSTEM, "messages": [{"role": "user", "content": [
        {"type": "image", "source": {"type": "base64", "media_type": "image/jpeg",
                                     "data": base64.b64encode(buf.getvalue()).decode()}},
        {"type": "text", "text": f"РГАДА, опись {p.parent.name}, страница {p.stem}. Верни JSON."}]}]}


def submit() -> None:
    W.mkdir(parents=True, exist_ok=True)
    cl = anthropic_client()
    sent = {json.loads(x)["id"] for x in SENT.open(encoding="utf-8")} if SENT.exists() else set()
    todo = [p for p in pages() if cid(p) not in sent]
    print(f"к отправке {len(todo)} (уже {len(sent)})", flush=True)
    for g in range(0, len(todo), 100):
        ch = todo[g:g + 100]
        b = cl.messages.batches.create(requests=[{"custom_id": f"r{g + i}", "params": req(p)} for i, p in enumerate(ch)])
        old = json.loads(BATCH.read_text(encoding="utf-8")) if BATCH.exists() else []
        BATCH.write_text(json.dumps(old + [{"id": b.id, "n": len(ch)}], indent=1), encoding="utf-8")
        with SENT.open("a", encoding="utf-8") as f:
            for i, p in enumerate(ch):
                f.write(json.dumps({"id": cid(p), "custom": f"r{g + i}", "batch": b.id}) + "\n")
        print(f"  пакет {b.id}: {len(ch)} стр.", flush=True)


def parse(txt: str) -> dict:
    txt = txt.strip().removeprefix("```json").removeprefix("```").removesuffix("```").strip()
    return json.loads(txt[txt.find("{"):txt.rfind("}") + 1])


def collect() -> None:
    cl = anthropic_client()
    by = {}
    for x in map(json.loads, SENT.open(encoding="utf-8")):
        by[(x["batch"], x["custom"])] = x["id"]
    have = {json.loads(x)["id"] for x in OUT.open(encoding="utf-8")} if OUT.exists() else set()
    pend = ok = err = 0
    with OUT.open("a", encoding="utf-8") as f:
        for b in json.loads(BATCH.read_text(encoding="utf-8")):
            if cl.messages.batches.retrieve(b["id"]).processing_status != "ended":
                pend += 1
                continue
            for res in cl.messages.batches.results(b["id"]):
                pid = by.get((b["id"], res.custom_id))
                if not pid or pid in have:
                    continue
                have.add(pid)
                base = {"id": pid, "opis_code": pid.split("/")[0], "page": pid.split("/")[1]}
                if res.result.type != "succeeded":
                    f.write(json.dumps({**base, "error": res.result.type}, ensure_ascii=False) + "\n")
                    err += 1
                    continue
                raw = "".join(c.text for c in res.result.message.content if c.type == "text")
                try:
                    f.write(json.dumps({**base, **parse(raw)}, ensure_ascii=False) + "\n")
                    ok += 1
                except json.JSONDecodeError:
                    f.write(json.dumps({**base, "error": "не JSON", "raw": raw[:500]}, ensure_ascii=False) + "\n")
                    err += 1
    print(f"пакетов в работе: {pend}; новых страниц: ок {ok}, ошибок {err}; всего {len(have)}")


if __name__ == "__main__":
    fix_stdout()
    load_env()
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["submit", "collect"])
    {"submit": submit, "collect": collect}[ap.parse_args().cmd]()
