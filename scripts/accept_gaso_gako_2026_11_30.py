"""Приёмка пакетов ГАСО-Урал (26.11) и ГАКО (27.11): «Статус приёмки» кандидат → принято (30.11.2026).

Решение владельца 30.11.2026 «да, переводи в принято» — после выборок по 50, правки территории ГАСО-Урал,
склейки переносов и уездов ГАКО (сверены опросом 2516/2516 и 1280/1280). Чины и лакуны ГАКО по решению
владельца не проверяются.

  query          — запрос к базе: все «кандидат» этих двух архивов с текущими «Примечаниями» → кэш
  apply [--max N] — PATCH статуса + отметка в «Примечаниях»; журнал с возобновлением
  verify         — повторный запрос: сколько кандидатов этих архивов осталось и сколько записей журнала «принято»
Журнал: output/accept_gaso_gako_2026-11-30.jsonl.
"""
import argparse
import json
import sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import fix_uezd_linkage_2026_11_29 as fx  # noqa: E402

DB = "5ead971c-b9bd-4bc2-90d8-73d0841b1f93"
ARCH = {"4150ba89-eabe-81fe-b3da-f8b51501367f": "ГАСО-Урал", "3830ba89-eabe-81dd-bee7-c22e6c79de9e": "ГАКО"}  # страницы архивов
CACHE = ROOT / "output" / "accept_gaso_gako_2026-11-30.cache.jsonl"
J = ROOT / "output" / "accept_gaso_gako_2026-11-30.jsonl"
MARK = "Приёмка 30.11.2026: статус «кандидат» → «принято» (решение владельца после выборки по 50 и правок пакета)."


def plain(prop: dict) -> str:
    t = prop.get("type")
    v = prop.get(t)
    if t == "select":
        return (v or {}).get("name", "")
    if t == "multi_select":
        return ", ".join(x["name"] for x in v)
    if t in ("rich_text", "title"):
        return "".join(x.get("plain_text", "") for x in v)
    if t == "formula":
        return str((v or {}).get("string") or "")
    return json.dumps(v, ensure_ascii=False)


def query() -> list[dict]:
    body = {"page_size": 100, "filter": {"and": [
        {"property": "Статус приёмки", "select": {"equals": "кандидат"}},
        {"or": [{"property": "Архив хранения", "relation": {"contains": k}} for k in ARCH]}]}}
    out, n = [], 0
    while True:
        r = fx.api("POST", f"/databases/{DB}/query", body)
        for p in r["results"]:
            ids = [x["id"] for x in p["properties"]["Архив хранения"]["relation"]]
            if any(i in ARCH for i in ids):
                out.append({"page_id": p["id"], "arch": next(ARCH[i] for i in ids if i in ARCH),
                            "notes": p["properties"]["Примечания"]["rich_text"]})
        n += 1
        if n % 20 == 0:
            print(f"  страниц запроса {n}, отобрано {len(out)}", flush=True)
        if not r.get("has_more"):
            return out
        body["start_cursor"] = r["next_cursor"]


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["query", "apply", "verify"])
    ap.add_argument("--max", type=int, default=0)
    a = ap.parse_args()
    fx.TOKEN = fx.token()
    if a.cmd == "query":
        rows = query()
        with CACHE.open("w", encoding="utf-8", newline="\n") as f:
            for r in rows:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
        print("кандидатов:", Counter(r["arch"] for r in rows))
        return
    if a.cmd == "verify":
        left = query()
        done = [json.loads(x) for x in J.open(encoding="utf-8")] if J.exists() else []
        print(f"СВЕРКА: осталось кандидатов этих архивов {len(left)} {dict(Counter(r['arch'] for r in left))}; "
              f"в журнале принято {len(done)} {dict(Counter(r['arch'] for r in done))}")
        return
    rows = [json.loads(x) for x in CACHE.open(encoding="utf-8")]
    done = {json.loads(x)["page_id"] for x in J.open(encoding="utf-8")} if J.exists() else set()
    todo = [r for r in rows if r["page_id"] not in done]
    if a.max:
        todo = todo[: a.max]
    print(f"к переводу {len(todo)} (уже в журнале {len(done)} из {len(rows)})", flush=True)

    def one(r: dict) -> tuple[dict, str]:
        try:
            old = fx.resend_rich_text(r["notes"])
            props = {"Статус приёмки": {"select": {"name": "принято"}},
                     "Примечания": {"rich_text": old + [{"type": "text", "text": {"content": (" " if old else "") + MARK}}]}}
            fx.api("PATCH", f"/pages/{r['page_id']}", {"properties": props})
            return r, "ok"
        except Exception as exc:  # noqa: BLE001
            return r, f"ошибка {type(exc).__name__}: {exc}"

    err = 0
    with J.open("a", encoding="utf-8", newline="\n") as f, ThreadPoolExecutor(3) as ex:
        for n, (r, res) in enumerate(ex.map(one, todo), 1):
            if res == "ok":
                f.write(json.dumps({"page_id": r["page_id"], "arch": r["arch"], "было": "кандидат", "стало": "принято",
                                    "date": "2026-11-30"}, ensure_ascii=False) + "\n")
                f.flush()
            else:
                err += 1
                print("  ", r["page_id"], res, flush=True)
            if n % 500 == 0:
                print(f"  переведено в этом заходе {n}/{len(todo)}", flush=True)
    print(f"заход окончен: {len(todo) - err} ок, ошибок {err}")


if __name__ == "__main__":
    main()
