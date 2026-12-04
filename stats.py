# -*- coding: utf-8 -*-
"""어휘·음운·구조 통계 계산 (시각화는 charts.py 에서)"""
from __future__ import annotations

from collections import Counter

import pandas as pd

from . import lexicon as L

PTYPE_KO = {"C": "자음", "V": "모음", "M": "자릿수 표지", "D": "소수점"}


def coords(tokens: pd.DataFrame) -> pd.DataFrame:
    """좌표(현'프렛) 토큰만 추출."""
    return tokens[tokens["token_type"] == "COORD"]


def word_frequency(tokens: pd.DataFrame) -> pd.DataFrame:
    """생성된 음성 단어(lexeme) 빈도. 다중 ID 토큰('Teɯ·Tiɯ')은 단어별로 분리해 센다."""
    cols = ["rank", "word", "count", "ratio_pct", "string", "consonant", "category", "pos_ko"]
    c = coords(tokens)
    if c.empty:
        return pd.DataFrame(columns=cols)
    ex = c.assign(word=c["word"].str.split("·")).explode("word")
    g = (ex.groupby("word")
           .agg(count=("tok_id", "size"), string=("string", "first"),
                consonant=("consonant", "first"), category=("category", "first"),
                pos_ko=("pos_ko", "first"))
           .reset_index())
    g = g.sort_values(["count", "word"], ascending=[False, True]).reset_index(drop=True)
    g["ratio_pct"] = (g["count"] / g["count"].sum() * 100).round(2)
    g.insert(0, "rank", range(1, len(g) + 1))
    return g[cols]


def phoneme_inventory() -> list[tuple[str, str]]:
    inv = [(c, "C") for c in L.CONSONANTS]
    inv += [(L.VOWELS[i], "V") for i in range(10)]
    inv += [("b", "M"), ("v", "M"), ("p", "M"), ("r", "D")]
    return inv


def phoneme_stats(phon: pd.DataFrame) -> pd.DataFrame:
    """음소 전체 목록(0회 포함)에 대한 출현 빈도·비율."""
    inv = pd.DataFrame(phoneme_inventory(), columns=["phoneme", "ptype"])
    if phon.empty:
        inv["count"] = 0
    else:
        cnt = phon.groupby(["phoneme", "ptype"]).size().rename("count").reset_index()
        inv = inv.merge(cnt, on=["phoneme", "ptype"], how="left")
        inv["count"] = inv["count"].fillna(0).astype(int)
    total = inv["count"].sum()
    inv["ratio_pct"] = (inv["count"] / total * 100).round(2) if total else 0.0
    type_total = inv.groupby("ptype")["count"].transform("sum")
    inv["ratio_in_type_pct"] = ((inv["count"] / type_total.where(type_total > 0) * 100)
                                .fillna(0).round(2))
    inv["type_ko"] = inv["ptype"].map(PTYPE_KO)
    return inv[["phoneme", "ptype", "type_ko", "count", "ratio_pct", "ratio_in_type_pct"]]


def phoneme_type_summary(ph: pd.DataFrame) -> pd.DataFrame:
    g = ph.groupby("type_ko", sort=False)["count"].sum().reset_index()
    return g[g["count"] > 0]


def state_matrix(tokens: pd.DataFrame) -> pd.DataFrame:
    """현(1–6) × 프렛(0–9) 사용 빈도 행렬. 복합 상태('81')는 자릿수마다 센다."""
    cnt: Counter = Counter()
    for s, st in zip(coords(tokens)["string"], coords(tokens)["state"]):
        for d in st:
            cnt[(int(s), int(d))] += 1
    m = pd.DataFrame(0, index=range(1, 7), columns=range(10))
    for (s, d), n in cnt.items():
        m.loc[s, d] = n
    return m


def count_by(df: pd.DataFrame, column: str, label: str) -> pd.DataFrame:
    if df.empty:
        return pd.DataFrame(columns=[label, "count"])
    g = df.groupby(column).size().rename("count").reset_index()
    g.columns = [label, "count"]
    return g.sort_values("count", ascending=False).reset_index(drop=True)
