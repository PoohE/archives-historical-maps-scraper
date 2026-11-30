"""ГАСО ф. 237, 428, 814: «Единица хранения» — архивный номер по скану описи (30.11.2026, решение владельца «да»).

Берёт таблицы сверки (`output/gaso{237,428}_opis1_scan_2026-11-30/сверка_ед_хр_ф*.csv`,
`output/gaso814_check_2026-11-30/сверка_ед_хр_ф814.csv`), отбирает только надёжные замены:
итог «менять», сходство заголовка ≥ порога, номер без «?», новый номер не назначен двум записям.
Прежний номер сохраняется в «Примечаниях». У страницы перечитывается живое значение; журнал по page id.

  python scripts/fix_gaso_ed_hr_2026_11_30.py 237 --dry-run | --apply | --verify
"""
import collections
import csv
import json
import re
import sys

sys.path.insert(0, "scripts")
sys.stdout.reconfigure(encoding="utf-8")
import fix_uezd_linkage_2026_11_29 as fx  # noqa: E402

PROP = "Единица хранения"
MARK = "Правка 30.11.2026: «Единица хранения» сверена со сканом описи"
CFG = {
    "237": ("output/gaso237_opis1_scan_2026-11-30/сверка_ед_хр_ф237.csv", "архивный", 0.7,
            "поставлен архивный (карандашный) номер — им нумерует опись итоговая запись «1226 ед. хр. с № 1 по № 1227»"),
    "428": ("output/gaso428_opis1_scan_2026-11-30/сверка_ед_хр_ф428.csv", "обведённый", 0.75,
            "поставлен обведённый архивный номер — им нумерует опись итоговая запись «1317 дел с № 1 по № 1317»"),
    "814": ("output/gaso814_check_2026-11-30/сверка_ед_хр_ф814.csv", "скан", 0.85,
            "поставлен номер дела по описи; прежнее значение — ошибка распознавания"),
}


def num(s):
    m = re.match(r"\s*(\d+[а-д]?)", s or "")
    return m.group(1) if m else ""


def plan(fond):
    path, col, thr, why = CFG[fond]
    rows = list(csv.DictReader(open(path, encoding="utf-8-sig")))
    new_cnt = collections.Counter(num(r[col]) for r in rows if r.get("итог") in ("менять", "верно"))
    out, skip = [], collections.Counter()
    for r in rows:
        if r.get("итог") != "менять":
            continue
        new = num(r[col])
        if "?" in r[col] or not new:
            skip["номер неуверенный"] += 1
        elif float(r["сходство"]) < thr:
            skip["слабое сходство заголовка"] += 1
        elif new_cnt[new] > 1:
            skip["номер у нескольких записей"] += 1
        else:
            out.append({"page_id": r["page_id"], "было": r.get("ед_каталог", ""), "стало": new, "стр": r["стр"], "why": why})
    return out, skip


def run(fond, apply):
    jpath = f"output/fix_gaso{fond}_ed_hr_2026-11-30.jsonl"
    items, skip = plan(fond)
    done = set()
    try:
        done = {json.loads(x)["page_id"] for x in open(jpath, encoding="utf-8") if x.strip()}
    except FileNotFoundError:
        pass
    todo = [e for e in items if e["page_id"] not in done]
    print(f"ф.{fond}: к замене {len(items)} (уже в журнале {len(items) - len(todo)}); пропущено {dict(skip)}")
    if not apply:
        for e in todo[:: max(1, len(todo) // 8)]:
            print(f"   стр.{e['стр']}: {e['было']} → {e['стало']}")
        return
    ok = err = live = 0
    with open(jpath, "a", encoding="utf-8", newline="\n") as f:
        for e in todo:
            try:
                pr = fx.api("GET", f"/pages/{e['page_id']}")["properties"]
                cur = "".join(x.get("plain_text", "") for x in pr[PROP]["rich_text"])
                if cur != e["было"]:
                    live += 1
                    continue
                note = (f"{MARK} (ГАСО, ф. {fond}, с. {e['стр']}): {e['why']}. Прежнее значение — «{e['было']}».")
                old = fx.resend_rich_text(pr["Примечания"]["rich_text"])
                fx.api("PATCH", f"/pages/{e['page_id']}", {"properties": {
                    PROP: {"rich_text": [{"type": "text", "text": {"content": e["стало"]}}]},
                    "Примечания": {"rich_text": old + [{"type": "text", "text": {"content": (" " if old else "") + note}}]}}})
                f.write(json.dumps({**e, "фонд": fond, "date": "2026-11-30"}, ensure_ascii=False) + "\n")
                f.flush()
                ok += 1
            except Exception as exc:  # noqa: BLE001
                err += 1
                print("   ОШИБКА", e["page_id"], type(exc).__name__, exc)
    print(f"ф.{fond}: поправлено {ok}, живое значение изменилось {live}, ошибок {err}")


def verify(fond):
    rows = [json.loads(x) for x in open(f"output/fix_gaso{fond}_ed_hr_2026-11-30.jsonl", encoding="utf-8") if x.strip()]
    good = 0
    for e in rows:
        pr = fx.api("GET", f"/pages/{e['page_id']}")["properties"]
        v = "".join(x.get("plain_text", "") for x in pr[PROP]["rich_text"])
        n = "".join(x.get("plain_text", "") for x in pr["Примечания"]["rich_text"])
        good += v == e["стало"] and MARK in n
    print(f"ф.{fond} СВЕРКА ОПРОСОМ: {good} из {len(rows)} верно; повторов {len(rows) - len({e['page_id'] for e in rows})}")


if __name__ == "__main__":
    fond = sys.argv[1]
    fx.TOKEN = fx.token()
    verify(fond) if "--verify" in sys.argv else run(fond, "--apply" in sys.argv)
