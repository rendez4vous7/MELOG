# -*- coding: utf-8 -*-
"""
악보 렌더러 — README §2.1 Graphical Mode
=========================================
  X축  Jeongganbo 격자: 모든 셀의 폭이 같고, 한 셀 = 고정 시간 Δt.  `||` = 겹세로줄(문장 끝)
  Y축  6현 TAB: 1~6번 줄 = 데이터 범주 (줄 이름은 도메인 팩의 의미).  한 줄 안의 여러 ID 는 세로로 나란히
  노드  숫자 = 프렛(상태) 또는 3현 수치.  줄기: ▲ 출력(^) · ▼ 입력(_) · ◆ 중계(|)
  질감  실선(채운 점) 확정 · 점선(빈 점) 추정 `~?` · 지그재그(×) 불안정 `??` · 회색 빈 점 `?`.  ★ = 강조 `*`
  표시  빨간 띠 = §5.2 불협화(충돌) · 주황 띠 = 예외(도구의 통계 보조)
README 가 Linear 표기를 정의하지 않은 Tie·Slur·Dynamics(f/p)는 그리지 않습니다(명세 보완 제안 P-4, P-6).
"""
from __future__ import annotations

import numpy as np
import plotly.graph_objects as go

from . import lexicon as L

STRING_COLORS = {1: "#4FC3F7", 2: "#81C784", 3: "#FFB74D", 4: "#BA68C8", 5: "#F06292", 6: "#A1887F"}
STATE_COLORS = ["#455A64", "#4FC3F7", "#F06292", "#FFB74D", "#EF5350", "#81C784", "#BA68C8", "#4DB6AC", "#FFD54F", "#ECEFF1"]
SYM = {"^": "triangle-up", "_": "triangle-down", "|": "diamond"}


def _vline(x, w=1, color="rgba(160,170,180,0.25)", dash="dot"):
    return dict(type="line", xref="x", yref="y", x0=x, x1=x, y0=0.3, y1=6.7, line=dict(width=w, color=color, dash=dash))


def _band(t, fill):
    return dict(type="rect", xref="x", yref="y", x0=t - 0.5, x1=t + 0.5, y0=0.3, y1=6.7, fillcolor=fill, line=dict(width=0), layer="below")


def fig_score(st, t0, t1, conflict_ts=(), alert_ts=(), playhead=None, match_ts=()):
    N = st.nodes[(st.nodes["t"] >= t0) & (st.nodes["t"] <= t1)].copy()
    if N.empty:
        return None
    N["k"] = N.groupby(["t", "string"]).cumcount()
    N["n"] = N.groupby(["t", "string"])["t"].transform("size")
    step = np.minimum(0.22, 0.8 / N["n"].clip(lower=1))
    N["y"] = N["string"] + (N["k"] - (N["n"] - 1) / 2) * step
    fret_ko = st.pack["frets_ko"]
    N["txt"] = [
        (f"{int(r.state)}" if r.id == 0 else f"{r.id}:{int(r.state)}") if r.state == r.state
        else (f"{r.value:.4g}" if r.value == r.value else "·") for r in N.itertuples()]
    N["mean"] = [fret_ko[int(r.state)] if r.state == r.state else f"값 {r.value:.4g}{r.unit}" for r in N.itertuples()]
    span = t1 - t0
    shapes, fig = [], go.Figure()
    if span <= 120:
        shapes += [_vline(t - 0.5) for t in range(t0, t1 + 2)]
    for e in st.sent_end:
        if t0 <= e <= t1:
            shapes += [_vline(e + 0.5, 2, "#ECEFF1", "solid"), _vline(e + 0.58, 2, "#ECEFF1", "solid")]
    shapes += [_band(t, "rgba(255,167,38,0.18)") for t in alert_ts if t0 <= t <= t1]
    shapes += [_band(t, "rgba(255,235,59,0.22)") for t in match_ts if t0 <= t <= t1]
    shapes += [_band(t, "rgba(239,83,80,0.28)") for t in conflict_ts if t0 <= t <= t1]
    shapes += [dict(type="line", xref="x", yref="y", x0=t0 - 0.5, x1=t1 + 0.5, y0=s, y1=s, line=dict(width=1, color="rgba(160,170,180,0.45)")) for s in range(1, 7)]

    for conf, grp in N.groupby("confidence"):
        sym = []
        for r in grp.itertuples():
            base = SYM.get(r.role, "circle")
            sym.append("x" if conf == "unstable" else (base + "-open") if conf in ("estimated", "undetermined") else base)
        color = {"estimated": "#FFB74D", "unstable": "#EF5350", "undetermined": "#B0BEC5"}.get(conf)
        fig.add_trace(go.Scatter(
            x=grp["t"], y=grp["y"], mode="markers+text" if span <= 40 else "markers", text=grp["txt"] if span <= 40 else None,
            textposition="middle right", textfont=dict(size=10, color="#CFD8DC"), name={"confirmed": "확정(실선)", "estimated": "추정 ~?(점선)", "unstable": "불안정 ??(지그재그)", "undetermined": "미확정 ?"}[conf],
            marker=dict(size=9, symbol=sym, color=color if color else [STRING_COLORS[s] for s in grp["string"]],
                        line=dict(width=1.5, color=color if color else "#FFFFFF")),
            customdata=np.stack([grp["label"], grp["mean"], grp["mods"]], axis=1),
            hovertemplate="%{customdata[0]}<br>t=%{x} · %{customdata[1]}<br>%{customdata[2]}<extra></extra>"))
    star = N[N["mods"].str.contains("*", regex=False)]
    if len(star):
        fig.add_trace(go.Scatter(x=star["t"], y=star["y"], mode="markers", name="강조 *", marker=dict(symbol="star-open", size=17, color="#FFD54F", line=dict(width=1.5))))
    if playhead is not None and t0 <= playhead <= t1:
        shapes.append(_vline(playhead, 3, "#FFFFFF", "solid"))
    first = N.iloc[0]
    head = f"$DOMAIN {st.domain}" + (f" [{st.pack['unit']}]" if st.pack["unit"] else "") + (f"   {first['ksig']} {first['clef']}".rstrip() if (first["ksig"] or first["clef"]) else "")
    pk = st.pack
    ticks = [f"{s} · {L.STRING_INFO[s]['cons']} · {pk['strings'][s][:26]}" for s in range(1, 7)]
    fig.update_layout(shapes=shapes, height=560, margin=dict(l=10, r=10, t=50, b=10), legend=dict(orientation="h", y=-0.08),
                      annotations=[dict(x=0, y=1.07, xref="paper", yref="paper", text=head, showarrow=False, xanchor="left", font=dict(size=12))])
    fig.update_xaxes(range=[t0 - 0.5, t1 + 0.5], showgrid=False, zeroline=False,
                     title="시간 셀 Δt" + (f" (1셀 = {st.dt * 1000:g}ms)" if st.dt else ""))
    fig.update_yaxes(range=[6.7, 0.3], tickmode="array", tickvals=list(range(1, 7)), ticktext=ticks, showgrid=False, zeroline=False, fixedrange=True)
    return fig


def fig_events(mon, conflict_ts, t0, t1):
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=mon.index, y=mon["melodic"], mode="lines", line=dict(color="#4FC3F7", width=1.2), name="전이 놀람(bit)"))
    hit = mon[mon["alert"]]
    fig.add_trace(go.Scatter(x=hit.index, y=hit["melodic"], mode="markers", marker=dict(color="#FFA726", size=7), name="예외"))
    cts = sorted(conflict_ts)
    fig.add_trace(go.Scatter(x=cts, y=[0] * len(cts), mode="markers", marker=dict(color="#EF5350", size=9, symbol="x"), name="불협화 §5.2"))
    fig.update_layout(shapes=[dict(type="rect", xref="x", yref="paper", x0=t0, x1=t1, y0=0, y1=1, fillcolor="rgba(255,255,255,0.12)", line=dict(width=1, color="#FFFFFF"))],
                      height=190, margin=dict(l=10, r=10, t=10, b=10), legend=dict(orientation="h", y=-0.35), xaxis_title="전체 (흰 틀 = 현재 창)", yaxis_title="bit")
    return fig


def fig_timeline(st):
    """채널 × 시간 상태 지도. 색 = 상태 번호(범주), 값의 크기가 아님."""
    S = st.state
    cols = [c for c in S.columns if S[c].notna().any()]
    if not cols:
        return None
    z = S[cols].T.to_numpy()
    fig = go.Figure(go.Heatmap(z=z, x=S.index, y=cols, zmin=-0.5, zmax=9.5, showscale=False,
                               colorscale=[[i / 10, STATE_COLORS[i]] for i in range(10)] + [[1, STATE_COLORS[9]]],
                               hovertemplate="%{y}<br>t=%{x} · 상태 %{z}<extra></extra>"))
    fig.update_layout(height=max(220, 38 * len(cols) + 90), margin=dict(l=10, r=10, t=10, b=10), xaxis_title="시간 셀 t")
    fig.update_yaxes(autorange="reversed")
    return fig


def fig_heat(df, title, scale="Blues", height=360):
    import plotly.express as px
    if df.empty:
        return None
    fig = px.imshow(df, text_auto=True, aspect="auto", color_continuous_scale=scale)
    fig.update_layout(height=height, margin=dict(l=10, r=10, t=50, b=10), title=title)
    return fig
