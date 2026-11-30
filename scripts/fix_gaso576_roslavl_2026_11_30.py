"""ГАСО ф. 576 оп. 1: «Ростовского» → «Рославльского» по скану описи (30.11.2026, «сверь с. 27 и 35»).

Скан описи взят с портала ГАСО (opisView.jsf?id=476, PDF 66 с.), страницы 27 и 35 прочитаны глазами:
в обоих делах написано «Рославльского уезда». Распознавание описи 13.10.2026 прочло «Ростовского».
Правка: «Название источника» и «Описание» — замена слова; в «Охватываемую территорию» добавляется
«Рославльский уезд» (Смоленская губерния уже стоит); в «Примечания» — строка о сверке. Журнал по page id.

  python scripts/fix_gaso576_roslavl_2026_11_30.py --dry-run | --apply
"""
import json
import sys

sys.path.insert(0, "scripts")
sys.stdout.reconfigure(encoding="utf-8")
import fix_uezd_linkage_2026_11_29 as fx  # noqa: E402

fx.TOKEN = fx.token()
apply = "--apply" in sys.argv
terr, name_of = fx.load_territories()
UEZD = "Рославльский уезд"
if UEZD not in terr:
    sys.exit(f"нет в справочнике: {UEZD}; есть: {[n for n in terr if 'Росл' in n]}")
J = "output/fix_gaso576_roslavl_2026-11-30.jsonl"
PAGES = {"3fb0ba89-eabe-8112-9bd1-da2870bc5767": 27, "3fb0ba89-eabe-815e-ab01-c2bca6799e78": 35}


def fix_text(s: str) -> str:
    return s.replace("Ростовского уезда", "Рославльского уезда")


for pid, page in PAGES.items():
    p = fx.api("GET", f"/pages/{pid}")
    pr = p["properties"]
    title = "".join(x.get("plain_text", "") for x in pr["Название источника"]["title"])
    desc = "".join(x.get("plain_text", "") for x in pr["Описание"]["rich_text"])
    cur = [x["id"] for x in pr[fx.PROP]["relation"]]
    new_t, new_d = fix_text(title), fix_text(desc)
    add = [terr[UEZD]["id"]] if terr[UEZD]["id"] not in cur else []
    print(pid, "\n  было:", title, "\n  стало:", new_t, "\n  + территория:", [name_of[i] for i in add])
    if not apply or (new_t == title and not add):
        continue
    note = (f"Правка 30.11.2026: заголовок и описание сверены со сканом описи ф. 576 оп. 1, с. {page} (портал ГАСО) — "
            "в описи «Рославльского уезда», при распознавании прочитано «Ростовского»; добавлен Рославльский уезд.")
    old = fx.resend_rich_text(pr["Примечания"]["rich_text"])
    fx.api("PATCH", f"/pages/{pid}", {"properties": {
        "Название источника": {"title": [{"type": "text", "text": {"content": new_t}}]},
        "Описание": {"rich_text": [{"type": "text", "text": {"content": new_d}}]},
        fx.PROP: {"relation": [{"id": i} for i in cur + add]},
        "Примечания": {"rich_text": old + [{"type": "text", "text": {"content": (" " if old else "") + note}}]}}})
    pr2 = fx.api("GET", f"/pages/{pid}")["properties"]
    ok = ("".join(x.get("plain_text", "") for x in pr2["Название источника"]["title"]) == new_t
          and set(cur + add) == {x["id"] for x in pr2[fx.PROP]["relation"]})
    print("  сверка:", "верно" if ok else "РАСХОЖДЕНИЕ")
    with open(J, "a", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps({"page_id": pid, "было_название": title, "было_описание": desc, "стало_название": new_t,
                            "добавлено": [name_of[i] for i in add], "скан_с": page, "сверка": ok,
                            "date": "2026-11-30"}, ensure_ascii=False) + "\n")
