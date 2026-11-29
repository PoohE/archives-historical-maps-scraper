"""ГАСО-Урал: заполнение пустой «Охватываемой территории» — Пермская губерния + уезд из заголовка (29.11.2026).

Решение владельца 29.11.2026. Берутся строки аудита (`audit_uezd_linkage_2026_11_29.py`), где архив —
ГАСО-Урал, поле территории пусто, а названный в заголовке уезд по справочнику относится к Пермской
губернии. У страницы перечитывается ЖИВОЕ состояние: правка делается, только если поле по-прежнему
пусто и уезд по-прежнему читается в заголовке. «Современные регионы» не трогаются (уезды Пермской
губернии лежат в разных нынешних регионах). В «Примечания» дописывается строка, журнал по page id.

  python scripts/fix_uezd_empty_gaso_ural_2026_11_29.py --dry-run | --apply | --verify
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import fix_uezd_linkage_2026_11_29 as fx  # noqa: E402

tr = fx.tr
JOURNAL = ROOT / "output" / "fix_uezd_empty_gaso_ural_2026-11-29.jsonl"
GUB = "Пермская"
GUB_NAME = "Пермская губерния"
MARK = "Правка 29.11.2026: «Охватываемая территория» заполнена"


def candidates(by_name: dict[str, dict]) -> tuple[list[dict], Counter]:
    out, why = [], Counter()
    for r in csv.DictReader(fx.AUDIT.open(encoding="utf-8-sig", newline="")):
        if "ГАСО-Урал" not in r["Архив хранения"] or r[fx.PROP].strip():
            continue
        add = []
        for nm in [x.strip() for x in r["уезды из заголовка, которых нет в поле"].split(";") if x.strip()]:
            t = by_name.get(nm)
            if t and t["gub"] == GUB:
                add.append(nm)
            else:
                why[f"уезд не Пермской губернии: {nm}"] += 1
        if add:
            out.append({"page_id": r["page_id"], "add": add})
    return out, why


def run(apply: bool) -> None:
    by_name, _ = fx.load_territories()
    gid = by_name[GUB_NAME]["id"]
    cand, why0 = candidates(by_name)
    done = ({json.loads(x)["page_id"] for x in JOURNAL.open(encoding="utf-8") if x.strip()}
            if JOURNAL.exists() else set())
    todo = [c for c in cand if c["page_id"] not in done]
    print(f"кандидатов: {len(cand)}; уже в журнале: {len(cand) - len(todo)}; к правке: {len(todo)}")
    print("не берём:", dict(why0))
    print("по уездам:", dict(Counter(a for c in todo for a in c["add"]).most_common()))
    if not apply:
        todo = todo[:25]
    fixed = skipped = errors = 0
    why = Counter()
    f_out = JOURNAL.open("a", encoding="utf-8", newline="\n") if apply else None
    try:
        for n, c in enumerate(todo, 1):
            pid = c["page_id"]
            try:
                p = fx.api("GET", f"/pages/{pid}")
                if p.get("_missing") or p.get("in_trash") or p.get("archived"):
                    skipped += 1
                    why["страницы нет/в корзине"] += 1
                    continue
                props = p["properties"]
                if (props.get(fx.PROP) or {}).get("relation"):
                    skipped += 1
                    why["поле уже не пусто"] += 1
                    continue
                title = "".join(x.get("plain_text", "") for x in props["Название источника"]["title"])
                stems = {tr.stem(x) for x in tr.territory_names(title, tr.is_rgada(title, ""))}
                add = [nm for nm in c["add"] if tr.stem(nm.split()[0]) in stems]
                if not add:
                    skipped += 1
                    why["заголовок изменился"] += 1
                    continue
                if not apply:
                    fixed += 1
                    if fixed <= 5:
                        print(f"  [{n}] {title[:110]}\n       + {[GUB_NAME] + add}")
                    continue
                ids = [gid] + [by_name[a]["id"] for a in add]
                note = (f"{MARK}: {GUB_NAME}, {', '.join(add)} — уезд назван в заголовке, при внесении поле "
                        "осталось пустым из-за ошибки сопоставления названий в загрузчике.")
                old = fx.resend_rich_text((props.get("Примечания") or {}).get("rich_text", []))
                fx.api("PATCH", f"/pages/{pid}", {"properties": {
                    fx.PROP: {"relation": [{"id": i} for i in ids]},
                    "Примечания": {"rich_text": old + [{"type": "text", "text": {"content": (" " if old else "") + note}}]}}})
                fixed += 1
                f_out.write(json.dumps({"page_id": pid, "добавлено": [GUB_NAME] + add, "ids": ids, "было": [],
                                        "date": "2026-11-29"}, ensure_ascii=False) + "\n")
                f_out.flush()
            except Exception as exc:  # noqa: BLE001
                errors += 1
                print(f"  [{n}] ОШИБКА {pid}: {type(exc).__name__}: {exc}", flush=True)
            if n % 200 == 0:
                print(f"  обработано {n}/{len(todo)} | поправлено {fixed} | пропущено {skipped} | ошибок {errors}",
                      flush=True)
    finally:
        if f_out:
            f_out.close()
    print(f"{'' if apply else '(проба, первые 25) '}поправлено: {fixed} | пропущено: {skipped} | ошибок: {errors}")
    print("причины пропуска:", dict(why))


def verify() -> None:
    rows = [json.loads(x) for x in JOURNAL.open(encoding="utf-8") if x.strip()]
    res: Counter = Counter()
    for e in rows:
        p = fx.api("GET", f"/pages/{e['page_id']}")
        cur = {x["id"] for x in p["properties"][fx.PROP]["relation"]}
        note = "".join(x.get("plain_text", "") for x in p["properties"]["Примечания"]["rich_text"])
        ok = not p.get("in_trash") and set(e["ids"]) == cur and MARK in note
        res["ok" if ok else "расхождение"] += 1
        if not ok:
            print("  расхождение:", e["page_id"])
    ids = [e["page_id"] for e in rows]
    print(f"СВЕРКА ОПРОСОМ: {res.get('ok', 0)} из {len(rows)} верно; повторов page_id {len(ids) - len(set(ids))}; "
          f"итог {dict(res)}")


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
