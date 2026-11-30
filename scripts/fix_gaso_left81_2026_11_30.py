"""ГАСО: правка оставшихся записей по ручной сверке со сканом (ответы агентов, 30.11.2026).

Вход: output/gaso_left81_task.tsv + output/gaso_left81_answer_{237_428,814}.tsv (уверенность «да»).
Проверка перед правкой: новый номер не занят другой записью того же фонда (по живому каталогу после
правок 30.11 — слепок + журналы), кроме фонда 814, где одно дело допустимо на несколько записей.
Журнал output/fix_gaso_left81_2026-11-30.jsonl; прежний номер — в «Примечаниях».

  python scripts/fix_gaso_left81_2026_11_30.py <файл_ответов> --dry-run | --apply | --verify
"""
import collections
import csv
import json
import re
import sys

sys.path.insert(0, "scripts")
sys.stdout.reconfigure(encoding="utf-8")
csv.field_size_limit(10**9)
import fix_uezd_linkage_2026_11_29 as fx  # noqa: E402

PROP = "Единица хранения"
J = "output/fix_gaso_left81_2026-11-30.jsonl"
MARK = "Правка 30.11.2026: «Единица хранения» сверена со сканом описи вручную"


def current_numbers():
    cur = {x["page_id"]: (x["Фонд"], x[PROP]) for x in csv.DictReader(open(
        "output/notion_catalog_20261129_121559_merged.csv", encoding="utf-8-sig", newline=""))
        if "Смоленской" in x["Архив хранения"] and x["Фонд"] in ("237", "428", "814")}
    for f in ("237", "428", "814"):
        for line in open(f"output/fix_gaso{f}_ed_hr_2026-11-30.jsonl", encoding="utf-8"):
            e = json.loads(line)
            cur[e["page_id"]] = (f, e["стало"])
    return cur


def main():
    ans_path = sys.argv[1]
    task = {r["page_id"]: r for r in csv.DictReader(open("output/gaso_left81_task.tsv", encoding="utf-8"), delimiter="\t")}
    ans = [r for r in csv.DictReader(open(ans_path, encoding="utf-8"), delimiter="\t")]
    if "--verify" in sys.argv:
        rows = [json.loads(x) for x in open(J, encoding="utf-8") if x.strip()]
        fx.TOKEN = fx.token()
        good = sum("".join(t.get("plain_text", "") for t in fx.api("GET", f"/pages/{e['page_id']}")["properties"][PROP]["rich_text"]) == e["стало"] for e in rows)
        print(f"СВЕРКА ОПРОСОМ: {good} из {len(rows)} верно")
        return
    cur = current_numbers()
    used = collections.defaultdict(set)
    for pid, (f, n) in cur.items():
        used[(f, n)].add(pid)
    plan, skip = [], []
    for a in ans:
        pid = a["page_id"].strip()
        t = task[pid]
        fond = t["фонд"]
        key = [k for k in a if k.startswith("архивный") or k.startswith("номер_дела")][0]
        new = (a[key] or "").strip()
        m = re.match(r"\d+[а-д]?$", new)
        if a["уверенность"].strip() != "да" or not m:
            skip.append((fond, pid, "не уверено: " + a.get("почему", "")[:80]))
            continue
        others = used[(fond, new)] - {pid}
        if others and fond != "814":
            skip.append((fond, pid, f"номер {new} уже у другой записи {sorted(others)[0]}"))
            continue
        old = cur.get(pid, (fond, t["номер_в_каталоге"]))[1]
        if old == new:
            skip.append((fond, pid, "уже верно"))
            continue
        plan.append({"page_id": pid, "фонд": fond, "было": old, "стало": new, "стр": t["стр"], "почему": a.get("почему", "")[:200]})
    print(f"к правке {len(plan)}; пропуск {len(skip)}")
    for s in skip:
        print("  пропуск:", *s)
    for e in plan:
        print(f"  ф.{e['фонд']} стр.{e['стр']}: {e['было']} → {e['стало']}")
    if "--apply" not in sys.argv:
        return
    fx.TOKEN = fx.token()
    with open(J, "a", encoding="utf-8", newline="\n") as f:
        for e in plan:
            pr = fx.api("GET", f"/pages/{e['page_id']}")["properties"]
            live = "".join(x.get("plain_text", "") for x in pr[PROP]["rich_text"])
            if live != e["было"]:
                print("  живое значение другое, пропуск:", e["page_id"], live)
                continue
            note = f"{MARK} (ГАСО, ф. {e['фонд']}, с. {e['стр']}): поставлен архивный номер описи. Прежнее значение — «{e['было']}»."
            old = fx.resend_rich_text(pr["Примечания"]["rich_text"])
            fx.api("PATCH", f"/pages/{e['page_id']}", {"properties": {
                PROP: {"rich_text": [{"type": "text", "text": {"content": e["стало"]}}]},
                "Примечания": {"rich_text": old + [{"type": "text", "text": {"content": (" " if old else "") + note}}]}}})
            f.write(json.dumps({**e, "date": "2026-11-30"}, ensure_ascii=False) + "\n")
            f.flush()
    print("записано")


if __name__ == "__main__":
    main()
