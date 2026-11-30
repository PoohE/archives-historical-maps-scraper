"""Строка 4.13 реестра: обогащение уже внесённых записей каталога данными добора карточек (01.12.2026).

Поручение владельца 01.12.2026: «сделай обогащение». Источник — все журналы добора (`output/work_*/harvested*.jsonl`,
`output/*/harvested.jsonl`), сопоставление с каталогом по ключу «держатель:id» (`build_harvest_queue.card_key`).
Правило записи — ТОЛЬКО ПУСТЫЕ поля и только факты карточки:
  * «Библиотечный шифр» <- shelf, если в каталоге пусто;
  * «Масштаб (знаменатель)» <- scale (+ «Оригинальный масштаб» <- scale_ctx), если масштаб в каталоге пуст;
  * «Название источника» <- полное название карточки, только если каталожное — его обрезанное начало
    (оканчивается многоточием или является началом полного) и полное длиннее; иначе название не трогаем.
Непустые значения не перезаписываются (проверка по живой странице перед записью). Отметка в «Примечаниях»,
журнал page_id с прежними значениями.

  python scripts/enrich_from_harvest_2026_12_01.py plan            # -> output/enrich_4_13_2026-12-01/plan.jsonl
  python scripts/enrich_from_harvest_2026_12_01.py apply [--max N]  # запись в Notion
  python scripts/enrich_from_harvest_2026_12_01.py verify
"""
import argparse
import csv
import glob
import json
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from build_harvest_queue import card_key  # noqa: E402
import fix_uezd_linkage_2026_11_29 as fx  # noqa: E402

W = ROOT / "output" / "enrich_4_13_2026-12-01"
PLAN, J = W / "plan.jsonl", W / "applied.jsonl"
MARK = "Обогащение 01.12.2026 по карточке держателя (добор): заполнены пустые поля —"
TAIL = re.compile(r"\s*(\|\s*НЭБ.*|—\s*(читать|книга автора).*|\s-\sSearch RSL)$")


def clean(t: str) -> str:
    return TAIL.sub("", (t or "").strip()).strip()


def is_trunc(short: str, full: str) -> bool:
    s = short.strip().rstrip(".…").strip().lower()
    if len(s) < 10 or len(full) <= len(short) + 3:
        return False
    return full.lower().startswith(s)


def plan() -> None:
    W.mkdir(parents=True, exist_ok=True)
    csv.field_size_limit(10**9)
    cat = {}
    for x in csv.DictReader(open(ROOT / "output/notion_catalog_20261129_121559_merged.csv", encoding="utf-8-sig")):
        for u in re.findall(r"https?://\S+", x.get("Ссылка на онлайн-архив", "")):
            k = card_key(u)
            if k:
                cat.setdefault(k, x)
    seen, st = set(), Counter()
    files = sorted(glob.glob(str(ROOT / "output/work_*/harvested*.jsonl"))) + sorted(glob.glob(str(ROOT / "output/*/harvested.jsonl")))
    with PLAN.open("w", encoding="utf-8", newline="\n") as f:
        for fn in files:
            for ln in open(fn, encoding="utf-8"):
                try:
                    r = json.loads(ln)
                except json.JSONDecodeError:
                    continue
                if "добрано" not in str(r.get("status", "")):
                    continue
                k = card_key(r.get("url") or r.get("istochnik_kartochki") or "")
                if not k or k not in cat or k in seen:
                    continue
                seen.add(k)
                x, upd = cat[k], {}
                shelf = str(r.get("shelf") or "").strip()
                if shelf and not x.get("Библиотечный шифр", "").strip():
                    upd["Библиотечный шифр"] = shelf[:500]
                sc = r.get("scale")
                if str(sc or "").isdigit() and int(sc) > 0 and not x.get("Масштаб (знаменатель)", "").strip():
                    upd["Масштаб (знаменатель)"] = int(sc)
                    m = re.search(r"1\s*:\s*[\d\s]+\d|\d+\s*(?:верст|вер\.|сажен|саж\.)[^.;,]{0,30}", str(r.get("scale_ctx") or ""))
                    if m and not x.get("Оригинальный масштаб", "").strip():  # только сама запись масштаба, без хвоста карточки
                        upd["Оригинальный масштаб"] = m.group(0).strip()
                full = clean(r.get("zagolovok_polnyi") or "")
                if full and is_trunc(x["Название источника"], full):
                    upd["Название источника"] = full[:1900]
                if upd:
                    for u in upd:
                        st[u] += 1
                    st["записей"] += 1
                    f.write(json.dumps({"page_id": x["page_id"], "key": list(k), "было": {u: x.get(u, "") for u in upd},
                                        "стало": upd, "журнал": Path(fn).parent.name}, ensure_ascii=False) + "\n")
    print("добранных карточек в каталоге:", len(seen), "| к обогащению:", dict(st))


def text_of(cur: dict) -> str:
    t = cur.get("type")
    if t == "number":
        return "" if cur.get("number") is None else str(cur["number"])
    return "".join(z.get("plain_text", "") for z in cur.get(t, []) or [])


def apply(mx: int) -> None:
    fx.TOKEN = fx.token()
    rows = [json.loads(x) for x in PLAN.open(encoding="utf-8")]
    done = {json.loads(x)["page_id"] for x in J.open(encoding="utf-8")} if J.exists() else set()
    todo = [r for r in rows if r["page_id"] not in done][: mx or None]
    print(f"к записи {len(todo)} (уже {len(done)} из {len(rows)})", flush=True)
    with J.open("a", encoding="utf-8", newline="\n") as f:
        for n, r in enumerate(todo, 1):
            try:
                pr = fx.api("GET", f"/pages/{r['page_id']}")["properties"]
                props, wrote = {}, []
                for field, val in r["стало"].items():
                    cur = pr.get(field) or {}
                    t = cur.get("type")
                    if t == "number" and cur.get("number") is None:
                        props[field] = {"number": val}
                    elif t == "rich_text" and not text_of(cur).strip():
                        props[field] = {"rich_text": [{"type": "text", "text": {"content": str(val)}}]}
                    elif t == "title" and is_trunc(text_of(cur), str(val)):
                        props[field] = {"title": [{"type": "text", "text": {"content": str(val)}}]}
                    if field in props:
                        wrote.append(field)
                if not props:
                    f.write(json.dumps({**r, "записано": [], "date": "2026-12-01"}, ensure_ascii=False) + "\n")
                    continue
                old = fx.resend_rich_text(pr["Примечания"]["rich_text"])
                props["Примечания"] = {"rich_text": old + [{"type": "text", "text": {
                    "content": (" " if old else "") + MARK + " " + ", ".join(wrote) + "."}}]}
                fx.api("PATCH", f"/pages/{r['page_id']}", {"properties": props})
                f.write(json.dumps({**r, "записано": wrote, "date": "2026-12-01"}, ensure_ascii=False) + "\n")
                f.flush()
            except Exception as exc:  # noqa: BLE001
                print("  ОШИБКА", r["page_id"], type(exc).__name__, exc, flush=True)
            if n % 200 == 0:
                print(f"  {n}/{len(todo)}", flush=True)


def verify() -> None:
    fx.TOKEN = fx.token()
    rows = [json.loads(x) for x in J.open(encoding="utf-8")]
    rows = [r for r in rows if r["записано"]]
    ok = 0
    for r in rows:
        pr = fx.api("GET", f"/pages/{r['page_id']}")["properties"]
        ok += all(text_of(pr[fl]) == str(r["стало"][fl]) for fl in r["записано"])
    print(f"СВЕРКА ОПРОСОМ: {ok} из {len(rows)} верно")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["plan", "apply", "verify"])
    ap.add_argument("--max", type=int, default=0)
    a = ap.parse_args()
    {"plan": plan, "apply": lambda: apply(a.max), "verify": verify}[a.cmd]()
