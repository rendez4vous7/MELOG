# -*- coding: utf-8 -*-
"""
MELOG §4.5 / §4.6  수 표기 코덱
  · 자릿수 표지  B(10^3) · V(10^2) · P(10^1),  소수점 r
  · 분해는 항상 최상위 표지(B > V > P)부터 시작
"""
from __future__ import annotations

import re
from dataclasses import dataclass

from . import lexicon as L

PLAIN_RE = re.compile(r"\d+(?:r\d+)?")
COMPACT_RE = re.compile(
    r"(?:(?P<b>\d+)B)?(?:(?P<v>\d)V)?(?:(?P<p>\d)P)?(?P<ones>\d*)(?:r(?P<dec>\d+))?"
)


@dataclass
class NumberParse:
    raw: str
    ok: bool
    value: float | int | None = None
    int_part: int = 0
    dec: str = ""
    compact: bool = False
    canonical: str = ""
    note: str = ""


def encode_number(int_part: int | str, dec: str = "") -> str:
    """정수부(+소수부)를 최상위 표지부터 분해한 정규 압축형으로 변환."""
    n = int(int_part)
    b, rem = divmod(n, 1000)
    v, rem = divmod(rem, 100)
    p, o = divmod(rem, 10)
    out = ""
    if b:
        out += f"{b}B"
    if v:
        out += f"{v}V"
    if p:
        out += f"{p}P"
    if o or not out:
        out += str(o)
    if dec:
        out += "r" + dec
    return out


def parse_number(text: str) -> NumberParse:
    """프렛 자리에 쓰인 수(평문 '1250' / 압축 '1B2V5P' / 소수 '12r5')를 해석."""
    if not text:
        return NumberParse(text, False, note="빈 값")

    # 1) 평문 숫자열
    if PLAIN_RE.fullmatch(text):
        ip, _, dec = text.partition("r")
        n = int(ip)
        val = float(f"{n}.{dec}") if dec else n
        return NumberParse(text, True, val, n, dec, False, encode_number(n, dec))

    # 2) 자릿수 표지가 들어간 압축형
    m = COMPACT_RE.fullmatch(text)
    if not m or not any(m.group(k) for k in "bvp"):
        return NumberParse(
            text, False,
            note="자릿수 표지(B·V·P)는 최상위 단위부터 분해해야 합니다 (예: 1250 → 1B2V5P)")
    b, v, p = m.group("b"), m.group("v"), m.group("p")
    ones, dec = m.group("ones"), m.group("dec") or ""
    for name, coef in (("B", b), ("V", v), ("P", p)):
        if coef is not None and int(coef) == 0:
            return NumberParse(text, False, note=f"{name} 앞 계수가 0 입니다 (0 은 표지째 생략)")
    if len(ones) > 1:
        return NumberParse(
            text, False, note="표지 뒤 일의 자리는 한 자리만 쓸 수 있습니다 (예: 1B34 → 1B3P4)")
    n = int(b or 0) * 1000 + int(v or 0) * 100 + int(p or 0) * 10 + int(ones or 0)
    val = float(f"{n}.{dec}") if dec else n
    canon = encode_number(n, dec)
    note = "" if canon == text else f"정규 압축형은 '{canon}' 입니다"
    return NumberParse(text, True, val, n, dec, True, canon, note)


def fret_text_to_phonemes(text: str) -> list[tuple[str, str]]:
    """프렛 문자열 → (음소, 종류) 목록.  종류: V 모음 / M 자릿수 표지 / D 소수점"""
    out: list[tuple[str, str]] = []
    for ch in text:
        if ch.isdigit():
            out.append((L.VOWELS[int(ch)], "V"))
        elif ch in L.PLACE_MARKERS:
            out.append((L.PLACE_MARKERS[ch]["phon"], "M"))
        elif ch == "r":
            out.append(("r", "D"))
    return out


def codec(text: str) -> dict:
    """UI 의 '수 표기 변환기'용. 평문/소수/압축형 어느 쪽으로 넣어도 변환."""
    t = text.strip().replace(" ", "").replace(",", "").replace(".", "r")
    pr = parse_number(t)
    if not pr.ok:
        return dict(ok=False, note=pr.note)
    plain = str(pr.int_part) + (("r" + pr.dec) if pr.dec else "")
    word = "K" + "".join(p for p, _ in fret_text_to_phonemes(pr.canonical))
    return dict(
        ok=True, value=pr.value, plain=plain, compact=pr.canonical,
        phonetic=word, saved=len(plain) - len(pr.canonical), note=pr.note,
    )
