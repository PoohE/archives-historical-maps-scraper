"""Очередь пачек правок каталога (Notion) — переносная версия для Винки, 25.11.2026.

Запуск:  python run_queue.py
Нужен файл .env с NOTION_TOKEN рядом со скриптом (кладёт владелец).
Возобновляемо: по журналам fixes/*.journal.jsonl уже записанное не пишется повторно.
Итоги — queue.log рядом со скриптом.
"""
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
BATCHES = ["batch17_gaso814_uezd", "batch17b_gaso814_vne_skoupa", "batch11v_gub_po_nazvaniyu", "batch18_gayo_a2",
           "batch20_gpib_psz", "batch21_plany_gorodov_otkl", "batch22_masshtab_istochnik",
           "batch23_masshtab_lit_skan", "batch19_goskatalog_derzhatel"]

if not (HERE / ".env").exists():
    # Винки, 25.11.2026: токен уже лежит в локальном ~/.secrets/claude.env — в Dropbox его не кладём
    from dotenv import load_dotenv
    load_dotenv(Path.home() / ".secrets" / "claude.env")
    if not __import__("os").environ.get("NOTION_TOKEN"):
        sys.exit("Нет NOTION_TOKEN ни в .env рядом со скриптом, ни в ~/.secrets/claude.env.")
with (HERE / "queue.log").open("a", encoding="utf-8") as log:
    for b in BATCHES:
        print("==", b, flush=True)
        r = subprocess.run([sys.executable, str(HERE / "fix_batch.py"), str(HERE / "fixes" / f"{b}_2026-11-24.csv"),
                            str(HERE / "notion_catalog_20261123_231257_relations.json")],
                           capture_output=True, text=True, encoding="utf-8", env={**__import__("os").environ, "PYTHONIOENCODING": "utf-8"})
        last = ((r.stdout or "") + (r.stderr or "")).strip().splitlines()[-1:] or ["(пусто)"]
        line = f"== {b}\n{last[0][:1500]}\n"
        print(line, flush=True)
        log.write(line)
        log.flush()
    print("ОЧЕРЕДЬ ПРАВОК ЗАВЕРШЕНА")
    log.write("ОЧЕРЕДЬ ПРАВОК ЗАВЕРШЕНА\n")
