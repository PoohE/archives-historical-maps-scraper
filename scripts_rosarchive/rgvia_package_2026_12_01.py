"""РГВИА: строгая перепроверка «обзор», тип каталога и пакет моста (решение владельца 01.12.2026: «да»).

1) «обзор» (1 114) — второй проход: покрывает ли карта/описание действительно территорию наших губерний
   (квартирное расположение войск за разные годы — одна серия; западное пограничное пространство — нет).
2) Тип каталога (`classify_for_upload.SYSTEM2`) для «наша» + прошедших «обзор».
3) Пакет `output/rgvia_triage_2026-12-01/review_run` (CSV + export_review.json).

  python scripts_rosarchive/rgvia_package_2026_12_01.py recheck | types | build
"""
import csv
import json
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, r"D:\IG Dropbox\Andy PoohV\Project\Claude\scripts\lib")
import classify_for_upload as cfu  # noqa: E402

from common import anthropic_client, fix_stdout, load_env  # noqa: E402

W = ROOT / "output" / "rgvia_triage_2026-12-01"
SAMPLE = ROOT / "output" / "upload_2026-11-16" / "belinka_review_run" / "notion_import.csv"
TYPE_REL = ROOT / "output" / "notion_catalog_20261024_181943_relations.json"
ARCH = "Российский государственный военно-исторический архив (РГВИА)"
GUB = {"Пермская": "3920ba89eabe8108a1aae715a5891796", "Смоленская": "3920ba89eabe815a87d3f5d067caf24a",
       "Калужская": "3920ba89eabe81beaf09c20fea0fb910", "Ярославская": "3920ba89eabe819abd11e27ba6a2ac05"}
EVR = "3f80ba89eabe816ea713ebd7c24143c5"
RECHECK = """Тебе дан список карт и описаний РГВИА, отмеченных как «обзорные». Проверь строго: покрывает ли документ
территорию хотя бы одной из губерний — Калужской, Смоленской, Ярославской, Пермской (всю Россию, Европейскую Россию,
военный округ или группу губерний, куда они входят)? "да" — покрывает; "нет" — западное пограничное пространство,
Польша, Кавказ, Сибирь, Финляндия, Прибалтика, зарубежье, театры войн вне наших губерний, чертежи. Ответ — только JSON:
{"items":[{"key":...,"cover":"да"|"нет","why":"..."}]}"""


def rows(name: str) -> list[dict]:
    return [json.loads(x) for x in (W / name).open(encoding="utf-8")]


def ask(system: str, text: str, arr: bool = False):
    cl = anthropic_client()
    for _ in range(2):
        m = cl.messages.create(model="claude-sonnet-5-5", max_tokens=8000, system=system,
                               messages=[{"role": "user", "content": text}])
        t = "".join(b.text for b in m.content if b.type == "text")
        try:
            return json.loads(t[t.find("["):t.rfind("]") + 1]) if arr else json.loads(t[t.find("{"):t.rfind("}") + 1])
        except json.JSONDecodeError:
            continue
    return [] if arr else {}


def recheck() -> None:
    ob = [r for r in rows("triaged.jsonl") if r["triage"].get("verdict") == "обзор"]
    got = {}
    for g in range(0, len(ob), 40):
        ch = ob[g:g + 40]
        d = ask(RECHECK, "\n".join(f"- key {r['key']} | ф. {r['fund']} | {r['title'][:400]}" for r in ch))
        got.update({str(i.get("key")): i for i in d.get("items", [])})
        print(f"  {g + len(ch)}/{len(ob)}", flush=True)
    with (W / "obzor_recheck.jsonl").open("w", encoding="utf-8") as f:
        for r in ob:
            f.write(json.dumps({**r, "recheck": got.get(r["key"], {"cover": "нет ответа"})}, ensure_ascii=False) + "\n")
    print("покрытие:", Counter(got.get(r["key"], {}).get("cover") for r in ob))


def types() -> None:
    sel = [r for r in rows("triaged.jsonl") if r["triage"].get("verdict") == "наша"]
    sel += [r for r in rows("obzor_recheck.jsonl") if r["recheck"].get("cover") == "да"]
    out = []
    for g in range(0, len(sel), 25):
        ch = sel[g:g + 25]
        d = {int(x["i"]): x for x in ask(cfu.SYSTEM2, "\n".join(f"{i}. {r['title'][:600]}" for i, r in enumerate(ch)), arr=True)
             if isinstance(x, dict) and "i" in x}
        out += [{**r, "type": d.get(i, {"code": "нет ответа"})} for i, r in enumerate(ch)]
        print(f"  {g + len(ch)}/{len(sel)}", flush=True)
    with (W / "typed.jsonl").open("w", encoding="utf-8") as f:
        for r in out:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print("код:", Counter(r["type"].get("code") for r in out).most_common())


def build() -> None:
    cols = next(csv.reader(SAMPLE.open(encoding="utf-8-sig")))
    tps = json.loads(TYPE_REL.read_text(encoding="utf-8"))["Тип источника"]
    out, recs, stat = [], [], Counter()
    for r in rows("typed.jsonl"):
        t, code = r["triage"], str(r["type"].get("code"))
        if code not in tps:
            stat["отсев: тип «нет»"] += 1
            continue
        obzor = t.get("verdict") == "обзор"
        ln = dict.fromkeys(cols, "")
        title = re.sub(r"\s+", " ", r["title"]).strip()
        ln.update({"Название источника": title[:1900], "Ссылка на онлайн-архив": r["url"], "Место хранения": ARCH,
                   "Статус доступа": "Только метаданные", "Фонд": r["fund"], "Опись": r["opis"], "Единица хранения": r["delo"]})
        yf, yt = str(r.get("year_from") or ""), str(r.get("year_to") or "")
        if re.fullmatch(r"1[6-9]\d\d", yf):
            yt = yt if re.fullmatch(r"1[6-9]\d\d", yt) and yt >= yf else yf
            ln["Год создания (нижняя)"], ln["Год создания (верхняя)"] = yf, yt
            ln["Год: источник значения"] = "из заголовка"
        if code.startswith("A") and r.get("scale_denom"):
            ln["Масштаб (знаменатель)"] = str(r["scale_denom"])
            ln["Оригинальный масштаб"] = str(r.get("scale_raw") or "")[:200]
            ln["Масштаб: источник значения"] = "из заголовка описи"
        if t.get("level") and t["level"] != "нет" and not obzor:
            ln["Административный уровень"] = t["level"]
            ln["Административный уровень: источник значения"] = "по заголовку (модель)"
        terr = EVR if obzor or t.get("our") not in GUB else GUB[t["our"]]
        ln["Территория: источник значения"] = "обзорный источник — Европейская Россия" if terr == EVR else "из заголовка"
        note = (f"РГВИА через ГИС УИАД (сбор 04.10.2026). Отобрано 01.12.2026 разбором моделью 28 211 картографических дел "
                f"(реестр 1.7, 2.27), решение владельца 01.12: {t.get('verdict')} — {t.get('why')}. Тип {code} — классификатором по заголовку.")
        if r.get("size_cm"):
            note += f" Размер листа по описи: {r['size_cm']} см."
        ln["Примечания"] = note[:1900]
        out.append(ln)
        recs.append({"url": r["url"], "relations": [
            {"property": "Архив хранения", "source_label": ARCH},
            {"property": "Охватываемая территория", "target_url": "https://www.notion.so/" + terr},
            {"property": "Тип источника", "target_url": "https://www.notion.so/" + tps[code].replace("-", "")}],
            "territory_hints": []})
        stat["вносим: обзор" if obzor else f"вносим: {t.get('our')}"] += 1
    urls = Counter(x["Ссылка на онлайн-архив"] for x in out)
    assert max(urls.values()) == 1, "дубли ссылок"
    d = W / "review_run"
    d.mkdir(exist_ok=True)
    with (d / "notion_import.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        w.writerows(out)
    (d / "export_review.json").write_text(json.dumps({"records": recs}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"к внесению {len(out)} → {d}")
    for k, v in stat.most_common():
        print(f"  {v:5d} {k}")


if __name__ == "__main__":
    fix_stdout()
    load_env()
    {"recheck": recheck, "types": types, "build": build}[sys.argv[1]]()
