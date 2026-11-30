"""ГАСО-Урал (кандидаты пакета 26.11): губерния в «Охватываемой территории» — по названию дела (30.11.2026).

Повод: выборка 50 записей показала, что «Пермская губерния» стоит по умолчанию, даже когда в названии другая
территория (Троицкий и Верхнеуральский уезды, станицы Оренбургского казачьего войска, Тургайская область…),
а у части записей поле пусто при прямом «Пермской губернии» в названии. Решение владельца: «исправь по названиям».

Правила (по ЖИВОМУ названию страницы):
  * признаки Пермской губернии — «перм…» и уезды/города Пермской губернии (Екатеринбург, Верхотурье, Камышлов,
    Ирбит, Шадринск, Красноуфимск, Кунгур, Оса, Оханск, Соликамск, Чердынь);
  * других губерний — Оренбургская (Оренбург, Троицкий/Верхнеуральский/Челябинский/Орский уезды, Миасс,
    станицы, казачье войско), Уфимская (Уфа, Златоуст, Мензелинск, Бирск), Вятская, Тобольская (Тобольск,
    Ишим, Тюмень, Курган), Тургайская область;
  * поле пусто и есть признак Пермской → ставим «Пермская губерния» (и другие найденные губернии);
  * стоит «Пермская губерния», признаков Пермской нет, есть другие → «Пермская губерния» снимается, ставятся
    найденные (если они есть в справочнике); «Пермский край» в регионах снимается, добавляется регион по месту,
    где он однозначен (Челябинская обл. — Троицк, Верхнеуральск, Челябинск, Миасс, Златоуст; Оренбургская —
    Оренбург, Орск; Башкортостан — Уфимская без Златоуста);
  * если в поле, кроме губернии, стоит уезд Пермской губернии — запись не трогаем (в отчёт).
Журнал с прежними значениями: output/fix_gaso_ural_territory_2026-11-30.jsonl.

  python scripts/fix_gaso_ural_territory_2026_11_30.py --dry-run | --apply | --verify
"""
import csv
import json
import re
import sys
from collections import Counter

sys.path.insert(0, "scripts")
sys.stdout.reconfigure(encoding="utf-8")
csv.field_size_limit(10**9)
import fix_uezd_linkage_2026_11_29 as fx  # noqa: E402
import fix_wrong_links_2026_11_30 as wl  # noqa: E402

J = "output/fix_gaso_ural_territory_2026-11-30.jsonl"
MARK = "Правка 30.11.2026: губерния в «Охватываемой территории» определена по названию дела"
PERM = re.compile(r"перм|екатеринбург|верхотур|камышлов|ирбит|шадрин|красноуфим|кунгур|осинск|оханск|соликам|чердын|"
                  r"тагил|ревд|невьянск|билимбаев|уткинск|бисерт|сысерт|березовск|верх-?исетск|полевск|кыштым|каслинск|"
                  r"алапаев|туринск|кушв|нижнетурин|верхотур|режевск|нейвинск|сылв|лысьв|чусов|добрянск|юговск|мотовилих", re.I)  # заводы и города Пермской губернии
GEO = r"\w*\s+(губ|уезд|обл|округ|горн|казен|завод|дач|крепост|станиц|линии)"
SIG = {
    "Оренбургская губерния": re.compile(r"оренбургск" + GEO + r"|оренбургск\w*\s+каз|троицк\w*\s+уезд|г(ор)?\.?\s*троицк|"
                                        r"верхнеуральск\w*\s+(уезд|станиц|крепост)|г\.?\s*верхнеуральск|челябинск\w*\s+уезд|"
                                        r"орск\w*\s+уезд|станиц|каз[а-я.]*\s*войск", re.I),
    "Уфимская губерния": re.compile(r"уфимск" + GEO + r"|златоуст" + GEO + r"|г\.?\s*златоуст|мензелинск\w*\s+уезд|бирск\w*\s+уезд", re.I),
    "Вятская губерния": re.compile(r"вятск" + GEO, re.I),
    "Тобольская губерния": re.compile(r"тобольск\w*\s+(губ|уезд)|ишимск\w*\s+уезд|тюменск\w*\s+уезд|курганск\w*\s+уезд", re.I),
    "Тургайская область": re.compile(r"тургайск\w*\s+(уезд|обл)|тургайской", re.I),
}
REG = [("Челябинская область", re.compile(r"троицк\w*\s+уезд|г(ор)?\.?\s*троицк|верхнеуральск|челябинск|миасс|златоуст", re.I)),
       ("Оренбургская область", re.compile(r"оренбург[а-я]*\s+(уезд|город)|г(ор)?\.?\s*оренбург|орск", re.I))]


def run(apply):
    terr, tname = fx.load_territories()
    reg = wl.load_regions()
    rname = {v: k for k, v in reg.items()}
    perm_uezd = {v["id"] for k, v in terr.items() if v["gub"] == "Пермская" and k != "Пермская губерния"}
    # отбор по слепку 29.11 (живое состояние перечитывается у каждой страницы); заполненные 29.11 — пропускаем
    filled = {json.loads(x)["page_id"] for x in open("output/fix_uezd_empty_gaso_ural_2026-11-29.jsonl", encoding="utf-8")}
    pid_list = []
    for x in csv.DictReader(open("output/notion_catalog_20261129_121559_merged.csv", encoding="utf-8-sig", newline="")):
        if x["Статус приёмки"] != "кандидат" or "Свердловской" not in x["Архив хранения"] or x["page_id"] in filled:
            continue
        t, terr_s = x["Название источника"], x["Охватываемая территория"]
        oth = any(rx.search(t) for rx in SIG.values())
        if (not terr_s and PERM.search(t)) or ("Пермская губерния" in terr_s and oth and not PERM.search(t)):
            pid_list.append(x["page_id"])
    print("к проверке по живому состоянию:", len(pid_list), flush=True)
    done = set()
    try:
        done = {json.loads(x)["page_id"] for x in open(J, encoding="utf-8") if x.strip()}
    except FileNotFoundError:
        pass
    stat, skip_samples, f_out = Counter(), [], (open(J, "a", encoding="utf-8", newline="\n") if apply else None)
    pg = terr["Пермская губерния"]["id"]
    try:
        for n, pid in enumerate(pid_list, 1):
            if pid in done:
                stat["уже в журнале"] += 1
                continue
            try:
                p = fx.api("GET", f"/pages/{pid}")
                pr = p["properties"]
                if (pr["Статус приёмки"].get("select") or {}).get("name") != "кандидат":
                    stat["не кандидат"] += 1
                    continue
                title = "".join(x.get("plain_text", "") for x in pr["Название источника"]["title"])
                t_cur = [x["id"] for x in pr[fx.PROP]["relation"]]
                r_cur = [x["id"] for x in pr["Современные регионы"]["relation"]]
                others = [g for g, rx in SIG.items() if rx.search(title)]
                has_perm = bool(PERM.search(title))
                t_new, r_new, kind = list(t_cur), list(r_cur), ""
                if not t_cur and has_perm:
                    t_new = [pg] + [terr[g]["id"] for g in others if g in terr]
                    kind = "пусто → Пермская"
                elif pg in t_cur and not has_perm and others:
                    if set(t_cur) & perm_uezd:
                        stat["пермский уезд в поле — не трогаем"] += 1
                        if len(skip_samples) < 5:
                            skip_samples.append(title[:100])
                        continue
                    t_new = [i for i in t_cur if i != pg] + [terr[g]["id"] for g in others if g in terr and terr[g]["id"] not in t_cur]
                    r_new = [i for i in r_cur if rname.get(i) != "Пермский край"]
                    for rn, rx in REG:
                        if rx.search(title) and reg[rn] not in r_new:
                            r_new.append(reg[rn])
                    if "Уфимская губерния" in others and not re.search(r"златоуст", title, re.I) and reg["Республика Башкортостан"] not in r_new:
                        r_new.append(reg["Республика Башкортостан"])
                    kind = "Пермская → " + ", ".join(others)
                else:
                    stat["без изменений"] += 1
                    continue
                stat[kind.split(" → ")[0] + (" → другие" if "→" in kind and kind != "пусто → Пермская" else "")] += 1
                before = {"терр": [tname.get(i, i) for i in t_cur], "рег": [rname.get(i, i) for i in r_cur]}
                after = {"терр": [tname.get(i, i) for i in t_new], "рег": [rname.get(i, i) for i in r_new]}
                if not apply:
                    if stat[kind.split(" → ")[0] + (" → другие" if "→" in kind and kind != "пусто → Пермская" else "")] <= 4:
                        print(f"  [{kind}] {title[:95]}\n      было {before} → стало {after}")
                    continue
                missing = [g for g in others if g not in terr]
                note = (f"{MARK}: было — {', '.join(before['терр']) or '—'}; стало — {', '.join(after['терр']) or '—'}"
                        + (f"; в справочнике нет: {', '.join(missing)}" if missing else "") + ".")
                old = fx.resend_rich_text(pr["Примечания"]["rich_text"])
                props = {fx.PROP: {"relation": [{"id": i} for i in t_new]},
                         "Примечания": {"rich_text": old + [{"type": "text", "text": {"content": (" " if old else "") + note}}]}}
                if r_new != r_cur:
                    props["Современные регионы"] = {"relation": [{"id": i} for i in r_new]}
                fx.api("PATCH", f"/pages/{pid}", {"properties": props})
                f_out.write(json.dumps({"page_id": pid, "вид": kind, "было": before, "стало": after, "terr_ids": t_new, "reg_ids": r_new,
                                        "date": "2026-11-30"}, ensure_ascii=False) + "\n")
                f_out.flush()
            except Exception as exc:  # noqa: BLE001
                stat["ошибка"] += 1
                print("  ОШИБКА", pid, type(exc).__name__, exc, flush=True)
            if n % 1000 == 0:
                print(f"  обработано {n}/{len(pid_list)} | {dict(stat)}", flush=True)
    finally:
        if f_out:
            f_out.close()
    print("итог:", dict(stat))
    for s in skip_samples:
        print("  не тронуто (пермский уезд):", s)


def verify():
    rows = [json.loads(x) for x in open(J, encoding="utf-8") if x.strip()]
    ok = 0
    for e in rows:
        pr = fx.api("GET", f"/pages/{e['page_id']}")["properties"]
        ok += ({x["id"] for x in pr[fx.PROP]["relation"]} == set(e["terr_ids"])
               and {x["id"] for x in pr["Современные регионы"]["relation"]} == set(e["reg_ids"]))
    print(f"СВЕРКА ОПРОСОМ: {ok} из {len(rows)} верно")


if __name__ == "__main__":
    fx.TOKEN = fx.token()
    verify() if "--verify" in sys.argv else run("--apply" in sys.argv)
