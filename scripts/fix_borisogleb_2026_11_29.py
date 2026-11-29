"""Исправление ошибки дозаписи 29.11.2026: «Борисоглебский уезд (до 1822)» → «Романово-Борисоглебский уезд».

`territory_names` резал «Романово-Борисоглебского уезда» по дефису, и fix_uezd_linkage_2026_11_29.py
дописал части записей ГАЯО не тот уезд. Здесь берутся ТОЛЬКО страницы из журнала той дозаписи,
которым был добавлен «Борисоглебский уезд (до 1822)». У страницы перечитывается живое состояние;
замена делается, если в заголовке «Борисоглебск…» встречается только в составе
«Романов(о)-Борисоглебск…». Прочие территории сохраняются, в «Примечания» дописывается строка.

  python scripts/fix_borisogleb_2026_11_29.py --dry-run | --apply | --verify
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import fix_uezd_linkage_2026_11_29 as fx  # noqa: E402

SRC = fx.JOURNAL
JOURNAL = ROOT / "output" / "fix_borisogleb_2026-11-29.jsonl"
WRONG, RIGHT = "Борисоглебский уезд (до 1822)", "Романово-Борисоглебский уезд"
MARK = "Исправление 29.11.2026: «Борисоглебский уезд (до 1822)» заменён на «Романово-Борисоглебский уезд»"
NOTE = (MARK + ": в заголовке назван Романово-Борисоглебский уезд, при дозаписи название было "
        "ошибочно разрезано по дефису.")
HYPH = re.compile(r"(?:Романово?|Романо|\bР\.?)\s?[-‐–]\s?Борисоглебск", re.I)  # и сокращения «Р.-», «Романо-»


def wrongly_cut(title: str) -> bool:
    return bool(HYPH.search(title)) and "борисоглебск" not in HYPH.sub("", title).lower()


def run(apply: bool) -> None:
    by_name, name_of = fx.load_territories()
    wid, rid = by_name[WRONG]["id"], by_name[RIGHT]["id"]
    rows = [json.loads(x) for x in SRC.open(encoding="utf-8") if x.strip()]
    todo = [e["page_id"] for e in rows if WRONG in e["добавлено"]]
    done = ({json.loads(x)["page_id"] for x in JOURNAL.open(encoding="utf-8") if x.strip()}
            if JOURNAL.exists() else set())
    print(f"в журнале дозаписи с «{WRONG}»: {len(todo)}; уже исправлено: {len(done)}")
    fixed = left = errors = 0
    f_out = JOURNAL.open("a", encoding="utf-8", newline="\n") if apply else None
    try:
        for pid in todo:
            if pid in done:
                continue
            try:
                p = fx.api("GET", f"/pages/{pid}")
                props = p["properties"]
                title = "".join(x.get("plain_text", "") for x in props["Название источника"]["title"])
                rel = props[fx.PROP]
                cur = [x["id"] for x in rel.get("relation", [])]
                if p.get("in_trash") or rel.get("has_more") or wid not in cur or not wrongly_cut(title):
                    left += 1
                    print(f"  НЕ ТРОГАЮ {pid}: {title[:150]}")
                    continue
                new = [i for i in cur if i != wid]
                if rid not in new:
                    new.append(rid)
                fixed += 1
                if not apply:
                    continue
                old = fx.resend_rich_text((props.get("Примечания") or {}).get("rich_text", []))
                fx.api("PATCH", f"/pages/{pid}", {"properties": {
                    fx.PROP: {"relation": [{"id": i} for i in new]},
                    "Примечания": {"rich_text": old + [{"type": "text", "text": {"content": " " + NOTE}}]}}})
                f_out.write(json.dumps({"page_id": pid, "убрано": WRONG, "добавлено": RIGHT,
                                        "было": [name_of.get(i, i) for i in cur],
                                        "стало": [name_of.get(i, i) for i in new], "date": "2026-11-29"},
                                       ensure_ascii=False) + "\n")
                f_out.flush()
            except Exception as exc:  # noqa: BLE001
                errors += 1
                print(f"  ОШИБКА {pid}: {type(exc).__name__}: {exc}")
    finally:
        if f_out:
            f_out.close()
    print(f"{'' if apply else '(проба) '}к замене/заменено: {fixed} | не тронуто: {left} | ошибок: {errors}")


def verify() -> None:
    by_name, _ = fx.load_territories()
    wid, rid = by_name[WRONG]["id"], by_name[RIGHT]["id"]
    rows = [json.loads(x) for x in JOURNAL.open(encoding="utf-8") if x.strip()]
    ok = 0
    for e in rows:
        p = fx.api("GET", f"/pages/{e['page_id']}")
        cur = {x["id"] for x in p["properties"][fx.PROP]["relation"]}
        note = "".join(x.get("plain_text", "") for x in p["properties"]["Примечания"]["rich_text"])
        good = rid in cur and wid not in cur and MARK in note and len(cur) == len(e["стало"])
        ok += good
        if not good:
            print("  расхождение:", e["page_id"])
    print(f"СВЕРКА ОПРОСОМ: {ok} из {len(rows)} верно")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--dry-run", action="store_true")
    g.add_argument("--apply", action="store_true")
    g.add_argument("--verify", action="store_true")
    a = ap.parse_args()
    fx.TOKEN = fx.token()
    verify() if a.verify else run(a.apply)
