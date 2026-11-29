"""Пустая «Охватываемая территория» вне ГАСО-Урал: губерния + уезд из заголовка (30.11.2026, решение владельца).

Строки аудита (`audit_uezd_linkage_2026_11_29.py`) с пустым полем, кроме ГАСО-Урал (сделан отдельно).
Уезд справочника относится к губернии X. Ставим «X губерния» + уезд, только если:
  * в заголовке названа губерния X («…Ярославской губернии»), ЛИБО запись из регионального фонда губернии X
    (ГАЯО → Ярославская, ПГКБ/СОУНБ → Пермская, ГАСО Смоленск → Смоленская, ГАКО → Калужская);
  * и в заголовке НЕ названа другая губерния, область или градоначальство (одноимённые уезды: «Ростовский
    уезд» Таганрогского градоначальства ≠ Ростовский уезд Ярославской губернии).
Остальное — в отчёт, не правится. Живое состояние перечитывается; поле должно быть пусто. Журнал по page id.

  python scripts/fix_uezd_empty_rest_2026_11_30.py --dry-run | --apply | --report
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

tr = fx.tr
JOURNAL = ROOT / "output" / "fix_uezd_empty_rest_2026-11-30.jsonl"
SKIPPED = ROOT / "output" / "fix_uezd_empty_rest_2026-11-30_не_правлено.csv"
MARK = "Правка 30.11.2026: «Охватываемая территория» заполнена"
REGIONAL = {"ГАЯО": "Ярославская", "ПГКБ": "Пермская", "СОУНБ": "Пермская",
            "Государственный архив Смоленской области": "Смоленская", "ГАКО": "Калужская"}
GUB_RE = re.compile(r"([А-ЯЁ][а-яё\-]+)(?:ой|ая|ую|ей)\s+(губерни|област|градоначальств|наместничеств)", re.I)


def region_of_archive(arch: str) -> str:
    return next((g for k, g in REGIONAL.items() if k in arch), "")


def decide(title: str, arch: str, gub: str) -> str:
    """'' — можно; иначе причина отказа."""
    named = {m.group(1).lower()[:5] for m in GUB_RE.finditer(title)}
    other = {n for n in named if n != gub.lower()[:5]}
    if other:
        return "в заголовке другая губерния/область"
    if gub.lower()[:5] in named or region_of_archive(arch) == gub:
        return ""
    return "губерния не названа и фонд не региональный"


def candidates(by_name):
    out, skip = [], []
    for r in csv.DictReader(fx.AUDIT.open(encoding="utf-8-sig", newline="")):
        if r[fx.PROP].strip() or "ГАСО-Урал" in r["Архив хранения"]:
            continue
        title, arch = r["Название источника"], r["Архив хранения"]
        groups: dict[str, list[str]] = {}
        for nm in [x.strip() for x in r["уезды из заголовка, которых нет в поле"].split(";") if x.strip()]:
            t = by_name.get(nm)
            why = "уезда нет в справочнике/без губернии" if not t or not t["gub"] else decide(title, arch, t["gub"])
            if why:
                skip.append({"page_id": r["page_id"], "архив": arch, "заголовок": title, "уезд": nm, "причина": why})
            else:
                groups.setdefault(t["gub"], []).append(nm)
        if groups:
            out.append({"page_id": r["page_id"], "arch": arch, "groups": groups})
    return out, skip


def run(apply: bool) -> None:
    by_name, _ = fx.load_territories()
    cand, skip = candidates(by_name)
    with SKIPPED.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["page_id", "архив", "заголовок", "уезд", "причина"])
        w.writeheader()
        w.writerows(skip)
    done = ({json.loads(x)["page_id"] for x in JOURNAL.open(encoding="utf-8") if x.strip()}
            if JOURNAL.exists() else set())
    todo = [c for c in cand if c["page_id"] not in done]
    print(f"к правке записей: {len(cand)} (уже в журнале {len(cand) - len(todo)}); не правим уездов: {len(skip)} "
          f"→ {SKIPPED.name}")
    print("не правим, причины:", dict(Counter(s["причина"] for s in skip)))
    print("по архивам:", dict(Counter(c["arch"][:30] for c in todo).most_common()))
    print("по губерниям:", dict(Counter(g for c in todo for g in c["groups"])))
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
                    why["страницы нет"] += 1
                    continue
                props = p["properties"]
                if (props.get(fx.PROP) or {}).get("relation"):
                    skipped += 1
                    why["поле уже не пусто"] += 1
                    continue
                title = "".join(x.get("plain_text", "") for x in props["Название источника"]["title"])
                stems = {tr.stem(x) for x in tr.territory_names(title, tr.is_rgada(title, ""))}
                names: list[str] = []
                for gub, uezds in c["groups"].items():
                    keep = [u for u in uezds if tr.stem(u.split()[0]) in stems]
                    if keep:
                        names += [f"{gub} губерния"] + keep
                if not names:
                    skipped += 1
                    why["заголовок изменился"] += 1
                    continue
                if not apply:
                    fixed += 1
                    if fixed <= 8:
                        print(f"  {c['arch'][:18]} | {title[:100]}\n       + {names}")
                    continue
                ids = [by_name[x]["id"] for x in names]
                note = (f"{MARK}: {', '.join(names)} — уезд назван в заголовке, при внесении поле осталось пустым "
                        "из-за ошибки сопоставления названий в загрузчике.")
                old = fx.resend_rich_text((props.get("Примечания") or {}).get("rich_text", []))
                fx.api("PATCH", f"/pages/{pid}", {"properties": {
                    fx.PROP: {"relation": [{"id": i} for i in ids]},
                    "Примечания": {"rich_text": old + [{"type": "text", "text": {"content": (" " if old else "") + note}}]}}})
                fixed += 1
                f_out.write(json.dumps({"page_id": pid, "добавлено": names, "ids": ids, "было": [],
                                        "архив": c["arch"], "date": "2026-11-30"}, ensure_ascii=False) + "\n")
                f_out.flush()
            except Exception as exc:  # noqa: BLE001
                errors += 1
                print(f"  ОШИБКА {pid}: {type(exc).__name__}: {exc}", flush=True)
            if n % 100 == 0:
                print(f"  обработано {n}/{len(todo)} | поправлено {fixed} | ошибок {errors}", flush=True)
    finally:
        if f_out:
            f_out.close()
    print(f"{'' if apply else '(проба) '}поправлено: {fixed} | пропущено: {skipped} | ошибок: {errors}; {dict(why)}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--dry-run", action="store_true")
    g.add_argument("--apply", action="store_true")
    a = ap.parse_args()
    fx.TOKEN = fx.token()
    run(a.apply)
