"""Удаление (в корзину Notion) всех записей «Статус приёмки» = отклонено — решение владельца 01.12.2026.

Владелец 01.12.2026: «удали все что отклонено» → «3 649 записей со статусом «отклонено» в каталоге Notion».
Это меняет правило проекта «не удалять, отсев — статусом» (DECISIONS 01.12). Обучающая ценность отсева
сохраняется ВНЕ каталога, до удаления:
  * полная копия каждой записи (все поля из слепка 01.12) — `output/rejected_archive_2026-12-01/full.jsonl`
    (+ копия в папку данных статьи рядом с `текущий.*`);
  * короткий реестр для git — `reference_sets/rejected_archive_2026-12-01.csv` (page_id, название, архив, ссылка,
    год, причина из «Примечаний»).
Удаление — PATCH archived=true (корзина Notion, восстановимо 30 дней); журнал page_id, возобновляемо.

  python scripts/archive_rejected_2026_12_01.py backup
  python scripts/archive_rejected_2026_12_01.py apply [--max N]
  python scripts/archive_rejected_2026_12_01.py verify
"""
import argparse
import csv
import glob
import json
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import fix_uezd_linkage_2026_11_29 as fx  # noqa: E402

DB = "5ead971c-b9bd-4bc2-90d8-73d0841b1f93"
W = ROOT / "output" / "rejected_archive_2026-12-01"
FULL, IDS, J = W / "full.jsonl", W / "ids.json", W / "archived.jsonl"
SHORT = ROOT / "reference_sets" / "rejected_archive_2026-12-01.csv"
STABLE = Path(r"D:\Dropbox\Project\Pooh\19 Каталогизация исторических источников России"
              r"\Представленность исторических картографических источников\данные")


def live_rejected() -> list[str]:
    body = {"page_size": 100, "filter": {"property": "Статус приёмки", "select": {"equals": "отклонено"}}}
    ids = []
    while True:
        r = fx.api("POST", f"/databases/{DB}/query", body)
        ids += [p["id"] for p in r["results"]]
        if not r.get("has_more"):
            return ids
        body["start_cursor"] = r["next_cursor"]


def backup() -> None:
    W.mkdir(parents=True, exist_ok=True)
    fx.TOKEN = fx.token()
    base = sorted(glob.glob(str(ROOT / "output/notion_catalog_*_merged_baseline.jsonl")))[-1]
    snap = [json.loads(x) for x in open(base, encoding="utf-8")]
    # 01.12: запрос по фильтру вернул 3 085 из 3 649 — 569 живых «отклонено» он не отдал. Берём объединение
    # слепка и запроса; статус каждой записи всё равно перепроверяется перед удалением (apply).
    ids = sorted(set(live_rejected()) | {r["page_id"] for r in snap if (r["fields"].get("Статус приёмки") or "") == "отклонено"})
    IDS.write_text(json.dumps(ids), encoding="utf-8")
    want = set(ids)
    got = set()
    with FULL.open("w", encoding="utf-8", newline="\n") as f:
        for ln in open(base, encoding="utf-8"):
            r = json.loads(ln)
            if r["page_id"] in want:
                f.write(ln if ln.endswith("\n") else ln + "\n")
                got.add(r["page_id"])
    csv.field_size_limit(10**9)
    mcsv = base.replace("_merged_baseline.jsonl", "_merged.csv")
    with SHORT.open("w", encoding="utf-8-sig", newline="") as fo:
        w = csv.writer(fo)
        w.writerow(["page_id", "Название источника", "Архив хранения", "Ссылка на онлайн-архив", "Год создания (нижняя)",
                    "Фонд", "Опись", "Единица хранения", "Причина (из «Примечаний»)"])
        for x in csv.DictReader(open(mcsv, encoding="utf-8-sig")):
            if x["page_id"] in want:
                note = x.get("Примечания", "")
                reason = " | ".join(re.findall(r"[^.]*отклон[^.]*\.", note, re.I)[-2:]) or note[-300:]
                w.writerow([x["page_id"], x["Название источника"], x["Архив хранения"], x["Ссылка на онлайн-архив"],
                            x["Год создания (нижняя)"], x.get("Фонд", ""), x.get("Опись", ""), x.get("Единица хранения", ""),
                            reason.strip()])
    if STABLE.exists():
        shutil.copyfile(FULL, STABLE / "отклонённые_удалены_2026-12-01.jsonl")
    print(f"отклонено в живой базе: {len(ids)}; полных копий из слепка: {len(got)}; без копии: {len(want - got)}")
    if want - got:
        print("  нет в слепке (созданы/отклонены после него):", sorted(want - got)[:10])


def apply(mx: int) -> None:
    fx.TOKEN = fx.token()
    ids = json.loads(IDS.read_text(encoding="utf-8"))
    have_full = {json.loads(x)["page_id"] for x in FULL.open(encoding="utf-8")}
    done = {json.loads(x)["page_id"] for x in J.open(encoding="utf-8")} if J.exists() else set()
    todo = [i for i in ids if i not in done and i in have_full][: mx or None]
    print(f"к удалению {len(todo)} (уже {len(done)} из {len(ids)}; без копии пропущено {len(set(ids) - have_full)})", flush=True)
    with J.open("a", encoding="utf-8", newline="\n") as f:
        for n, pid in enumerate(todo, 1):
            try:
                pr = fx.api("GET", f"/pages/{pid}")
                st = (pr["properties"]["Статус приёмки"].get("select") or {}).get("name")
                if st != "отклонено":
                    print("  пропуск — статус уже не «отклонено»:", pid, st)
                    continue
                fx.api("PATCH", f"/pages/{pid}", {"archived": True})
                f.write(json.dumps({"page_id": pid, "date": "2026-12-01"}) + "\n")
                f.flush()
            except Exception as exc:  # noqa: BLE001
                print("  ОШИБКА", pid, type(exc).__name__, exc, flush=True)
            if n % 500 == 0:
                print(f"  {n}/{len(todo)}", flush=True)


def verify() -> None:
    """Опрос каждой страницы из списка: удалена (в корзине) или ещё живая. Запросу по фильтру не верим."""
    fx.TOKEN = fx.token()
    ids = json.loads(IDS.read_text(encoding="utf-8"))
    trash = alive_rej = other = 0
    for pid in ids:
        p = fx.api("GET", f"/pages/{pid}")
        if p.get("in_trash") or p.get("archived"):
            trash += 1
        elif (p["properties"]["Статус приёмки"].get("select") or {}).get("name") == "отклонено":
            alive_rej += 1
        else:
            other += 1
    print(f"СВЕРКА ОПРОСОМ: из {len(ids)} — в корзине {trash}, живых «отклонено» {alive_rej}, сменили статус {other}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["backup", "apply", "verify"])
    ap.add_argument("--max", type=int, default=0)
    a = ap.parse_args()
    {"backup": backup, "apply": lambda: apply(a.max), "verify": verify}[a.cmd]()
