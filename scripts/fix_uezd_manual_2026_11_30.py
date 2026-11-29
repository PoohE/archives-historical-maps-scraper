"""Ручной разбор остатка привязки уездов (30.11.2026, «разбери оставшиеся 40 и 159»).

Только ДОБАВЛЕНИЕ связей в «Охватываемую территорию», решение по каждой группе — в PLAN ниже.
Записи с неверной губернией в поле (нужна замена, то есть удаление связи) здесь не правятся —
они выводятся списком для решения владельца.

  python scripts/fix_uezd_manual_2026_11_30.py --dry-run | --apply
  python scripts/verify_journal_chunked.py output/fix_uezd_manual_2026-11-30.jsonl --mark "Правка 30.11.2026 (ручной разбор)"
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import fix_uezd_linkage_2026_11_29 as fx  # noqa: E402

OUT = ROOT / "output"
JOURNAL = OUT / "fix_uezd_manual_2026-11-30.jsonl"
REVIEW = OUT / "fix_uezd_manual_2026-11-30_на_решение.csv"
MARK = "Правка 30.11.2026 (ручной разбор)"
# Справочник относит уезд к нынешнему региону, а исторически он был в другой губернии — губернию НЕ добавляем.
HIST_OTHER_GUB = {"Юхновский": "Смоленская (1776–1929)", "Переславский уезд": "Владимирская (1778–1929)"}
# Документы XVII в. и ранее — губерний ещё нет, добавляем только уезд.
EARLY = re.compile(r"\b1[56]\d\d\b|XVII\s*в|писцов", re.I)
# Заведомо неверная губерния в поле: (page_id-префикс не нужен) — признак: губерния поля противоречит заголовку.
NEVER = {"4210ba89-eabe-8198-8203-c2ef6a99cd91"}  # «Указатель к межевой карте… Ростовского уезда» — какой Ростов, не ясно


def plan(by_name):
    items, review = [], []
    # 1) 40 записей с пустым полем, отсеянных правилом 30.11
    for r in csv.DictReader((OUT / "fix_uezd_empty_rest_2026-11-30_не_правлено.csv").open(encoding="utf-8-sig")):
        t, nm, pid = r["заголовок"], r["уезд"], r["page_id"]
        if pid in NEVER or "Таганрог" in t:
            review.append({**r, "решение": "не правим: одноимённый уезд, губерния не определяется"})
            continue
        add = [nm]
        gub = by_name[nm]["gub"]
        if "Московской губернии" in t:
            add.append("Московская губерния")
        elif not EARLY.search(t):
            add.append(f"{gub} губерния")
        if "Костромской губерни" in t:
            add.append("Костромская губерния")
        if "Тверской губерни" in t:
            add.append("Тверская губерния")
        items.append({"page_id": pid, "add": add, "group": "пустое поле (40)", "title": t})
    # 2) 159 записей, где в поле нет губернии уезда
    for r in csv.DictReader(fx.AUDIT.open(encoding="utf-8-sig", newline="")):
        have = [x.strip() for x in r[fx.PROP].split(";") if x.strip()]
        if not have:
            continue
        t = r["Название источника"]
        for nm in [x.strip() for x in r["уезды из заголовка, которых нет в поле"].split(";") if x.strip()]:
            u = by_name.get(nm)
            if not u or not u["gub"] or f"{u['gub']} губерния" in have:
                continue
            gubs_in_field = [h for h in have if h.endswith("губерния")]
            if nm in HIST_OTHER_GUB:
                items.append({"page_id": r["page_id"], "add": [nm], "group": f"{nm}: губерния исторически "
                              f"{HIST_OTHER_GUB[nm]}", "title": t})
            elif gubs_in_field:
                review.append({"page_id": r["page_id"], "архив": r["Архив хранения"], "заголовок": t, "уезд": nm,
                               "причина": f"в поле {', '.join(gubs_in_field)}",
                               "решение": "на решение владельца: губерния в поле противоречит заголовку"})
            elif "Московской губернии" in t:
                items.append({"page_id": r["page_id"], "add": [nm], "group": "уезд в составе Московской губ. (XVIII в.)",
                              "title": t})
            else:
                items.append({"page_id": r["page_id"], "add": [nm, f"{u['gub']} губерния"],
                              "group": "в поле только уезды/«Европейская Россия»", "title": t})
    # слить по странице
    merged: dict[str, dict] = {}
    for it in items:
        m = merged.setdefault(it["page_id"], {"page_id": it["page_id"], "add": [], "groups": set(), "title": it["title"]})
        m["add"] += [a for a in it["add"] if a not in m["add"]]
        m["groups"].add(it["group"])
    return list(merged.values()), review


def run(apply: bool) -> None:
    by_name, name_of = fx.load_territories()
    todo, review = plan(by_name)
    bad = {a for c in todo for a in c["add"] if a not in by_name}
    if bad:
        sys.exit(f"нет в справочнике: {bad}")
    with REVIEW.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["page_id", "архив", "заголовок", "уезд", "причина", "решение"])
        w.writeheader()
        w.writerows(review)
    done = ({json.loads(x)["page_id"] for x in JOURNAL.open(encoding="utf-8") if x.strip()}
            if JOURNAL.exists() else set())
    todo = [c for c in todo if c["page_id"] not in done]
    print(f"к правке страниц: {len(todo)}; на решение владельца: {len(review)} → {REVIEW.name}")
    print("группы:", dict(Counter(g for c in todo for g in c["groups"])))
    if not apply:
        for c in todo[:: max(1, len(todo) // 12)]:
            print(f"  + {c['add']} | {c['title'][:110]}")
    fixed = skipped = errors = 0
    f_out = JOURNAL.open("a", encoding="utf-8", newline="\n") if apply else None
    try:
        for c in todo:
            pid = c["page_id"]
            try:
                p = fx.api("GET", f"/pages/{pid}")
                props = p["properties"]
                rel = props[fx.PROP]
                if p.get("in_trash") or rel.get("has_more"):
                    skipped += 1
                    continue
                cur = [x["id"] for x in rel["relation"]]
                add_ids = [by_name[a]["id"] for a in c["add"] if by_name[a]["id"] not in cur]
                if not add_ids:
                    skipped += 1
                    continue
                if not apply:
                    fixed += 1
                    continue
                names = [name_of[i] for i in add_ids]
                note = (f"{MARK}: в «Охватываемую территорию» добавлено {', '.join(names)} — названо в заголовке, "
                        "при внесении не привязалось. Прежние территории сохранены.")
                old = fx.resend_rich_text((props.get("Примечания") or {}).get("rich_text", []))
                fx.api("PATCH", f"/pages/{pid}", {"properties": {
                    fx.PROP: {"relation": [{"id": i} for i in cur + add_ids]},
                    "Примечания": {"rich_text": old + [{"type": "text", "text": {"content": (" " if old else "") + note}}]}}})
                fixed += 1
                f_out.write(json.dumps({"page_id": pid, "добавлено": names, "ids": add_ids,
                                        "было": [name_of.get(i, i) for i in cur], "date": "2026-11-30"},
                                       ensure_ascii=False) + "\n")
                f_out.flush()
            except Exception as exc:  # noqa: BLE001
                errors += 1
                print(f"  ОШИБКА {pid}: {type(exc).__name__}: {exc}", flush=True)
    finally:
        if f_out:
            f_out.close()
    print(f"{'' if apply else '(проба, живое состояние прочитано у всех) '}поправлено: {fixed} | "
          f"пропущено: {skipped} | ошибок: {errors}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--dry-run", action="store_true")
    g.add_argument("--apply", action="store_true")
    a = ap.parse_args()
    fx.TOKEN = fx.token()
    run(a.apply)
