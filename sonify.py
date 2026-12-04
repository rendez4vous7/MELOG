# -*- coding: utf-8 -*-
"""
데이터 듣기 — README 의 '기타 TAB' 을 글자 그대로 연주
======================================================
  N번 줄, M번 프렛 = 기타 N번 줄을 M번 프렛에서 누른 음 (표준 튜닝: 1번 E4 · 2번 B3 · 3번 G3 · 4번 D3 · 5번 A2 · 6번 E2)
  프렛 → 반음 (반음계). 한 셀 = 한 박. 셀의 모든 노드가 *동시에* 울림(= 병렬 처리, §2.1).
  이 도구의 소리 설계(README 아님): 직전 셀과 같은 상태면 작게, 바뀌면 크게 · §5.2 불협화/예외는 거친 음 덩어리.
  3현의 수치 값은 프렛이 아니므로 연주하지 않습니다.
"""
from __future__ import annotations

import io
import wave

import numpy as np
import pandas as pd

SR = 22050
OPEN = {1: 64, 2: 59, 3: 55, 4: 50, 5: 45, 6: 40}                 # MIDI: E4 B3 G3 D3 A2 E2
NAMES = "C C# D D# E F F# G G# A A# B".split()


def hz(m):
    return 440.0 * 2 ** ((m - 69) / 12)


def note_name(m):
    return f"{NAMES[m % 12]}{m // 12 - 1}"


def tab_table(st) -> pd.DataFrame:
    rows = []
    for r in st.chan.itertuples():
        if r.kind == "state":
            rows.append({"채널": r.label, "줄": f"{r.string}번 줄", "개방현": note_name(OPEN[r.string]),
                         "프렛 0~9 음역": f"{note_name(OPEN[r.string])} → {note_name(OPEN[r.string] + 9)}"})
    return pd.DataFrame(rows)


def _pluck(freq, n, amp):
    t = np.arange(n) / SR
    tone = sum(np.sin(2 * np.pi * freq * h * t) / h ** 1.2 for h in (1, 2, 3, 4))
    return amp * tone * np.exp(-t / (0.9 if freq < 150 else 0.55)) * np.minimum(1, t * 400)


def render_wav(st, t0, length, cells_per_sec=6.0, extra_ts=(), channels=None):
    cols = [c for c in st.state.columns if st.state[c].notna().any() and (channels is None or c in channels)]
    seg = st.state.loc[t0:t0 + length - 1, cols]
    if seg.empty or not cols:
        raise ValueError("연주할 구간 또는 채널(상태 노드)이 없습니다.")
    strings = {r.label: r.string for r in st.chan.itertuples()}
    step = SR / cells_per_sec
    out = np.zeros(int((len(seg) + 3) * step) + SR)
    for c in cols:
        v = seg[c].to_numpy()
        for k in range(len(v)):
            if np.isnan(v[k]):
                continue
            changed = k == 0 or v[k] != v[k - 1]
            tone = _pluck(hz(OPEN[strings[c]] + int(v[k])), int(1.4 * SR), 0.20 if changed else 0.07)
            s = int(k * step)
            out[s:s + len(tone)] += tone
    for k, t in enumerate(seg.index):
        if t in extra_ts:
            n = int(0.7 * SR)
            tt = np.arange(n) / SR
            burst = 0.25 * sum(np.sin(2 * np.pi * hz(m) * tt) for m in (70, 71, 76)) * np.exp(-tt / 0.25)
            s = int(k * step)
            out[s:s + n] += burst
    out = out[: int((len(seg) + 3) * step)]
    pcm = (out / (float(np.abs(out).max()) or 1.0) * 0.9 * 32767).astype(np.int16)
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())
    return buf.getvalue(), len(pcm) / SR
