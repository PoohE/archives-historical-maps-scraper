"""Приёмка 65 карточек остатка улова и возврат двух ирбитских записей в «принято» (30.11.2026).

Решение владельца 30.11.2026: «да, переводи в принято и верни ирбитские».
  * 65 записей пакета `output/upload_2026-11-30-ulov` (отбор: гейт по описанию + модель + ручной просмотр);
  * 2 копии «Краткого географического описания и обзора хозяйства Ирбитского округа» (1923–1924),
    оставшиеся «отклонено» по старой границе 1917 г.; граница с 24.11.2026 — по 1941 г., третья копия (РГБ)
    возвращена 24.11.
Журнал: output/accept_ulov65_irbit_2026-11-30.jsonl; сверка опросом — в конце прогона.

  python scripts/accept_ulov65_irbit_2026_11_30.py
"""
import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import fix_uezd_linkage_2026_11_29 as fx  # noqa: E402

J = ROOT / "output" / "accept_ulov65_irbit_2026-11-30.jsonl"
IRBIT_URLS = ("elib.uraic.ru/handle/123456789/12759", "prlib.ru/item/1679873")
MARK_U = "Приёмка 30.11.2026: статус «кандидат» → «принято» (решение владельца после отбора и просмотра)."
MARK_I = ("Пересмотр 30.11.2026: возвращено «принято» — отклонено по старой границе 1917 г., "
          "граница с 24.11.2026 — по 1941 г. включительно (решение владельца).")


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    fx.TOKEN = fx.token()
    todo = [(json.loads(x)["page_id"], "кандидат", MARK_U)
            for x in open(ROOT / "output/upload_2026-11-30-ulov/review_run/created_pages.jsonl", encoding="utf-8")]
    csv.field_size_limit(10**9)
    for x in csv.DictReader(open(ROOT / "output/notion_catalog_20261129_121559_merged.csv", encoding="utf-8-sig")):
        if any(u in x.get("Ссылка на онлайн-архив", "") for u in IRBIT_URLS):
            todo.append((x["page_id"], "отклонено", MARK_I))
    done = {json.loads(x)["page_id"] for x in J.open(encoding="utf-8")} if J.exists() else set()
    print(f"к переводу {len(todo)} (ирбитских {sum(t[1] == 'отклонено' for t in todo)})")
    with J.open("a", encoding="utf-8", newline="\n") as f:
        for pid, was, mark in todo:
            if pid in done:
                continue
            pr = fx.api("GET", f"/pages/{pid}")["properties"]
            cur = (pr["Статус приёмки"].get("select") or {}).get("name")
            if cur != was:
                print("  пропуск — статус не тот:", pid, cur)
                continue
            old = fx.resend_rich_text(pr["Примечания"]["rich_text"])
            fx.api("PATCH", f"/pages/{pid}", {"properties": {
                "Статус приёмки": {"select": {"name": "принято"}},
                "Примечания": {"rich_text": old + [{"type": "text", "text": {"content": (" " if old else "") + mark}}]}}})
            f.write(json.dumps({"page_id": pid, "было": was, "стало": "принято", "date": "2026-11-30"}, ensure_ascii=False) + "\n")
            f.flush()
    rows = [json.loads(x) for x in J.open(encoding="utf-8")]
    ok = sum((fx.api("GET", f"/pages/{e['page_id']}")["properties"]["Статус приёмки"].get("select") or {}).get("name") == "принято"
             for e in rows)
    print(f"СВЕРКА ОПРОСОМ: {ok} из {len(rows)} — «принято»")


if __name__ == "__main__":
    main()
