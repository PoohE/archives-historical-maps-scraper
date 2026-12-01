"""РГАДА ф. 271/248: тип каталога для отобранных («наша»/«обзор») дел — второй, строгий проход (01.12.2026).

Первый проход (`rgada_271_248_triage_2026_12_01.py`) пропустил как «текст» заводскую отчётность (выплавка,
счета, хлеб в магазинах, кадры). Здесь — классификатор типов каталога `classify_for_upload.SYSTEM2` с его
правилом «заводская бухгалтерия и делопроизводство → нет». Синхронно, ~150 дел.

  python scripts_rgada/rgada_271_248_types_2026_12_01.py   # → output/rgada_271_248_2026-12-01/typed.jsonl
"""
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, r"D:\IG Dropbox\Andy PoohV\Project\Claude\scripts\lib")
import classify_for_upload as c  # noqa: E402

from common import anthropic_client, fix_stdout, load_env  # noqa: E402

W = ROOT / "output" / "rgada_271_248_2026-12-01"


def main() -> None:
    fix_stdout()
    load_env()
    rows = [json.loads(x) for x in (W / "triaged.jsonl").open(encoding="utf-8")]
    sel = [r for r in rows if r["triage"].get("verdict") in ("наша", "обзор")]
    cl = anthropic_client()
    out = []
    for g in range(0, len(sel), 20):
        ch = sel[g:g + 20]
        lst = "\n".join(f"{i}. {r['title'][:1200]} (даты: {r.get('dates')})" for i, r in enumerate(ch))
        for _ in range(2):
            m = cl.messages.create(model=c.MODEL, max_tokens=4000, system=c.SYSTEM2,
                                   messages=[{"role": "user", "content": lst}])
            txt = "".join(b.text for b in m.content if b.type == "text").strip()
            txt = txt.removeprefix("```json").removeprefix("```").removesuffix("```").strip()
            try:
                d = {int(x["i"]): x for x in json.loads(txt[txt.find("["):txt.rfind("]") + 1])}
                break
            except (json.JSONDecodeError, KeyError, ValueError):
                d = {}
        for i, r in enumerate(ch):
            out.append({**r, "type": d.get(i, {"code": "нет ответа"})})
        print(f"  {g + len(ch)}/{len(sel)}", flush=True)
    with (W / "typed.jsonl").open("w", encoding="utf-8") as f:
        for r in out:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print("код:", Counter(r["type"].get("code") for r in out).most_common())
    print("вид×код:", Counter((r["triage"].get("kind"), r["type"].get("code") != "нет") for r in out))


if __name__ == "__main__":
    main()
