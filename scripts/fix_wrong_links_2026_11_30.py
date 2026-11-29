"""Снятие заведомо ошибочных связей (30.11.2026, решение владельца «да, убери»). Первое удаление значений.

A. «Современные регионы»: «Ярославская область», поставленная мостом из-за подстроки «ярослав» в слове
   «Малоярославец…» (список `output/malojaroslavets_region_2026-11-30.csv`, 471). Снимается, только если в живом
   заголовке нет другого слова, начинающегося на «ярослав». Остальные регионы сохраняются.
B. Губерния в «Охватываемой территории», взятая по месту хранения, а не по заголовку (ГАЯО хранит калужские
   планы и т. п.). Для каждой страницы — явное решение в FIX_B: что убрать, что добавить (территория и регион).
   Записи, где заголовок допускает два прочтения, сюда не входят.

У каждой страницы перечитывается живое состояние; прежние значения пишутся в журнал целиком (откат возможен),
в «Примечания» — строка о правке.

  python scripts/fix_wrong_links_2026_11_30.py --dry-run | --apply
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import fix_uezd_linkage_2026_11_29 as fx  # noqa: E402

OUT = ROOT / "output"
JOURNAL = OUT / "fix_wrong_links_2026-11-30.jsonl"
REG_DB = "6c6a3cfb-8d87-491e-8ce6-da7194bc857b"
REG = "Современные регионы"
MARK = "Правка 30.11.2026 (снятие ошибочной связи)"
YAR = re.compile(r"(?<![а-яё])ярослав", re.I)

# page_id → (убрать территории, добавить территории, убрать регионы, добавить регионы, обоснование)
FIX_B = {
    "3f20ba89-eabe-81fd-bb23-d5d9457a9008": (["Пермская губерния"], ["Ярославская губерния", "Ярославский уезд"],
                                             ["Пермский край"], ["Ярославская область"], "план дачи Ярославского уезда Ярославской губернии; хранится в ГАПК"),
    "3fb0ba89-eabe-815e-b9a7-c536800b3800": (["Смоленская губерния"], ["Пермская губерния", "Осинский уезд"],
                                             ["Смоленская область"], ["Пермский край"], "Бикбардинская волость Осинского уезда — Пермская губерния; хранится в ГАСО"),
    "3fc0ba89-eabe-819e-aa58-fc250937e671": (["Смоленская губерния"], ["Калужская губерния", "Медынский уезд"],
                                             ["Смоленская область"], ["Калужская область"], "деревня Михайловка Медынского уезда — Калужская губерния; хранится в ГАСО"),
    "3fd0ba89-eabe-8103-af2f-ddfdfa05a057": (["Ярославская губерния"], ["Калужская губерния", "Жиздринский уезд"],
                                             ["Ярославская область"], ["Калужская область"], "в заголовке «Жиздринского уезда Калужской губернии»; хранится в ГАЯО"),
    "3fd0ba89-eabe-81ad-83b7-c166399c4d00": (["Ярославская губерния"], ["Калужская губерния", "Калужский уезд"],
                                             ["Ярославская область"], ["Калужская область"], "в заголовке «Калужского уезда Калужской губернии»; хранится в ГАЯО"),
    "3ff0ba89-eabe-81f2-83b4-ef720a2e9008": (["Ярославская губерния"], ["Калужская губерния", "Боровский уезд", "Малоярославецкий уезд", "Тарусский уезд"],
                                             [], ["Калужская область"], "Боровский, Малоярославецкий, Тарусский уезды — Калужская губерния; «Ярославская» — из слова «Малоярославецкий»"),
    "4240ba89-eabe-810b-9ab3-e28160c6eebd": (["Пермская губерния"], ["Ярославская губерния", "Рыбинский уезд"],
                                             ["Пермский край"], ["Ярославская область"], "Череможская волость Рыбинского уезда — Ярославская губерния; хранится в ГАСО-Урал"),
}


def load_regions() -> dict[str, str]:
    out, cur = {}, None
    while True:
        body: dict = {"page_size": 100}
        if cur:
            body["start_cursor"] = cur
        res = fx.api("POST", f"/databases/{REG_DB}/query", body)
        for pg in res["results"]:
            tcol = next(v for v in pg["properties"].values() if v["type"] == "title")
            nm = "".join(x["plain_text"] for x in tcol["title"]).strip()
            if nm:
                out[nm] = pg["id"]
        if not res.get("has_more"):
            return out
        cur = res["next_cursor"]


def run(apply: bool) -> None:
    terr, terr_name = fx.load_territories()
    reg = load_regions()
    reg_name = {v: k for k, v in reg.items()}
    yid = reg["Ярославская область"]
    jobs = [("A", r["page_id"]) for r in csv.DictReader((OUT / "malojaroslavets_region_2026-11-30.csv").open(encoding="utf-8-sig"))]
    jobs += [("B", pid) for pid in FIX_B]
    done = ({json.loads(x)["page_id"] for x in JOURNAL.open(encoding="utf-8") if x.strip()} if JOURNAL.exists() else set())
    jobs = [j for j in jobs if j[1] not in done]
    print(f"к правке: A (регион) {sum(j[0] == 'A' for j in jobs)}, B (губерния) {sum(j[0] == 'B' for j in jobs)}; "
          f"уже в журнале {len(done)}")
    stat = {"ok": 0, "skip": 0, "err": 0}
    f_out = JOURNAL.open("a", encoding="utf-8", newline="\n") if apply else None
    try:
        for n, (kind, pid) in enumerate(jobs, 1):
            try:
                p = fx.api("GET", f"/pages/{pid}")
                pr = p["properties"]
                if p.get("in_trash") or pr[fx.PROP].get("has_more") or pr[REG].get("has_more"):
                    stat["skip"] += 1
                    continue
                title = "".join(x.get("plain_text", "") for x in pr["Название источника"]["title"])
                t_cur = [x["id"] for x in pr[fx.PROP]["relation"]]
                r_cur = [x["id"] for x in pr[REG]["relation"]]
                if kind == "A":
                    ygub = terr["Ярославская губерния"]["id"]
                    if (yid not in r_cur and ygub not in t_cur) or YAR.search(
                            title.replace("Малоярослав", "").replace("малоярослав", "")):
                        stat["skip"] += 1
                        continue
                    # та же ошибка дала у трёх записей и «Ярославскую губернию» в территории — снимается тоже
                    t_new, r_new = [i for i in t_cur if i != ygub], [i for i in r_cur if i != yid]
                    why = "«Ярославская область» стояла из-за слова «Малоярославец…» в заголовке (ошибка загрузчика)"
                else:
                    rm_t, add_t, rm_r, add_r, why = FIX_B[pid]
                    t_new = [i for i in t_cur if terr_name.get(i) not in rm_t]
                    t_new += [terr[a]["id"] for a in add_t if terr[a]["id"] not in t_new]
                    r_new = [i for i in r_cur if reg_name.get(i) not in rm_r]
                    r_new += [reg[a] for a in add_r if reg[a] not in r_new]
                if t_new == t_cur and r_new == r_cur:
                    stat["skip"] += 1
                    continue
                before = {"терр": [terr_name.get(i, i) for i in t_cur], "рег": [reg_name.get(i, i) for i in r_cur]}
                after = {"терр": [terr_name.get(i, i) for i in t_new], "рег": [reg_name.get(i, i) for i in r_new]}
                if not apply:
                    stat["ok"] += 1
                    if kind == "B" or stat["ok"] <= 3:
                        print(f"  {kind} {title[:90]}\n     было {before}\n     стало {after}")
                    continue
                note = (f"{MARK}: было — территория {', '.join(before['терр']) or '—'}; регионы "
                        f"{', '.join(before['рег']) or '—'}. Стало — территория {', '.join(after['терр']) or '—'}; "
                        f"регионы {', '.join(after['рег']) or '—'}. Причина: {why}.")
                old = fx.resend_rich_text((pr.get("Примечания") or {}).get("rich_text", []))
                fx.api("PATCH", f"/pages/{pid}", {"properties": {
                    fx.PROP: {"relation": [{"id": i} for i in t_new]},
                    REG: {"relation": [{"id": i} for i in r_new]},
                    "Примечания": {"rich_text": old + [{"type": "text", "text": {"content": (" " if old else "") + note}}]}}})
                stat["ok"] += 1
                f_out.write(json.dumps({"page_id": pid, "вид": kind, "было": before, "стало": after,
                                        "terr_ids": t_new, "reg_ids": r_new, "date": "2026-11-30"},
                                       ensure_ascii=False) + "\n")
                f_out.flush()
            except Exception as exc:  # noqa: BLE001
                stat["err"] += 1
                print(f"  ОШИБКА {pid}: {type(exc).__name__}: {exc}", flush=True)
            if n % 100 == 0:
                print(f"  обработано {n}/{len(jobs)} | {stat}", flush=True)
    finally:
        if f_out:
            f_out.close()
    print(f"{'' if apply else '(проба) '}итог: {stat}")


def verify() -> None:
    rows = [json.loads(x) for x in JOURNAL.open(encoding="utf-8") if x.strip()]
    ok = 0
    for e in rows:
        pr = fx.api("GET", f"/pages/{e['page_id']}")["properties"]
        t = {x["id"] for x in pr[fx.PROP]["relation"]}
        r = {x["id"] for x in pr[REG]["relation"]}
        note = "".join(x.get("plain_text", "") for x in pr["Примечания"]["rich_text"])
        good = t == set(e["terr_ids"]) and r == set(e["reg_ids"]) and MARK in note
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
