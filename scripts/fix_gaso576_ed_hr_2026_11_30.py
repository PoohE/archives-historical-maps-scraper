"""ГАСО ф. 576 оп. 1: «Единица хранения» = порядковый номер описи (30.11.2026, решение владельца «да»).

Основание: скан описи (портал ГАСО), итог описи «налицо 650 единиц хранения», порядковые номера 1…648 подряд;
второй номер у дел — номер по делопроизводству. Выписка номеров со скана — `output/gaso576_opis1_scan_2026-11-30/read_*.txt`.
Сопоставление строки скана с записью каталога: та же страница описи (±1), заголовок похож (≥0.85), при нескольких
похожих — та, у которой один из номеров совпадает с номером каталога. Прежний номер, если он не порядковый,
сохраняется в «Примечаниях» как номер по делопроизводству (или как ошибочно прочитанный). Журнал по page id.

  python scripts/fix_gaso576_ed_hr_2026_11_30.py --dry-run | --apply | --verify
"""
import csv
import difflib
import glob
import json
import re
import sys

sys.path.insert(0, "scripts")
sys.stdout.reconfigure(encoding="utf-8")
csv.field_size_limit(10**9)
import fix_uezd_linkage_2026_11_29 as fx  # noqa: E402

D = "output/gaso576_opis1_scan_2026-11-30/"
J = "output/fix_gaso576_ed_hr_2026-11-30.jsonl"
PROP = "Единица хранения"
MARK = "Правка 30.11.2026: «Единица хранения» сверена со сканом описи"


def norm(s: str) -> str:
    return re.sub(r"[^а-яё0-9 ]", "", s.lower().replace("ё", "е"))


def clean(s: str) -> str:
    return s.replace("?", "").strip()


def build():
    scan = []
    for f in sorted(glob.glob(D + "read_*.txt")):
        for ln in open(f, encoding="utf-8"):
            p = [x.strip() for x in ln.split("|")]
            if len(p) >= 4:
                scan.append({"page": int(p[0].split()[0]), "n1": p[1], "n2": p[2], "t": p[3]})
    cat = {x["page_id"]: x for x in csv.DictReader(open("output/notion_catalog_20261129_121559_merged.csv", encoding="utf-8-sig", newline=""))
           if "Смоленской" in x["Архив хранения"] and x["Фонд"] == "576"}
    recs = [json.loads(line) for line in open("output/gaso_package_20261013/gaso_all_records.jsonl", encoding="utf-8")]
    acc = [r for r in recs if str(r.get("fund")) == "576" and r["gate"] == "принято"]
    by_title: dict[str, list[str]] = {}
    for pid, x in cat.items():
        by_title.setdefault(norm(x["Название источника"])[:120], []).append(pid)
    used, plan, problems = set(), [], []
    for r in acc:
        pids = [q for q in by_title.get(norm(r["zagolovok"])[:120], []) if q not in used]
        pids = [q for q in pids if cat[q][PROP] == str(r["n_delo"])] or pids
        if not pids:
            problems.append(("нет записи каталога", r["zagolovok"][:80]))
            continue
        pid = pids[0]
        used.add(pid)
        ed = cat[pid][PROP]
        tt = norm(r["zagolovok"])

        def sim(s, tt=tt):
            return difflib.SequenceMatcher(None, norm(s["t"]), tt[:len(norm(s["t"]))]).ratio()
        cands = [s for s in scan if abs(s["page"] - r["page"]) <= 1 and sim(s) >= 0.85]
        exact = [s for s in cands if ed in (clean(s["n1"]), clean(s["n2"]))]
        pick = exact or sorted(cands, key=lambda s: (s["page"] != r["page"], -sim(s)))
        if not pick:
            problems.append(("строка скана не найдена", f"{pid} стр.{r['page']} кат.{ed} {r['zagolovok'][:70]}"))
            continue
        s = pick[0]
        if "?" in s["n1"] or not clean(s["n1"]).isdigit():
            problems.append(("порядковый номер неуверенный", f"{pid} {s['n1']} {s['t'][:60]}"))
            continue
        plan.append({"page_id": pid, "было": ed, "стало": clean(s["n1"]), "второй": clean(s["n2"]),
                     "стр": s["page"], "заголовок": r["zagolovok"][:90]})
    return plan, problems


def note_for(e):
    if e["было"] == e["второй"]:
        why = f"прежнее значение {e['было']} — номер по делопроизводству (второй номер в строке описи)"
    else:
        why = f"прежнее значение «{e['было']}» — ошибка распознавания описи"
        if e["второй"] not in ("—", ""):
            why += f"; номер по делопроизводству — {e['второй']}"
    return (f"{MARK} (портал ГАСО, с. {e['стр']}): поставлен порядковый номер описи {e['стало']} — им в описи считаются "
            f"единицы хранения; {why}.")


def run(apply):
    plan, problems = build()
    change = [e for e in plan if e["было"] != e["стало"]]
    print(f"сопоставлено {len(plan)} из 173; менять {len(change)}; уже порядковый {len(plan) - len(change)}; проблем {len(problems)}")
    for p in problems:
        print("  ПРОБЛЕМА:", *p)
    for e in change[:: max(1, len(change) // 12)]:
        print(f"  стр.{e['стр']} {e['было']} → {e['стало']} (второй {e['второй']}) | {e['заголовок'][:60]}")
    if not apply:
        return
    done = {json.loads(x)["page_id"] for x in open(J, encoding="utf-8")} if glob.glob(J) else set()
    ok = err = 0
    with open(J, "a", encoding="utf-8", newline="\n") as f:
        for e in change:
            if e["page_id"] in done:
                continue
            try:
                pr = fx.api("GET", f"/pages/{e['page_id']}")["properties"]
                cur = "".join(x.get("plain_text", "") for x in pr[PROP]["rich_text"])
                if cur != e["было"]:
                    print("  живое значение изменилось, пропуск:", e["page_id"], cur)
                    continue
                old = fx.resend_rich_text(pr["Примечания"]["rich_text"])
                fx.api("PATCH", f"/pages/{e['page_id']}", {"properties": {
                    PROP: {"rich_text": [{"type": "text", "text": {"content": e["стало"]}}]},
                    "Примечания": {"rich_text": old + [{"type": "text", "text": {"content": (" " if old else "") + note_for(e)}}]}}})
                f.write(json.dumps({**e, "date": "2026-11-30"}, ensure_ascii=False) + "\n")
                f.flush()
                ok += 1
            except Exception as exc:  # noqa: BLE001
                err += 1
                print("  ОШИБКА", e["page_id"], type(exc).__name__, exc)
    print(f"поправлено {ok}, ошибок {err}")


def verify():
    rows = [json.loads(x) for x in open(J, encoding="utf-8") if x.strip()]
    good = 0
    for e in rows:
        pr = fx.api("GET", f"/pages/{e['page_id']}")["properties"]
        v = "".join(x.get("plain_text", "") for x in pr[PROP]["rich_text"])
        n = "".join(x.get("plain_text", "") for x in pr["Примечания"]["rich_text"])
        good += v == e["стало"] and MARK in n
    print(f"СВЕРКА ОПРОСОМ: {good} из {len(rows)} верно; повторов {len(rows) - len({e['page_id'] for e in rows})}")


if __name__ == "__main__":
    fx.TOKEN = fx.token()
    verify() if "--verify" in sys.argv else run("--apply" in sys.argv)
