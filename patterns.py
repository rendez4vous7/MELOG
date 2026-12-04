# -*- coding: utf-8 -*-
"""
MELOG 패턴 · 인터록 규칙 (사람 → 컴퓨터)
=========================================
패턴과 규칙을 *MELOG 문법 그대로* 씁니다.
   2:1'4                채널 2:1 이 상태 4        2:1?     (§4.3 '?' = 미정) 상태 무관 — 보고만 되면 됨
   2:1'4*               ... 이면서 강조(*) 표시    a ; b    셀을 ; 로 이으면 '이 순서로 연속'
   6:3'4 -> 2:2'0       인과(->) 인터록: 앞 장면이 생기면 뒤 장면이 W 셀 안에 와야 한다
   (-> 의 '시간 창 W' 는 README 에 정의가 없어 도메인 팩 interlock_window 로 둠: 제안 P-5)
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .parser import analyze_text


def parse_pattern(text: str) -> list:
    t = text.strip()
    t = t if "||" in t else t + " ||"
    res = analyze_text(t, strict=False, default_domain="GENERAL")
    co = res.tokens[res.tokens["token_type"] == "COORD"]
    if co.empty:
        raise ValueError("패턴에서 좌표(현'프렛)를 찾지 못했습니다. 예: 6:3'4  또는  2:1'1 ; 2:1'0")
    pat = []
    for cell in sorted(int(c) for c in co["cell"].unique()):
        cons = []
        for r in co[co["cell"] == cell].itertuples():
            if pd.notna(r.value):
                raise ValueError("패턴은 상태(프렛)로 씁니다. 수치(3현 값)는 지원하지 않습니다.")
            state = int(r.state) if (r.state and len(r.state) == 1) else None
            for i in (r.ids.split(",") if r.ids else [""]):
                key = f"{int(r.string)}:{i}" if i else str(int(r.string))
                cons.append(dict(key=key, state=state, emph="*" in r.modifiers.split()))
        pat.append(cons)
    return pat


def parse_rule(text: str):
    if "->" not in text:
        raise ValueError("규칙은 `앞 장면 -> 뒤 장면` 형태여야 합니다 (§4.3 인과).")
    a, b = text.split("->", 1)
    return parse_pattern(a), parse_pattern(b)


def match_mask(stream, pat: list, max_mismatch: int = 0) -> np.ndarray:
    """각 시작 위치 s 에서 패턴이 (불일치 ≤ max_mismatch 로) 맞으면 True."""
    lab = {k: l for l, k in zip(stream.chan["label"], stream.chan["key"])}
    miss = sorted({c["key"] for cell in pat for c in cell if c["key"] not in lab})
    if miss:
        raise ValueError(f"데이터에 없는 채널: {', '.join(miss)}  (있는 채널: {', '.join(lab)})")
    T, L_ = len(stream.state), len(pat)
    if L_ > T:
        return np.zeros(0, bool)
    bad = np.zeros(T - L_ + 1, int)
    for j, cell in enumerate(pat):
        for c in cell:
            col = lab[c["key"]]
            a = stream.state[col].to_numpy()
            sl = slice(j, T - L_ + 1 + j)
            ok = ~np.isnan(a[sl]) if c["state"] is None else (a[sl] == c["state"])
            if c["emph"]:
                ok &= stream.emph[col].to_numpy()[sl]
            bad += ~ok
    return bad <= max_mismatch


def find_matches(stream, pat: list, max_mismatch: int = 0) -> pd.DataFrame:
    m = match_mask(stream, pat, max_mismatch)
    idx, L_ = stream.state.index.to_numpy(), len(pat)
    rows, last = [], -1
    for s in np.flatnonzero(m):
        if s > last:
            rows.append(dict(시작=int(idx[s]), 끝=int(idx[s + L_ - 1]), 위치=stream.where(int(idx[s]))))
            last = s + L_ - 1
    return pd.DataFrame(rows, columns=["시작", "끝", "위치"])


def check_rule(stream, rule: str, window: int) -> pd.DataFrame:
    """앞 장면 A 가 나타난 뒤 window 셀 안에 B 가 나타나는가. 판정 표를 돌려준다."""
    A, B = parse_rule(rule)
    ma, mb = match_mask(stream, A), match_mask(stream, B)
    idx, la = stream.state.index.to_numpy(), len(A)
    rows, last = [], -1
    for s in np.flatnonzero(ma):
        if s <= last:
            continue
        last = s + la - 1
        end = s + la - 1
        hit = np.flatnonzero(mb[end: end + window + 1]) if len(mb) > end else []
        rows.append(dict(시작=int(idx[s]), 판정="충족" if len(hit) else "위반",
                         지연_셀=int(hit[0]) if len(hit) else None, 위치=stream.where(int(idx[s]))))
    return pd.DataFrame(rows, columns=["시작", "판정", "지연_셀", "위치"])
