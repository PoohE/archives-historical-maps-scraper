"""ГАКО (кандидаты пакета 27.11): переносы в названиях и уезд по тексту дела (30.11.2026, решение владельца).

1. «Название источника» и «Описание»: склейка переносов строк, оставшихся от распознавания рукописной описи
   («Гера-сима» → «Герасима»), мягкие переносы убираются; настоящие составные слова сохраняются
   (правило — scripts/gako_dehyphen_rule.py).
2. «Охватываемая территория» по уезду, названному в тексте дела (после склейки):
   * в поле нет уезда, в тексте назван калужский уезд → уезд добавляется;
   * в тексте уезд другой губернии (Можайский, Верейский → Московская; Алексинский → Тульская), а своего
     калужского уезда в тексте нет → калужские губерния и уезд снимаются, ставится губерния из текста;
     «Калужская область» в регионах меняется на Московскую/Тульскую;
   * в тексте упразднённый уезд (Воротынский, Оболенский, — упразднены в 1777 г.; «Воронежского» —
     ошибка чтения «Воротынского»), а уезд в поле — его преемник: связи не меняются, в «Примечания»
     дописывается «в описи — бывш. … уезд».
Варианты написания приводятся к справочнику (Мещевский → Мещовский и т. п.).
Журнал с прежними значениями: output/fix_gako_hyphen_uezd_2026-11-30.jsonl.

  python scripts/fix_gako_hyphen_uezd_2026_11_30.py --dry-run | --apply | --verify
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
from gako_dehyphen_rule import dehyphen  # noqa: E402

J = "output/fix_gako_hyphen_uezd_2026-11-30.jsonl"
MARK = "Правка 30.11.2026 (ГАКО: переносы и уезд по тексту дела)"
KALUGA = {  # основа слова в тексте → уезд справочника
    "мещов": "Мещовский уезд", "мещев": "Мещовский уезд", "перемы": "Перемышльский уезд", "малоя": "Малоярославецкий уезд",
    "тарус": "Тарусский уезд", "боров": "Боровский уезд", "медын": "Медынский уезд", "мидын": "Медынский уезд",
    "мосал": "Мосальский уезд", "козел": "Козельский уезд", "козль": "Козельский уезд", "жиздр": "Жиздринский уезд",
    "лихви": "Лихвинский уезд", "калуж": "Калужский уезд", "серпе": "Серпейский уезд (до реформы)",
}
OTHER = {"можай": ("Московская губерния", "Московская область"), "верей": ("Московская губерния", "Московская область"),
         "алекс": ("Тульская губерния", "Тульская область")}
FORMER = {"ворот": "Воротынский", "ворон": "Воротынский", "оболе": "Оболенский"}
UEZD_RX = re.compile(r"([А-ЯЁ][а-яё]+)\s+(?:уезд|у\.)")


def plan_one(title, t_names, terr):
    """→ (добавить, снять, регион_снять, регион_добавить, пометка)"""
    found = [w.lower().replace("ё", "е")[:5] for w in UEZD_RX.findall(title)]
    kal = [KALUGA[k] for k in found if k in KALUGA]
    oth = [OTHER[k] for k in found if k in OTHER]
    former = sorted({FORMER[k] for k in found if k in FORMER})
    has_uezd = [n for n in t_names if n in terr and terr[n]["gub"] == "Калужская" and n != "Калужская губерния"]
    add, rm, r_rm, r_add, note = [], [], [], [], ""
    if oth and not kal:
        gub, reg = oth[0]
        rm = [n for n in t_names if n == "Калужская губерния" or n in has_uezd]
        add = [gub]
        r_rm, r_add = ["Калужская область"], [reg]
    elif kal and not has_uezd:
        add = [u for u in dict.fromkeys(kal) if u not in t_names]
    if former and not kal:
        note = "в описи — бывш. " + ", ".join(f"{f} уезд" for f in former) + " (упразднён в 1777 г.)"
    return add, rm, r_rm, r_add, note


def run(apply):
    terr, tname = fx.load_territories()
    reg = wl.load_regions()
    rname = {v: k for k, v in reg.items()}
    pids = [x["page_id"] for x in csv.DictReader(open("output/notion_catalog_20261129_121559_merged.csv", encoding="utf-8-sig", newline=""))
            if x["Статус приёмки"] == "кандидат" and "Калужской" in x["Архив хранения"]]
    try:
        done = {json.loads(x)["page_id"] for x in open(J, encoding="utf-8") if x.strip()}
    except FileNotFoundError:
        done = set()
    stat = Counter()
    f_out = open(J, "a", encoding="utf-8", newline="\n") if apply else None
    shown = Counter()
    try:
        for n, pid in enumerate(pids, 1):
            if pid in done:
                continue
            try:
                pr = fx.api("GET", f"/pages/{pid}")["properties"]
                if (pr["Статус приёмки"].get("select") or {}).get("name") != "кандидат":
                    stat["не кандидат"] += 1
                    continue
                title = "".join(x.get("plain_text", "") for x in pr["Название источника"]["title"])
                desc = "".join(x.get("plain_text", "") for x in pr["Описание"]["rich_text"])
                t_cur = [x["id"] for x in pr[fx.PROP]["relation"]]
                r_cur = [x["id"] for x in pr["Современные регионы"]["relation"]]
                nt, nd = dehyphen(title), dehyphen(desc)
                add, rm, r_rm, r_add, note = plan_one(nt, [tname.get(i, "") for i in t_cur], terr)
                t_new = [i for i in t_cur if tname.get(i) not in rm] + [terr[a]["id"] for a in add if terr[a]["id"] not in t_cur]
                r_new = [i for i in r_cur if rname.get(i) not in r_rm] + [reg[r] for r in r_add if reg[r] not in r_cur]
                kinds = [k for k, v in (("переносы", nt != title), ("уезд добавлен", bool(add) and not rm),
                                        ("другая губерния", bool(rm)), ("бывш. уезд", bool(note))) if v]
                if not kinds:
                    stat["без изменений"] += 1
                    continue
                for k in kinds:
                    stat[k] += 1
                if not apply:
                    for k in kinds:
                        if shown[k] < 3:
                            shown[k] += 1
                            print(f"  [{k}] {title[:90]}\n      → {nt[:90]} | +{add} −{rm} {note}")
                    continue
                parts = []
                if nt != title:
                    parts.append("склеены переносы строк в названии (остались от распознавания описи)")
                if add or rm:
                    parts.append(f"территория по тексту дела: было {', '.join(tname.get(i, i) for i in t_cur)}; стало "
                                 f"{', '.join(tname.get(i, i) for i in t_new)}")
                if note:
                    parts.append(note)
                old_note = fx.resend_rich_text(pr["Примечания"]["rich_text"])
                props = {"Примечания": {"rich_text": old_note + [{"type": "text", "text": {"content": (" " if old_note else "")
                                                                                                    + f"{MARK}: " + "; ".join(parts) + "."}}]}}
                if nt != title:
                    props["Название источника"] = {"title": [{"type": "text", "text": {"content": nt}}]}
                if nd != desc:
                    props["Описание"] = {"rich_text": [{"type": "text", "text": {"content": nd}}]}
                if t_new != t_cur:
                    props[fx.PROP] = {"relation": [{"id": i} for i in t_new]}
                if r_new != r_cur:
                    props["Современные регионы"] = {"relation": [{"id": i} for i in r_new]}
                fx.api("PATCH", f"/pages/{pid}", {"properties": props})
                f_out.write(json.dumps({"page_id": pid, "виды": kinds, "было_название": title, "стало_название": nt,
                                        "было_описание": desc, "terr_было": [tname.get(i, i) for i in t_cur], "terr_ids": t_new,
                                        "reg_было": [rname.get(i, i) for i in r_cur], "reg_ids": r_new, "date": "2026-11-30"},
                                       ensure_ascii=False) + "\n")
                f_out.flush()
            except Exception as exc:  # noqa: BLE001
                stat["ошибка"] += 1
                print("  ОШИБКА", pid, type(exc).__name__, exc, flush=True)
            if n % 500 == 0:
                print(f"  обработано {n}/{len(pids)} | {dict(stat)}", flush=True)
    finally:
        if f_out:
            f_out.close()
    print("итог:", dict(stat), flush=True)


def verify():
    rows = [json.loads(x) for x in open(J, encoding="utf-8") if x.strip()]
    ok = 0
    for e in rows:
        pr = fx.api("GET", f"/pages/{e['page_id']}")["properties"]
        t = "".join(x.get("plain_text", "") for x in pr["Название источника"]["title"])
        ok += (t == e["стало_название"] and {x["id"] for x in pr[fx.PROP]["relation"]} == set(e["terr_ids"])
               and {x["id"] for x in pr["Современные регионы"]["relation"]} == set(e["reg_ids"]))
    print(f"СВЕРКА ОПРОСОМ: {ok} из {len(rows)} верно")


if __name__ == "__main__":
    fx.TOKEN = fx.token()
    verify() if "--verify" in sys.argv else run("--apply" in sys.argv)
