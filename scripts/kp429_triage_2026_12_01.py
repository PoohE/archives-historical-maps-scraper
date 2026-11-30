"""Строка 4.29: «Книжные памятники» НЭБ, выпавшие из очереди добора (973) — разбор 01.12.2026.

Решение владельца 30.11.2026: «да, добери и разбери». Карточки добраны `harvest_cards.py`
(`output/kp429_2026-12-01/harvested.jsonl`); модель — та же постановка, что для набора 4.10
(`sheets410_triage_2026_11_30.SYSTEM`: наша / обзор / знаки / нет), с учётом решения 30.11: условные знаки и
межевые инструкции — без границы 1941 г. и территории.

  python scripts/kp429_triage_2026_12_01.py   # → output/kp429_2026-12-01/triaged.jsonl
"""
import json
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, r"D:\IG Dropbox\Andy PoohV\Project\Claude\scripts\lib")
from common import anthropic_client, fix_stdout, load_env  # noqa: E402
from sheets410_triage_2026_11_30 import SYSTEM as BASE  # noqa: E402
from ulov_snippet_triage_2026_11_30 import parse  # noqa: E402

W = Path(__file__).resolve().parents[1] / "output" / "kp429_2026-12-01"
SYSTEM = BASE + ("\nДОПОЛНЕНИЕ (решение владельца 30.11): условные знаки, образцы шрифтов, межевые и съёмочные инструкции — "
                 "\"знаки\" при ЛЮБОМ годе и ЛЮБОЙ территории.")


def run() -> None:
    rs = [json.loads(x) for x in (W / "harvested.jsonl").open(encoding="utf-8") if x.strip()]
    rs = [r for r in rs if r["status"] == "добрано"]
    tri = W / "triaged.jsonl"
    have = {json.loads(x)["key"] for x in tri.open(encoding="utf-8")} if tri.exists() else set()
    todo = [r for r in rs if r["key"] not in have]
    print(f"к разбору {len(todo)} из {len(rs)}", flush=True)
    cl = anthropic_client()
    with tri.open("a", encoding="utf-8", newline="\n") as f:
        for g in range(0, len(todo), 25):
            chunk = todo[g:g + 25]
            lst = "\n".join(f"- key {r['key']} | название: {(r.get('zagolovok_polnyi') or r['zagolovok'])[:300]} | "
                            f"год: {r.get('god_izdaniya')}" for r in chunk)
            d = {}
            for _ in range(2):  # 01.12: модель изредка отдаёт битый JSON (кавычки в названиях) — повтор
                m = cl.messages.create(model="claude-sonnet-5-5", max_tokens=8000, system=SYSTEM,
                                       messages=[{"role": "user", "content": lst + "\nВерни JSON (кавычки внутри строк экранируй)."}])
                try:
                    d = {it["key"]: it for it in parse("".join(c.text for c in m.content if c.type == "text"))["items"]}
                    break
                except json.JSONDecodeError:
                    continue
            for r in chunk:
                f.write(json.dumps({**r, "triage": d.get(r["key"], {"verdict": "нет ответа"})}, ensure_ascii=False) + "\n")
            f.flush()
            print(f"  {g + len(chunk)}/{len(todo)}", flush=True)
    rows = [json.loads(x) for x in tri.open(encoding="utf-8")]
    print("вердикт:", Counter(r["triage"].get("verdict") for r in rows))


if __name__ == "__main__":
    fix_stdout()
    load_env()
    if "--work" in sys.argv:  # 01.12: тот же разбор для следующей партии КП (строка 4.30)
        W = W.parent / sys.argv[sys.argv.index("--work") + 1]
    run()
