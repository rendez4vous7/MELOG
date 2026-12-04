# -*- coding: utf-8 -*-
"""
측정값(수치 표) → MELOG 문장  (도메인 팩 규칙 사용)
===================================================
README: 생체신호 등을 "논리 상태로 변환"하고(§1 Applications), 숫자는 "정의된 도메인"에 따라 프렛/수치로 해석(Principle 3).
  · 상태 규칙(rules): 열 → (현, ID).  특징(feature)을 계산해 임계값(edges)으로 나누고, 구간마다 *도메인이 정한 프렛*을 부여.
  · 값 규칙(values) : 열 → 3현 수치.  (값 − offset)/scale 의 정수를 기록 (README 에 부호 표기가 없어서 offset 으로 처리: 제안 P-3)
  · 강조 `*` = 팩이 '임계 상태'로 지정한 상태(§4.3 Emphasis).  `~?` = 특징을 아직 계산할 수 없는 셀의 추정값(§4.3).
  · 한 셀 안의 좌표는 §4.1 권장 순서(Time/Background → Subject → Value/State → …)로 정렬.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from . import lexicon as L
from .numbers import encode_number

RANK = {1: 0, 6: 0, 2: 1, 3: 2, 4: 2, 5: 2}


@dataclass
class ConvertResult:
    text: str
    report: pd.DataFrame
    stats: dict


def feature(x: pd.Series, spec: str) -> pd.Series:
    name, _, arg = spec.partition(":")
    k = int(arg) if arg else 1
    if name == "value":
        return x
    if name == "diff":
        return x.diff(k)
    if name == "pct":
        return x.pct_change(k) * 100
    if name == "rollstd":
        return x.rolling(k, min_periods=2).std()
    if name == "rollmean":
        return x.rolling(k, min_periods=1).mean()
    raise ValueError(f"알 수 없는 feature '{spec}' (value, diff:k, pct:k, rollstd:k, rollmean:k)")


def _coord(string, id_, body):
    return f"{string}:{id_}'{body}" if id_ is not None else f"{string}'{body}"


def convert(df: pd.DataFrame, pack: str, window: int = 20, max_rows: int = 3000) -> ConvertResult:
    dom = L.DOMAINS[pack]
    data = df.select_dtypes("number").iloc[:max_rows].replace([np.inf, -np.inf], np.nan).reset_index(drop=True)
    rules = [r for r in dom["rules"] if r["column"] in data.columns]
    vals = {k: v for k, v in dom["values"].items() if v.get("column") in data.columns}
    if not rules and not vals:
        raise ValueError(f"도메인 팩 '{pack}' 의 rules/values 가 이 표의 열({', '.join(data.columns)})과 맞지 않습니다. "
                         "✍️ 탭의 '도메인 팩 편집'에서 열 이름에 맞는 규칙을 추가하세요.")
    n = len(data)
    cells: list[list] = [[] for _ in range(n)]
    rep = []
    for r in rules:
        f = feature(data[r["column"]].astype(float), r["feature"])
        valid = f.notna().to_numpy()
        arr = f.to_numpy()
        idx = np.digitize(np.nan_to_num(arr, nan=0.0), r["edges"])
        first = int(np.argmax(valid)) if valid.any() else 0
        emph = set(r.get("emphasize", []))
        st = np.array([r["states"][i] for i in idx])
        st[~valid] = st[first]
        for t in range(n):
            tok = _coord(r["string"], r.get("id"), int(st[t])) + ("*" if int(st[t]) in emph else "") + ("" if valid[t] else "~?")
            cells[t].append((RANK[r["string"]], r["string"], r.get("id") or 0, tok))
        share = pd.Series(st).value_counts(normalize=True).sort_index()
        rep.append(dict(열=r["column"], 좌표=_coord(r["string"], r.get("id"), "·"), 규칙=f"{r['feature']} edges={r['edges']}",
                        상태분포=" · ".join(f"{k}({dom['frets_ko'][int(k)]}) {v:.0%}" for k, v in share.items())))
    clipped = 0
    for key, v in vals.items():
        s_, _, i_ = key.partition(":")
        x = data[v["column"]].astype(float).interpolate(limit_direction="both").to_numpy()
        ints = np.round((x - v["offset"]) / v.get("scale", 1)).astype(int)
        clipped += int((ints < 0).sum())
        ints = np.clip(ints, 0, None)
        for t in range(n):
            plain, comp = str(int(ints[t])), encode_number(int(ints[t]))
            cells[t].append((RANK[int(s_)], int(s_), int(i_ or 0), _coord(int(s_), int(i_) if i_ else None, comp if len(comp) < len(plain) else plain)))
        rep.append(dict(열=v["column"], 좌표=f"{key}'N", 규칙=f"값 = {v['offset']} + N×{v.get('scale', 1)} [{v.get('unit', '')}]",
                        상태분포=f"양자화 오차 ≤ {v.get('scale', 1) / 2:g}" + (f" · 음수 클립 {int((ints == 0).sum())}셀 확인" if clipped else "")))
    unit = dom["unit"]
    head = [f"$DOMAIN {pack}" + (f" [{unit}]" if unit else "")]
    sents = []
    for s in range(0, n, window):
        body = " ; ".join(" ".join(c[3] for c in sorted(cells[t])) for t in range(s, min(s + window, n)))
        sents.append("G> " + body + " ||")
    text = "\n".join(head + sents) + "\n"
    raw_chars = int(sum(len(f"{v:.6g}") + 1 for c in set([r["column"] for r in rules] + [v["column"] for v in vals.values()]) for v in data[c].dropna()))
    stats = dict(채널수=len(rules) + len(vals), 시간셀=n, 문장수=len(sents), 원본_문자수=raw_chars, MELOG_문자수=sum(len(s) for s in sents),
                 문자_비율=round(raw_chars / max(sum(len(s) for s in sents), 1), 2))
    return ConvertResult(text, pd.DataFrame(rep), stats)
