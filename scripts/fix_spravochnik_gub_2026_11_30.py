"""Справочник «Территории»: поле «Губерния» у Юхновского и Переславского уездов — историческая губерния (решение владельца 30.11.2026)."""
import json, sys
sys.path.insert(0, "scripts")
sys.stdout.reconfigure(encoding="utf-8")
import fix_uezd_linkage_2026_11_29 as fx
fx.TOKEN = fx.token()
apply = "--apply" in sys.argv
by_name, _ = fx.load_territories()
db = fx.api("GET", f"/databases/{fx.TERR_DB_ID}")
print("варианты поля «Губерния»:", [o["name"] for o in db["properties"]["Губерния"]["select"]["options"]][:80])
for nm, new in [("Юхновский", "Смоленская"), ("Переславский уезд", "Владимирская")]:
    pid = by_name[nm]["id"]
    p = fx.api("GET", f"/pages/{pid}")
    old = (p["properties"]["Губерния"].get("select") or {}).get("name")
    print(nm, pid, "было:", old, "→", new, "| прочие поля:", [k for k in p["properties"]])
    if apply and old != new:
        oldn = fx.resend_rich_text(p["properties"]["Примечания"]["rich_text"])
        note = (f"Правка 30.11.2026: «Губерния» {old} → {new} — историческая губерния уезда (решение владельца); "
                "прежнее значение указывало нынешний регион.")
        fx.api("PATCH", f"/pages/{pid}", {"properties": {"Губерния": {"select": {"name": new}},
               "Примечания": {"rich_text": oldn + [{"type": "text", "text": {"content": (" " if oldn else "") + note}}]}}})
        got = (fx.api("GET", f"/pages/{pid}")["properties"]["Губерния"].get("select") or {}).get("name")
        with open("output/fix_spravochnik_gub_2026-11-30.jsonl", "a", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps({"page_id": pid, "название": nm, "было": old, "стало": got, "date": "2026-11-30"}, ensure_ascii=False) + "\n")
        print("   сверка:", got)
