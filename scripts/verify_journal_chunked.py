"""Сверка опросом по журналу правок — кусками и с возобновлением (30.11.2026).

Зачем: длинная сверка в фоне дважды снята системой по нехватке памяти, а итог печатается только в конце.
Здесь результат каждой страницы сразу пишется в файл `<журнал>.verify.jsonl`; повторный запуск
продолжает с места. `--max` ограничивает число страниц за запуск (чтобы уложиться в один заход).

  python scripts/verify_journal_chunked.py output/fix_uezd_empty_gaso_ural_2026-11-29.jsonl \
      --mark "Правка 29.11.2026: «Охватываемая территория» заполнена" --exact --max 1200
  ... --report   # только итог по файлу результатов

--exact: множество связей должно совпасть с ids журнала; без него — ids должны входить в поле.
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import fix_uezd_linkage_2026_11_29 as fx  # noqa: E402


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("journal")
    ap.add_argument("--mark", required=True)
    ap.add_argument("--exact", action="store_true")
    ap.add_argument("--max", type=int, default=0)
    ap.add_argument("--report", action="store_true")
    ap.add_argument("--ids-key", default="ids", help="ключ ids территории в журнале (напр. terr_ids)")
    ap.add_argument("--reg-key", default="", help="ключ ids регионов — сверить и «Современные регионы»")
    ap.add_argument("--title-key", default="", help="ключ нового названия — сверить и «Название источника»")
    a = ap.parse_args()
    jr = Path(a.journal)
    res_path = jr.with_suffix(".verify.jsonl")
    rows = [json.loads(x) for x in jr.open(encoding="utf-8") if x.strip()]
    done = {}
    if res_path.exists():
        for x in res_path.open(encoding="utf-8"):
            if x.strip():
                e = json.loads(x)
                done[e["page_id"]] = e["res"]
    todo = [e for e in rows if e["page_id"] not in done]
    if not a.report:
        fx.TOKEN = fx.token()
        if a.max:
            todo = todo[: a.max]

        def check(e: dict) -> tuple[str, str]:
            try:
                p = fx.api("GET", f"/pages/{e['page_id']}")
                if p.get("_missing") or p.get("in_trash"):
                    return e["page_id"], "нет страницы"
                cur = {x["id"] for x in p["properties"][fx.PROP]["relation"]}
                note = "".join(x.get("plain_text", "") for x in p["properties"]["Примечания"]["rich_text"])
                ids = set(e[a.ids_key])
                ok = (ids == cur if a.exact else ids <= cur) and a.mark in note
                if ok and a.reg_key:
                    ok = {x["id"] for x in p["properties"]["Современные регионы"]["relation"]} == set(e[a.reg_key])
                if ok and a.title_key:
                    ok = "".join(x.get("plain_text", "") for x in p["properties"]["Название источника"]["title"]) == e[a.title_key]
                return e["page_id"], "ok" if ok else "расхождение"
            except Exception as exc:  # noqa: BLE001
                return e["page_id"], f"ошибка: {type(exc).__name__}"

        with res_path.open("a", encoding="utf-8", newline="\n") as f, ThreadPoolExecutor(3) as ex:
            for n, (pid, r) in enumerate(ex.map(check, todo), 1):
                if not r.startswith("ошибка"):
                    f.write(json.dumps({"page_id": pid, "res": r}, ensure_ascii=False) + "\n")
                    f.flush()
                    done[pid] = r
                else:
                    print("  ", pid, r)
                if n % 200 == 0:
                    print(f"  проверено в этом заходе {n}/{len(todo)}", flush=True)
    c = Counter(done.get(e["page_id"], "не проверено") for e in rows)
    ids = [e["page_id"] for e in rows]
    print(f"СВЕРКА ОПРОСОМ: {c.get('ok', 0)} из {len(rows)} верно; повторов page_id {len(ids) - len(set(ids))}; "
          f"итог {dict(c)}")
    for e in rows:
        if done.get(e["page_id"]) not in (None, "ok"):
            print("  расхождение:", e["page_id"], done[e["page_id"]])


if __name__ == "__main__":
    main()
