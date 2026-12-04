# -*- coding: utf-8 -*-
"""
상태 스트림 모니터 — 세 가지를 구분해서 봅니다
=============================================
 ① 불협화(§5.2, README 정의)  한 셀 안의 충돌:  같은 대상의 상반 데이터 / 도메인 팩이 지정한 충돌 조합
 ② 인터록 위반              사람이 MELOG 로 쓴 `A -> B` 규칙이 지켜지지 않음 (patterns.py)
 ③ 예외(Anomaly)            과거 경험과 다른 *전이* 또는 *상태 조합*  (이 도구의 통계적 보조 — README 개념 아님)
모두 *과거만 보고* 셀 단위로 계산합니다(실시간 동작).
"""
from __future__ import annotations

import numpy as np
import pandas as pd


def domain_conflicts(stream) -> pd.DataFrame:
    """§5.2: 팩이 지정한 충돌 조합(when) 이 한 셀에서 동시에 성립하면 불협화. priority 로 '우선 신호'를 제안(§5.2 offset 계산 대신)."""
    lab = {k: l for l, k in zip(stream.chan["label"], stream.chan["key"])}
    rows = []
    for rule in stream.pack.get("conflicts", []):
        cons = []
        for w in rule["when"]:
            key, _, st = w.partition("'")
            if key in lab and lab[key] in stream.state.columns:
                cons.append((lab[key], int(st)))
        if len(cons) != len(rule["when"]):
            continue
        ok = np.ones(len(stream.state), bool)
        for col, s in cons:
            ok &= stream.state[col].to_numpy() == s
        pri = [lab[k] for k in rule.get("priority", []) if k in lab]
        for t in np.flatnonzero(ok):
            rows.append(dict(t=int(stream.state.index[t]), 종류="도메인 충돌", 내용=rule["note"],
                             관련=", ".join(c for c, _ in cons), 우선_신호=pri[0] if pri else "", 위치=stream.where(int(stream.state.index[t]))))
    for t in sorted(stream.syntax_conflict):
        rows.append(dict(t=t, 종류="문법 충돌(§5.2)", 내용="같은 대상에 상반된 데이터가 한 셀에 동시에 있음", 관련="", 우선_신호="", 위치=stream.where(t)))
    return pd.DataFrame(rows, columns=["t", "종류", "내용", "관련", "우선_신호", "위치"]).sort_values("t").reset_index(drop=True)


class OnlineMonitor:
    """전이 놀람(채널별 상태 전이 확률을 온라인 학습, 단위 bit = −log2 P) + 조합 새로움(이미 본 상태 조합과의 해밍 거리)."""

    def __init__(self, n, warmup=20, bit_thr=6.0, h_thr=2, q=0.99, alpha=0.5):
        self.n, self.warmup, self.bit_thr, self.h_thr, self.q = n, warmup, bit_thr, h_thr, q
        self.counts = np.full((n, 11, 11), alpha)
        self.prev, self.t = None, 0
        self.seen, self.arr, self.hm, self.hh = set(), [], [], []

    def feed(self, v) -> dict:
        v = np.asarray(v, int)
        ar = np.arange(self.n)
        bits = np.zeros(self.n)
        if self.prev is not None:
            row = self.counts[ar, self.prev, :]
            bits = -np.log2(row[ar, v] / row.sum(axis=1))
            self.counts[ar, self.prev, v] += 1
        self.prev = v
        mel = float(bits.sum())
        key, ham, hcol = tuple(v), 0, int(np.argmax(bits))
        if key not in self.seen:
            if self.arr and self.t >= self.warmup:
                diff = (np.array(self.arr) != v[None, :])
                j = int(diff.sum(axis=1).argmin())
                ham = int(diff[j].sum())
                hcol = int(np.flatnonzero(diff[j])[0])
            self.seen.add(key)
            self.arr.append(v)
        learning = self.t < self.warmup
        a = b = False
        if not learning and len(self.hm) >= 30:        # 과거 분포의 상위 q 분위수보다 클 때만 (적응형 임계)
            a = mel >= max(self.bit_thr, float(np.quantile(self.hm[-200:], self.q)))
            b = ham >= max(self.h_thr, float(np.quantile(self.hh[-200:], self.q)) + 1)
        if not learning:
            self.hm.append(mel)
            self.hh.append(ham)
        kind = "전이+조합" if a and b else "전이" if a else "조합" if b else ""
        top = int(np.argmax(bits)) if a else hcol
        out = dict(melodic=mel, novelty=ham, kind=kind, alert=bool(kind), top=top, learning=learning)
        self.t += 1
        return out


def run_monitor(stream, warmup=20, bit_thr=6.0, h_thr=2, q=0.99) -> pd.DataFrame:
    cols = [c for c in stream.state.columns if stream.state[c].notna().any()]
    if not cols:
        return pd.DataFrame(columns=["melodic", "novelty", "kind", "alert", "top", "learning"])
    X = stream.state[cols].ffill().fillna(10).to_numpy(int)
    mon = OnlineMonitor(len(cols), warmup=min(warmup, max(6, len(X) // 3)), bit_thr=bit_thr, h_thr=h_thr, q=q)
    df = pd.DataFrame([mon.feed(r) for r in X], index=stream.state.index)
    df["top"] = [cols[i] for i in df["top"]]
    return df


def events(mon: pd.DataFrame, gap: int = 3) -> pd.DataFrame:
    ts = mon.index[mon["alert"]].to_numpy()
    rows, i = [], 0
    while i < len(ts):
        j = i
        while j + 1 < len(ts) and ts[j + 1] - ts[j] <= gap:
            j += 1
        seg = mon.loc[ts[i]:ts[j]]
        seg = seg[seg["alert"]]
        rows.append(dict(시작=int(ts[i]), 끝=int(ts[j]), 길이=int(ts[j] - ts[i] + 1), 종류="+".join(sorted({k for kk in seg["kind"] for k in kk.split("+")})),
                         최대_bit=round(float(seg["melodic"].max()), 1), 최대_새로움=int(seg["novelty"].max()),
                         주범_채널=seg["top"].value_counts().idxmax()))
        i = j + 1
    return pd.DataFrame(rows, columns=["시작", "끝", "길이", "종류", "최대_bit", "최대_새로움", "주범_채널"])
