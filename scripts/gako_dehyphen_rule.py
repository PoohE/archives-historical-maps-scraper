"""Склейка переносов строк, оставшихся в названиях после распознавания рукописных описей ГАКО (30.11.2026)."""
import re

KEEP_LEFT = {"обер", "штаб", "унтер", "вице", "генерал", "лейб", "камер", "флигель", "кое", "северо", "юго",
             "контр", "бург", "статс", "штабс", "гоф", "гвардии", "секунд", "премьер", "капитан", "штык"}
KEEP_RIGHT = {"же", "то", "либо", "нибудь", "таки"}
HY = re.compile(r"(?<![а-яё])([а-яё]+)-\s?([а-яё]+)", re.I)


def dehyphen(s: str) -> str:
    s = s.replace("­", "")

    def rep(m):
        left, right = m.group(1), m.group(2)
        if len(right) <= 2 and right.lower() not in KEEP_RIGHT:  # «капитан-ши», «пусто-ши»
            return left + right
        if right[0].isupper() or right.lower() in KEEP_RIGHT or left.lower() in KEEP_LEFT:
            return m.group(0)
        if left.lower().endswith(("но", "ско", "цко")) and len(left) >= 5 and len(right) >= 6:  # священно-церковно-, временно-обязанных
            return m.group(0)
        return left + right
    prev = None
    while prev != s:  # «вто-рой части» внутри цепочек
        prev, s = s, HY.sub(rep, s)
    return s
