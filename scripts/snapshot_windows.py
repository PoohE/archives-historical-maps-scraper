"""Слепок каталога окнами created_time + склейка (01.12.2026; правило второго раза после 29.11).

Полная выгрузка одним заходом идёт больше часа, и 29.11 её сняла система по нехватке памяти. Здесь каталог
выгружается окнами (`notion_catalog_export.py --start/--end`), каждое окно — отдельный процесс; готовые окна
отмечаются в `output/snapshot_<дата>/done.json`, поэтому после обрыва повторный запуск продолжает с места.
В конце — склейка (`merge_catalog_exports.py`) и копия склеенного слепка в стабильное место `данные/текущий.*`
(выгрузка окна перезаписывает `текущий.*` неполным файлом — грабля 29.11).

  python scripts/snapshot_windows.py            # все окна + склейка
"""
import json
import shutil
import subprocess
import sys
import time
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "output"
STATE = OUT / f"snapshot_{date.today():%Y-%m-%d}" / "done.json"
STABLE = Path(r"D:\Dropbox\Project\Pooh\19 Каталогизация исторических источников России"
              r"\Представленность исторических картографических источников в федеральных "
              r"и региональных архивах и библиотеках\данные")
#: ⚠️ границы окна — либо обе без часового пояса, либо обе с ним: export делит окно пополам и падает на
#: «can't subtract offset-naive and offset-aware datetimes» (01.12.2026, окно 3)
WINDOWS = [("", "2026-09-25"), ("2026-09-25", "2026-10-12"),
           ("2026-10-12T00:00:00+00:00", "2026-10-20T03:43:30+00:00"),
           ("2026-10-20T03:43:30+00:00", "2026-11-20T00:00:00+00:00"), ("2026-11-20T00:00:00+00:00", "")]


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    STATE.parent.mkdir(parents=True, exist_ok=True)
    done = json.loads(STATE.read_text(encoding="utf-8")) if STATE.exists() else {}
    for s, e in WINDOWS:
        key = f"{s}|{e}"
        if key in done:
            print("окно уже выгружено:", key, "→", done[key], flush=True)
            continue
        before = set(OUT.glob("notion_catalog_*.csv"))
        args = [sys.executable, "-u", str(ROOT / "scripts/notion_catalog_export.py")]
        if s:
            args += ["--start", s]
        if e:
            args += ["--end", e]
        t0 = time.time()
        print(f"=== окно {key}", flush=True)
        r = subprocess.run(args, cwd=ROOT)
        new = sorted(set(OUT.glob("notion_catalog_*.csv")) - before)
        new = [p for p in new if "_merged" not in p.name]
        if r.returncode != 0 or not new:
            sys.exit(f"окно {key} не выгрузилось (код {r.returncode})")
        done[key] = new[-1].name
        STATE.write_text(json.dumps(done, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"   готово за {time.time() - t0:.0f} с → {new[-1].name}", flush=True)
    parts = [str(OUT / done[f"{s}|{e}"]) for s, e in WINDOWS]
    subprocess.run([sys.executable, str(ROOT / "scripts/merge_catalog_exports.py"), *parts], cwd=ROOT, check=True)
    stem = parts[-1][:-4]
    for suf, name in (("_merged.csv", "текущий.csv"), ("_merged_baseline.jsonl", "текущий_baseline.jsonl"),
                      ("_merged_relations.json", "текущий_relations.json")):
        src = Path(stem + suf)
        if src.exists() and STABLE.exists():
            shutil.copyfile(src, STABLE / name)
    print("СЛЕПОК:", stem + "_merged.csv", flush=True)


if __name__ == "__main__":
    main()
