"""Отклонение двух дублей, созданных при обрыве заливки (30.11.2026, решение владельца «да, отклони дубли»).
Дубль — запись, которой нет в журнале created_pages.jsonl; её двойник из журнала остаётся. Не удаляем: статус «отклонено»."""
import json
import sys

sys.path.insert(0, "scripts")
sys.stdout.reconfigure(encoding="utf-8")
import fix_uezd_linkage_2026_11_29 as fx  # noqa: E402

DUPES = {"4260ba89-eabe-81e7-93c1-daf10a9285fb": "4260ba89-eabe-81a9-8d54-de3ac4dfe19b",  # ГАКО ф. 60 оп. 1 д. 91
         "4240ba89-eabe-811a-a503-e01d9366a475": "4240ba89-eabe-81b9-8083-dd6c4b18f30b"}  # ГАСО-Урал ф. 24 оп. 1 д. 113
fx.TOKEN = fx.token()
for dup, keep in DUPES.items():
    pr = fx.api("GET", f"/pages/{dup}")["properties"]
    old_status = (pr["Статус приёмки"].get("select") or {}).get("name")
    note = (f"Правка 30.11.2026: отклонено как дубль записи {keep} (то же дело; страница создана повторно при обрыве "
            "заливки и не попала в журнал). Запись не удалена.")
    old = fx.resend_rich_text(pr["Примечания"]["rich_text"])
    fx.api("PATCH", f"/pages/{dup}", {"properties": {"Статус приёмки": {"select": {"name": "отклонено"}},
           "Примечания": {"rich_text": old + [{"type": "text", "text": {"content": (" " if old else "") + note}}]}}})
    got = (fx.api("GET", f"/pages/{dup}")["properties"]["Статус приёмки"].get("select") or {}).get("name")
    print(dup, old_status, "→", got)
    with open("output/fix_reject_upload_dupes_2026-11-30.jsonl", "a", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps({"page_id": dup, "двойник": keep, "было": old_status, "стало": got, "date": "2026-11-30"}, ensure_ascii=False) + "\n")
