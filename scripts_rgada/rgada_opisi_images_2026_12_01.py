"""РГАДА, первая очередь распознавания описей (решение Алейникова 01.12.2026, переданное владельцем):
ф. 1355, 1357, 1356 целиком и ф. 1354 по описям четырёх губерний. Скачивание образов страниц описей.

Образы: `rgada.info/poisk/index2.php?str=<код>` → список `/opisi2/<код>/NNNN.jpg`. Кладём в локальную папку
C:\\arch\\output\\rgada_opisi\\<код>\\ (не Я.Диск). Возобновляемо: скачанное не перекачивается.

  python scripts_rgada/rgada_opisi_images_2026_12_01.py plan      # перечень описей и страниц → targets.json
  python scripts_rgada/rgada_opisi_images_2026_12_01.py download
"""
import json
import re
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "output" / "rgada_poisk"
DST = Path(r"C:\arch\output\rgada_opisi")
TARGETS = ROOT / "output" / "rgada_opisi_2026-12-01" / "targets.json"
HOST = "http://rgada.info"
UA = {"User-Agent": "Mozilla/5.0 (research catalog client)"}
OUR = re.compile("Калужск|Пермск|Смоленск|Ярославск")


def get(url: str, tries: int = 4) -> bytes:
    for i in range(tries):
        try:
            return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=90).read()
        except Exception:  # noqa: BLE001
            time.sleep(5 * (i + 1))
    raise RuntimeError(f"не отвечает: {url}")


def plan() -> None:
    tg = []
    for f in ("1355", "1357", "1356", "1354"):
        seen = set()
        for r in map(json.loads, (SRC / f"opisi_f{f}.jsonl").open(encoding="utf-8")):
            if f == "1354" and not OUR.search(r["opis_name"]):
                continue
            m = re.search(r"str=([^&]+)", r.get("obrazy") or "")
            if not m or m.group(1) in seen:
                continue
            seen.add(m.group(1))
            tg.append({"fund": f, "opis": r["opis"], "opis_name": r["opis_name"], "del": r["del"], "gody": r["gody"],
                       "code": urllib.parse.unquote(m.group(1))})
    for t in tg:
        try:
            h = get(f"{HOST}/poisk/index2.php?str={urllib.parse.quote(t['code'])}").decode("utf-8", "ignore")
            t["images"] = sorted(set(re.findall(r"/opisi2/[^\"'<> ]+?\.jpg", h)))
        except RuntimeError:
            t["images"] = None
        print(t["fund"], t["opis"], t["opis_name"][:50], "стр", len(t["images"] or []) if t["images"] is not None else "НЕТ ОТВЕТА", flush=True)
        time.sleep(1.5)
    TARGETS.parent.mkdir(parents=True, exist_ok=True)
    TARGETS.write_text(json.dumps(tg, ensure_ascii=False, indent=1), encoding="utf-8")
    ok = [t for t in tg if t["images"]]
    print(f"описей {len(tg)}, с образами {len(ok)}, без ответа {sum(t['images'] is None for t in tg)}; "
          f"страниц {sum(len(t['images']) for t in ok)}")


def download() -> None:
    tg = json.loads(TARGETS.read_text(encoding="utf-8"))
    if len(sys.argv) > 2:  # 01.12: только названные фонды (ф. 1354 — отложен: нужны тайлы полного разрешения)
        tg = [t for t in tg if t["fund"] in sys.argv[2].split(",")]
    n = skip = err = 0
    for t in tg:
        for u in t.get("images") or []:
            p = DST / u.split("/opisi2/")[1]
            if p.exists() and p.stat().st_size > 5000:
                skip += 1
                continue
            p.parent.mkdir(parents=True, exist_ok=True)
            try:
                b = get(HOST + urllib.parse.quote(u))
            except RuntimeError:
                err += 1
                continue
            if b[:2] != b"\xff\xd8":
                err += 1
                continue
            p.write_bytes(b)
            n += 1
            if n % 200 == 0:
                print(f"  скачано {n}, было {skip}, ошибок {err}", flush=True)
            time.sleep(0.4)
    print(f"скачано {n}, было {skip}, ошибок {err}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    {"plan": plan, "download": download}[sys.argv[1]]()
