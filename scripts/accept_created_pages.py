"""Приёмка только что записанного пакета: «кандидат» → «принято» по журналу created_pages.jsonl + сверка опросом.

Общий шаг после моста `notion_upload_candidates.py` (30.11.2026, правило второго раза: так принимались
наборы улова и 4.11). Запускать только по слову владельца. Журнал правок — рядом с журналом создания,
`accepted.jsonl`; повторный запуск продолжает с места. Сверка: статус, ссылка, архив, территория.

  python scripts/accept_created_pages.py output/<пакет>/review_run --why "решение владельца по разбору набора 4.10"
"""
import argparse
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import fix_uezd_linkage_2026_11_29 as fx  # noqa: E402


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("review_run", type=Path)
    ap.add_argument("--why", required=True)
    ap.add_argument("--date", default="2026-11-30")
    a = ap.parse_args()
    fx.TOKEN = fx.token()
    _, tname = fx.load_territories()
    mark = f"Приёмка {'.'.join(reversed(a.date.split('-')))}: статус «кандидат» → «принято» ({a.why})."
    rows = [json.loads(x) for x in (a.review_run / "created_pages.jsonl").open(encoding="utf-8") if x.strip()]
    jr = a.review_run / "accepted.jsonl"
    done = {json.loads(x)["page_id"] for x in jr.open(encoding="utf-8")} if jr.exists() else set()
    with jr.open("a", encoding="utf-8", newline="\n") as f:
        for e in rows:
            if e["page_id"] in done:
                continue
            pr = fx.api("GET", f"/pages/{e['page_id']}")["properties"]
            st0 = (pr["Статус приёмки"].get("select") or {}).get("name")
            if st0 != "кандидат":
                if st0 == "принято":  # принята прошлым (убитым) прогоном — отметить в журнале
                    f.write(json.dumps({"page_id": e["page_id"], "было": "?", "стало": "принято", "date": a.date,
                                        "note": "принята прежним прогоном"}, ensure_ascii=False) + "\n")
                    f.flush()
                    done.add(e["page_id"])
                else:
                    print("  пропуск — не кандидат:", e["page_id"], st0)
                continue
            old = fx.resend_rich_text(pr["Примечания"]["rich_text"])
            fx.api("PATCH", f"/pages/{e['page_id']}", {"properties": {
                "Статус приёмки": {"select": {"name": "принято"}},
                "Примечания": {"rich_text": old + [{"type": "text", "text": {"content": (" " if old else "") + mark}}]}}})
            f.write(json.dumps({"page_id": e["page_id"], "было": "кандидат", "стало": "принято", "date": a.date},
                               ensure_ascii=False) + "\n")
            f.flush()  # 01.12: без сброса убитый прогон оставлял пустой журнал при сделанных правках
            done.add(e["page_id"])
            if len(done) % 100 == 0:
                print(f"  принято {len(done)}/{len(rows)}", flush=True)
    c, terr = Counter(), Counter()
    for e in rows:
        pr = fx.api("GET", f"/pages/{e['page_id']}")["properties"]
        st = (pr["Статус приёмки"].get("select") or {}).get("name")
        url_ok = (pr["Ссылка на онлайн-архив"].get("url") or "").rstrip("/") == e["url"].rstrip("/")
        t = [tname.get(x["id"], "?") for x in pr[fx.PROP]["relation"]]
        ok = st == "принято" and url_ok and pr["Архив хранения"]["relation"] and t
        c["ok" if ok else "расхождение"] += 1
        terr[t[0] if t else "—"] += 1
        if not ok:
            print("  расхождение:", e["page_id"], st, url_ok, len(pr["Архив хранения"]["relation"]), t)
    print(f"СВЕРКА ОПРОСОМ: {c['ok']} из {len(rows)} верно; повторов {len(rows) - len({e['page_id'] for e in rows})}; "
          f"территория {dict(terr)}")


if __name__ == "__main__":
    main()
