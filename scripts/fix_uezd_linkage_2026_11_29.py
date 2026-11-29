"""Дозапись уезда в «Охватываемую территорию» (29.11.2026, решение владельца).

Повод: мост не находил уезд из заголовка (стем «боров» против «боровский уезд» в индексе),
поэтому у части записей в поле стоит только губерния. Список — выход
`audit_uezd_linkage_2026_11_29.py`. Здесь правятся только записи, где губерния этого уезда
в поле УЖЕ стоит (одноимённые уезды чужих губерний так отсекаются); записи с пустым полем
не трогаются — их разбирают отдельно.

Правка — только добавление связи: у страницы перечитывается ЖИВОЕ состояние, к имеющимся
территориям дописывается уезд, остальное сохраняется. В «Примечания» дописывается строка
о правке. Журнал по page id, прогон возобновляемый.

  python scripts/fix_uezd_linkage_2026_11_29.py --dry-run
  python scripts/fix_uezd_linkage_2026_11_29.py --apply
  python scripts/fix_uezd_linkage_2026_11_29.py --verify
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import sys
import time
import urllib.error
import urllib.request
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts" / "modules"))
import territory_resolve as tr  # noqa: E402

AUDIT = ROOT / "output" / "audit_uezd_linkage_2026-11-29.csv"
JOURNAL = ROOT / "output" / "fix_uezd_linkage_2026-11-29.jsonl"
TERR_DB_ID = "3920ba89-eabe-81a2-86a2-d50d1bfee1c0"
PROP = "Охватываемая территория"
MARK = "Правка 29.11.2026: в «Охватываемую территорию» добавлен"
TOKEN_FILES = [Path.home() / ".secrets" / "claude.env",
               Path(r"D:\Yandex.Disk\History&Geography\БД\Каталогизация\.env")]


def token() -> str:
    if os.environ.get("NOTION_TOKEN"):
        return os.environ["NOTION_TOKEN"]
    for f in TOKEN_FILES:
        if f.exists():
            for ln in f.read_text(encoding="utf-8", errors="replace").splitlines():
                if ln.strip().startswith("NOTION_TOKEN") and "=" in ln:
                    v = ln.split("=", 1)[1].strip().strip('"').strip("'")
                    if v:
                        return v
    sys.exit("NOTION_TOKEN не найден")


TOKEN = ""


def api(method: str, path: str, body: dict | None = None, tries: int = 6) -> dict:
    last: Exception | None = None
    for attempt in range(tries):
        req = urllib.request.Request(
            f"https://api.notion.com/v1{path}", data=json.dumps(body).encode() if body is not None else None,
            method=method, headers={"Authorization": f"Bearer {TOKEN}", "Notion-Version": "2022-06-28",
                                    "Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=90) as r:
                return json.loads(r.read())
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return {"_missing": True}
            if e.code != 429 and e.code < 500:
                raise RuntimeError(f"HTTP {e.code}: {e.read().decode()[:300]}") from e
            last = e
        except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
            last = e
        time.sleep(2 * (attempt + 1))
    raise RuntimeError(f"Notion не ответил за {tries} попыток: {last}")


def load_territories() -> tuple[dict[str, dict], dict[str, str]]:
    """→ (название → {id, gub}), (id → название)."""
    by_name, name_of, cur = {}, {}, None
    while True:
        body: dict = {"page_size": 100}
        if cur:
            body["start_cursor"] = cur
        res = api("POST", f"/databases/{TERR_DB_ID}/query", body)
        for pg in res["results"]:
            pr = pg["properties"]
            nm = "".join(x["plain_text"] for x in pr["Название"]["title"]).strip()
            if nm:
                gub = ((pr.get("Губерния") or {}).get("select") or {}).get("name", "")
                by_name[nm] = {"id": pg["id"], "gub": gub.strip()}
                name_of[pg["id"]] = nm
        if not res.get("has_more"):
            return by_name, name_of
        cur = res["next_cursor"]


def resend_rich_text(items: list[dict]) -> list[dict]:
    """Имеющееся примечание — как есть (со ссылками и оформлением), без служебных полей ответа."""
    out = []
    for it in items:
        t = it.get("type")
        if t and t in it:
            new = {"type": t, t: it[t]}
            if it.get("annotations"):
                new["annotations"] = it["annotations"]
            out.append(new)
    return out


def candidates(by_name: dict[str, dict]) -> tuple[list[dict], Counter]:
    """Строки аудита, где губерния недостающего уезда уже стоит в поле."""
    why_skip: Counter = Counter()
    out = []
    for r in csv.DictReader(AUDIT.open(encoding="utf-8-sig", newline="")):
        field = r[PROP]
        have = [t.strip() for t in field.split(";") if t.strip()]
        add = []
        for nm in [x.strip() for x in r["уезды из заголовка, которых нет в поле"].split(";") if x.strip()]:
            t = by_name.get(nm)
            if not t:
                why_skip["уезда нет в живом справочнике"] += 1
            elif not t["gub"]:
                why_skip["у уезда в справочнике не указана губерния"] += 1
            elif f"{t['gub']} губерния".lower() not in [h.lower() for h in have]:
                why_skip["пусто" if not have else "губерния этого уезда в поле не стоит"] += 1
            else:
                add.append(nm)
        if add:
            out.append({"page_id": r["page_id"], "add": add, "arch": r["Архив хранения"],
                        "title": r["Название источника"]})
    return out, why_skip


def run(apply: bool) -> None:
    by_name, name_of = load_territories()
    cand, why_skip = candidates(by_name)
    done = ({json.loads(x)["page_id"] for x in JOURNAL.open(encoding="utf-8") if x.strip()}
            if JOURNAL.exists() else set())
    todo = [c for c in cand if c["page_id"] not in done]
    print(f"справочник территорий: {len(by_name)}; кандидатов: {len(cand)}; "
          f"уже в журнале: {len(cand) - len(todo)}; к правке: {len(todo)}")
    print("не берём (уездов):", dict(why_skip))
    print("по архивам:", dict(Counter(c["arch"][:40] for c in todo).most_common(10)))
    if not apply:
        todo = todo[:25]  # проба: живое состояние читается у первых 25
    fixed = skipped = errors = 0
    why = Counter()
    f_out = JOURNAL.open("a", encoding="utf-8", newline="\n") if apply else None
    try:
        for n, c in enumerate(todo, 1):
            pid = c["page_id"]
            try:
                p = api("GET", f"/pages/{pid}")
                if p.get("_missing") or p.get("in_trash") or p.get("archived"):
                    skipped += 1
                    why["страницы нет/в корзине"] += 1
                    continue
                props = p["properties"]
                rel = props.get(PROP) or {}
                if rel.get("has_more"):
                    skipped += 1
                    why["связей больше 25 — не трогаем"] += 1
                    continue
                cur = [x["id"] for x in rel.get("relation", [])]
                cur_names = [name_of.get(i, "") for i in cur]
                title = "".join(x.get("plain_text", "") for x in props["Название источника"]["title"])
                add = []
                for nm in c["add"]:
                    t = by_name[nm]
                    names = tr.territory_names(title, tr.is_rgada(title, ""))
                    if t["id"] in cur:
                        why["уезд уже стоит"] += 1
                    elif f"{t['gub']} губерния" not in cur_names:
                        why["губерния в живой записи не стоит"] += 1
                    elif tr.stem(nm.split()[0]) not in {tr.stem(x) for x in names}:
                        why["заголовок изменился"] += 1
                    else:
                        add.append(nm)
                if not add:
                    skipped += 1
                    continue
                if not apply:
                    fixed += 1
                    if fixed <= 6:
                        print(f"  [{n}] {c['arch'][:25]} | {title[:90]}\n       было: {cur_names} + {add}")
                    continue
                note = (f"{MARK} {', '.join(add)}: уезд назван в заголовке, при внесении не привязался "
                        "из-за ошибки сопоставления названий в загрузчике. Прежние территории сохранены.")
                old = resend_rich_text((props.get("Примечания") or {}).get("rich_text", []))
                new_rt = old + [{"type": "text", "text": {"content": (" " if old else "") + note}}]
                api("PATCH", f"/pages/{pid}", {"properties": {
                    PROP: {"relation": [{"id": i} for i in cur + [by_name[a]["id"] for a in add]]},
                    "Примечания": {"rich_text": new_rt}}})
                fixed += 1
                f_out.write(json.dumps({"page_id": pid, "добавлено": add, "ids": [by_name[a]["id"] for a in add],
                                        "было": cur_names, "архив": c["arch"], "date": "2026-11-29"},
                                       ensure_ascii=False) + "\n")
                f_out.flush()
            except Exception as exc:  # noqa: BLE001
                errors += 1
                print(f"  [{n}] ОШИБКА {pid}: {type(exc).__name__}: {exc}", flush=True)
            if n % 100 == 0:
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
        p = api("GET", f"/pages/{e['page_id']}")
        if p.get("_missing") or p.get("in_trash"):
            res["нет страницы"] += 1
            continue
        cur = {x["id"] for x in p["properties"][PROP]["relation"]}
        note = "".join(x.get("plain_text", "") for x in p["properties"]["Примечания"]["rich_text"])
        ok = set(e["ids"]) <= cur and MARK in note
        res["ok" if ok else "расхождение"] += 1
        if not ok:
            print("  расхождение:", e["page_id"])
    ids = [e["page_id"] for e in rows]
    print(f"СВЕРКА ОПРОСОМ: {res.get('ok', 0)} из {len(rows)} верно; повторов page_id в журнале "
          f"{len(ids) - len(set(ids))}; итог {dict(res)}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--dry-run", action="store_true")
    g.add_argument("--apply", action="store_true")
    g.add_argument("--verify", action="store_true")
    ap.add_argument("--journal", default="", help="свой файл журнала (второй и следующие заходы)")
    a = ap.parse_args()
    if a.journal:
        JOURNAL = Path(a.journal)
    TOKEN = token()
    if a.verify:
        verify()
    else:
        run(a.apply)
