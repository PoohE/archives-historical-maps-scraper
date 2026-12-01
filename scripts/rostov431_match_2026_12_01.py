"""Строка 4.31: какие из найденных ссылок — та самая позиция описи коллег (модель, 01.12.2026).

  python scripts/rostov431_match_2026_12_01.py   # → output/rostov431_2026-12-01/match.json
"""
import json
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, r"D:\IG Dropbox\Andy PoohV\Project\Claude\scripts\lib")
from common import anthropic_client, fix_stdout, load_env  # noqa: E402

W = Path(__file__).resolve().parents[1] / "output" / "rostov431_2026-12-01"
WANT = {
    "S01": "Список населённых мест Ярославской губернии по сведениям 1857 г. (издан 1865, серия «Списки населённых мест Российской империи», т. 50)",
    "S03": "«Экономическое положение Ростовского уезда в 1880 г.» (1881)",
    "S04": "Труды Ярославского губернского статистического комитета, вып. 3 (1867), вып. 8 (1874), вып. 10 (1899)",
    "S05": "А. А. Титов «Сведения о кустарных промыслах (Ростовского уезда)» 1879; Труды Комиссии по исследованию кустарной промышленности в России, вып. 6 (1880)",
    "S06": "«Оценка пашни Ростовского уезда», Ярославское губернское земство, стат. отдел, вып. 101 (1913)",
    "K09": "Карта Ростовского уезда Ярославской губернии 1850 г. (места волостных и сельских правлений, почтовые станции; 4 версты в дюйме)",
    "K07": "План Большой Суздальской дороги через Ростовский уезд (XIX в.) или план участка дороги 1820 г.",
    "K11": "Лесной атлас Ростовского уезда 1846 г., рукописный, 2 версты в дюйме",
    "K12": "Топографическая межевая карта Ярославской губернии А. И. Менде (1 верста в дюйме, съёмка 1850-х, изд. ок. 1857–1859)",
}
SYSTEM = """Ты сверяешь результаты поиска по библиотечным сайтам с конкретным изданием. Для каждой ссылки ответь,
является ли она карточкой ИМЕННО этого издания (или его листа/выпуска). Обзорные статьи, другие уезды, другие годы,
поисковые страницы со списком — "нет". Ответ — только JSON: {"hits":[{"n":<номер>,"match":"да"|"возможно"|"нет","why":"..."}]}"""


def main() -> None:
    fix_stdout()
    load_env()
    rows = [json.loads(x) for x in (W / "search.jsonl").open(encoding="utf-8")]
    by = defaultdict(list)
    for r in rows:
        by[r["item"]].append(r)
    cl = anthropic_client()
    out = {}
    for item, rr in by.items():
        lst = "\n".join(f"{i}. {r['url']} | {r.get('title')} | {r.get('snippet')}" for i, r in enumerate(rr))
        m = cl.messages.create(model="claude-sonnet-5-5", max_tokens=8000, system=SYSTEM,
                               messages=[{"role": "user", "content": f"Издание: {WANT[item]}\n\nСсылки:\n{lst}"}])
        txt = "".join(b.text for b in m.content if b.type == "text")
        d = json.loads(txt[txt.find("{"):txt.rfind("}") + 1])
        out[item] = [{**rr[h["n"]], "match": h["match"], "why": h.get("why")} for h in d["hits"] if h["match"] != "нет"]
        print(item, {k: sum(1 for h in out[item] if h["match"] == k) for k in ("да", "возможно")}, flush=True)
    (W / "match.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
