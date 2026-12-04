# -*- coding: utf-8 -*-
"""Plotly 차트 모음. 각 함수는 데이터가 없으면 None 을 돌려줍니다."""
from __future__ import annotations

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

from . import lexicon as L

# 현(String)별 고정 색 — 모든 차트에서 같은 색으로 보이게 함
STRING_COLORS = {1: "#4FC3F7", 2: "#81C784", 3: "#FFB74D", 4: "#BA68C8", 5: "#F06292", 6: "#A1887F"}
STRING_LABELS = {i: f"{i} · {L.STRING_INFO[i]['cons']} {L.STRING_INFO[i]['ko']}" for i in range(1, 7)}
LABEL_COLOR = {STRING_LABELS[i]: STRING_COLORS[i] for i in range(1, 7)}

CONF_STYLE = {  # 줄기 질감(Stem Texture) ↔ 신뢰도
    "confirmed": ("확정 (Solid)", "#4FC3F7"),
    "estimated": ("추정 (Dashed, ~?)", "#FFB74D"),
    "unstable": ("불안정 (Zigzag, ??)", "#EF5350"),
    "undetermined": ("미확정 (?)", "#B0BEC5"),
}
ROLE_SYMBOL = {"^": "triangle-up", "_": "triangle-down", "|": "diamond", "": "circle"}
PTYPE_COLOR = {"자음": "#4FC3F7", "모음": "#F06292", "자릿수 표지": "#FFB74D", "소수점": "#81C784"}


def _base(fig, height=380, title=None):
    fig.update_layout(height=height, margin=dict(l=10, r=10, t=60 if title else 20, b=10))
    if title:
        fig.update_layout(title=title)
    return fig


# ─────────────────────────── 어휘 ───────────────────────────
def fig_top_words(freq: pd.DataFrame, n: int = 10):
    if freq.empty:
        return None
    top = freq.head(n).copy()
    top["현"] = top["string"].map(lambda s: STRING_LABELS[int(s)])
    fig = px.bar(top.iloc[::-1], x="count", y="word", orientation="h", color="현",
                 color_discrete_map=LABEL_COLOR, text="count",
                 hover_data={"category": True, "pos_ko": True, "ratio_pct": True, "현": False},
                 labels={"count": "빈도", "word": "단어", "category": "범주",
                         "pos_ko": "품사", "ratio_pct": "비율(%)"})
    fig.update_traces(textposition="outside", cliponaxis=False)
    fig.update_layout(yaxis_title=None, legend_title="현(String)")
    return _base(fig, max(340, 30 * len(top) + 130), f"단어 빈도 TOP {len(top)}")


# ─────────────────────────── 음운 ───────────────────────────
def fig_phoneme_bar(ph: pd.DataFrame):
    if ph["count"].sum() == 0:
        return None
    fig = px.bar(ph, x="phoneme", y="count", color="type_ko", color_discrete_map=PTYPE_COLOR,
                 text="count", category_orders={"phoneme": list(ph["phoneme"])},
                 hover_data={"ratio_pct": True, "ratio_in_type_pct": True, "type_ko": False},
                 labels={"phoneme": "음소", "count": "빈도", "type_ko": "종류",
                         "ratio_pct": "전체 비율(%)", "ratio_in_type_pct": "종류 내 비율(%)"})
    fig.update_traces(textposition="outside", cliponaxis=False)
    fig.update_layout(legend_title="종류")
    return _base(fig, 380, "음소 출현 빈도 (자음 / 모음 / 자릿수 표지 / 소수점)")


def fig_phoneme_donut(summary: pd.DataFrame):
    if summary.empty:
        return None
    fig = px.pie(summary, names="type_ko", values="count", hole=0.55,
                 color="type_ko", color_discrete_map=PTYPE_COLOR)
    fig.update_traces(textinfo="label+percent")
    fig.update_layout(showlegend=False)
    return _base(fig, 340, "음소 종류별 출현 비율")


# ─────────────────────────── 구조 ───────────────────────────
SENT_METRICS = {
    "n_tokens": "좌표 토큰 수", "n_cells": "시간 셀 수",
    "n_chars": "문자 수", "n_unique_words": "고유 단어 수",
}


def fig_sentence_length(sent: pd.DataFrame, metric: str = "n_tokens"):
    if sent.empty:
        return None
    span = int(sent[metric].max() - sent[metric].min()) + 1
    fig = px.histogram(sent, x=metric, nbins=int(min(20, max(5, span))), marginal="box",
                       labels={metric: SENT_METRICS[metric]}, color_discrete_sequence=["#4FC3F7"])
    fig.update_layout(yaxis_title="문장 수", bargap=0.08)
    return _base(fig, 380, f"문장 길이 분포 · {SENT_METRICS[metric]}")


def fig_state_heatmap(matrix: pd.DataFrame):
    if matrix.values.sum() == 0:
        return None
    xl = [f"{d} ({L.VOWELS[d]})" for d in matrix.columns]
    yl = [STRING_LABELS[i] for i in matrix.index]
    fig = px.imshow(matrix.values, x=xl, y=yl, text_auto=True, aspect="auto",
                    color_continuous_scale="Blues",
                    labels=dict(x="프렛(상태 모음)", y="현(자음)", color="빈도"))
    return _base(fig, 380, "현 × 프렛 사용 빈도")


def fig_counts(df: pd.DataFrame, label_col: str, title: str, horizontal: bool = False):
    if df.empty:
        return None
    if horizontal:
        fig = px.bar(df.iloc[::-1], x="count", y=label_col, orientation="h", text="count",
                     labels={"count": "빈도", label_col: ""})
    else:
        fig = px.bar(df, x=label_col, y="count", text="count", labels={"count": "빈도", label_col: ""})
    fig.update_traces(marker_color="#4FC3F7", textposition="outside", cliponaxis=False)
    return _base(fig, 320, title)


# ─────────────────────────── TAB 악보 뷰 ───────────────────────────
def _node_label(r: dict) -> str:
    ids, state, value = r["ids"], r["state"], r["value"]
    if r["string"] in (2, 6) and ids:
        return f"{ids}:{state}" if state else ids
    if state:
        return state
    if pd.notna(value):
        return f"{value:g}"
    return ids or "·"


def fig_tab_view(tokens: pd.DataFrame, transitions: pd.DataFrame, sid: int):
    """Graphical Mode 흉내: X = 시간 셀(Δt), Y = 6현 TAB, 마커 모양 = 줄기 방향, 색 = 신뢰도."""
    t = tokens[(tokens["sent_id"] == sid) & (tokens["token_type"] == "COORD")].copy()
    if t.empty:
        return None
    t["cell_f"] = t["cell"].astype(float)
    t["string_f"] = t["string"].astype(float)
    grp = t.groupby(["cell", "string"])
    t["_k"] = grp.cumcount()
    t["_n"] = grp["tok_id"].transform("size")
    t["x"] = t["cell_f"] + (t["_k"] - (t["_n"] - 1) / 2) * 0.24
    n_cells = int(t["cell"].max())

    fig = go.Figure()

    # 셀 간 전이선: Vector = 실선 / Pulse = 점쇄선 / Jump = 가는 점선
    style = {"Vector": ("solid", 3, "#4FC3F7"), "Pulse": ("dashdot", 2.5, "#F06292"),
             "Jump": ("dot", 1.5, "#90A4AE")}
    seen = set()
    for _, tr in transitions[transitions["sent_id"] == sid].iterrows():
        dash, width, color = style[tr["flux"]]
        fig.add_trace(go.Scatter(
            x=[tr["from_cell"], tr["to_cell"]], y=[tr["string"], tr["string"]], mode="lines",
            line=dict(dash=dash, width=width, color=color), name=f"{tr['flux']} 전이",
            legendgroup=tr["flux"], showlegend=tr["flux"] not in seen, hoverinfo="skip"))
        seen.add(tr["flux"])

    # 노드(좌표): 신뢰도별 trace
    for conf, g in t.groupby("confidence"):
        name, color = CONF_STYLE.get(conf, (conf, "#B0BEC5"))
        recs = g.to_dict("records")
        fig.add_trace(go.Scatter(
            x=g["x"], y=g["string_f"], mode="markers+text", name=name,
            text=[_node_label(r) for r in recs], textposition="middle center",
            textfont=dict(color="#101820", size=12),
            marker=dict(size=36, color=color, line=dict(width=1.5, color="#FFFFFF"),
                        symbol=[ROLE_SYMBOL.get(r["role"], "circle") for r in recs]),
            customdata=[[r["surface"], r["word"], f"{r['category']} ▸ {r['state_meaning']}"
                         + (f" ({r['id_name']})" if r["id_name"] else "")] for r in recs],
            hovertemplate="<b>%{customdata[0]}</b> · %{customdata[1]}<br>%{customdata[2]}<extra></extra>"))

    for i in range(n_cells + 1):                          # 셀 경계선
        fig.add_vline(x=i + 0.5, line_dash="dot", opacity=0.25)
    fig.update_xaxes(tickmode="array", tickvals=list(range(1, n_cells + 1)),
                     ticktext=[f"Δt{i}" for i in range(1, n_cells + 1)],
                     range=[0.5, n_cells + 0.5], showgrid=False, zeroline=False)
    fig.update_yaxes(tickmode="array", tickvals=list(range(1, 7)),
                     ticktext=[STRING_LABELS[i] for i in range(1, 7)],
                     range=[6.6, 0.4], showgrid=True, zeroline=False)
    fig.update_layout(legend=dict(orientation="h", y=-0.12))
    return _base(fig, 470)
