"""Разбор четырёх записей «Ростовский уезд» (30.11.2026). Только добавление связей и примечаний; журнал по page id.

1. ПБ 1728468 «Указатель к межевой карте… Ростовского уезда» — по карточке ПБ: Стат. бюро Ярославского губ.
   земства, Ярославль, 1909 → Ростовский уезд + Ярославская губерния.
2. Картфонд РГО КМ-126, 1816, «…Таганрогского градоначальства и Ростовского уезда» — Ростов-на-Дону,
   Екатеринославская губерния; ярославский «Ростовский уезд» справочника НЕ ставится → Екатеринославская губерния.
3–4. ГАСО ф. 576 оп. 1 д. 265 и 1503 (Смоленская губернская посредническая комиссия) — в описи прочитано
   «Ростовского уезда», вероятно «Рославльского» (Волковичи — деревня Рославльского района). Поле не меняется
   (Смоленская губерния верна по фондообразователю), дописывается примечание о сверке со сканом.
"""
import json
import sys

sys.path.insert(0, "scripts")
sys.stdout.reconfigure(encoding="utf-8")
import fix_uezd_linkage_2026_11_29 as fx  # noqa: E402

fx.TOKEN = fx.token()
apply = "--apply" in sys.argv
terr, name_of = fx.load_territories()
J = "output/fix_rostov_4_2026-11-30.jsonl"
CHECK = ("Требует сверки 30.11.2026: в описи (распознано с изображения) прочитано «Ростовского уезда»; у Смоленской "
         "губернской посреднической комиссии такого уезда нет — вероятно, «Рославльского» ({why}). Сверить со сканом "
         "описи, с. {page}; уезд в «Охватываемую территорию» не ставится до сверки.")
PLAN = {
    "4210ba89-eabe-8198-8203-c2ef6a99cd91": (["Ростовский уезд", "Ярославская губерния"],
        "Правка 30.11.2026 (ручной разбор): добавлены Ростовский уезд, Ярославская губерния — по карточке ПБ: "
        "Стат. бюро Ярославского губ. земства, Ярославль, 1909."),
    "4150ba89-eabe-81e4-b7ff-f8b00c03564e": (["Екатеринославская губерния"],
        "Правка 30.11.2026 (ручной разбор): добавлена Екатеринославская губерния — Ростовский уезд здесь "
        "ростовский-на-Дону (при Таганрогском градоначальстве, 1816), не ярославский; уезда в справочнике нет."),
    "3fb0ba89-eabe-815e-ab01-c2bca6799e78": ([], CHECK.format(why="дача Вознесенская/Козловская", page=35)),
    "3fb0ba89-eabe-8112-9bd1-da2870bc5767": ([], CHECK.format(why="сельцо Волковичи есть в Рославльском районе", page=27)),
}
for pid, (add, note) in PLAN.items():
    p = fx.api("GET", f"/pages/{pid}")
    pr = p["properties"]
    cur = [x["id"] for x in pr[fx.PROP]["relation"]]
    old_note = "".join(x.get("plain_text", "") for x in pr["Примечания"]["rich_text"])
    if note[:30] in old_note:
        print("уже сделано:", pid)
        continue
    ids = [terr[a]["id"] for a in add if terr[a]["id"] not in cur]
    title = "".join(x.get("plain_text", "") for x in pr["Название источника"]["title"])
    print(pid, "|", title[:80], "| было:", [name_of.get(i) for i in cur], "| +", [name_of[i] for i in ids])
    if not apply:
        continue
    old = fx.resend_rich_text(pr["Примечания"]["rich_text"])
    props = {"Примечания": {"rich_text": old + [{"type": "text", "text": {"content": (" " if old else "") + note}}]}}
    if ids:
        props[fx.PROP] = {"relation": [{"id": i} for i in cur + ids]}
    fx.api("PATCH", f"/pages/{pid}", {"properties": props})
    pr2 = fx.api("GET", f"/pages/{pid}")["properties"]
    ok = set(cur + ids) == {x["id"] for x in pr2[fx.PROP]["relation"]} and note[:30] in "".join(
        x.get("plain_text", "") for x in pr2["Примечания"]["rich_text"])
    print("   сверка:", "верно" if ok else "РАСХОЖДЕНИЕ")
    with open(J, "a", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps({"page_id": pid, "было": [name_of.get(i) for i in cur], "добавлено": [name_of[i] for i in ids],
                            "примечание": note, "сверка": ok, "date": "2026-11-30"}, ensure_ascii=False) + "\n")
