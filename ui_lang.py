# -*- coding: utf-8 -*-
"""🔧 언어 도구: 형태소·품사 · 어휘·음운 통계 · 문장 TAB 뷰 · 진단·구조 · 사전"""
import pandas as pd
import streamlit as st

from . import charts as C
from . import lexicon as L
from . import stats as S
from .numbers import codec
from .parser import TOKEN_COLUMNS
from .ui import show_df, show_fig


def render_language(res):
    if res is None:
        st.info("데이터가 없습니다.")
        return
    tok, sent, diag = res.tokens, res.sentences, res.diagnostics
    coords = S.coords(tok)
    t_m, t_s, t_t, t_d, t_k = st.tabs(["형태소·품사", "어휘·음운 통계", "문장 TAB 뷰", "진단·구조", "사전·수 표기"])
    with t_m:
        c1, c2 = st.columns([3, 2])
        sel = c1.multiselect("문장 필터 (비우면 전체)", sorted(int(x) for x in sent["sent_id"]), key="mo_sel")
        ops = c2.checkbox("연산자·조표·음자리표 행 포함", False, key="mo_ops")
        default = ["sent_id", "cell", "surface", "reading", "root", "affixes", "pos_ko", "slot", "confidence"]
        cols = st.multiselect("표시할 열", TOKEN_COLUMNS, default=default, key="mo_cols")
        view = tok if ops else coords
        if sel:
            view = view[view["sent_id"].isin(sel)]
        show_df(view[cols] if cols else view, height=560)
        st.caption(f"{len(view):,} 행 · root = 자음 + 상태(수) 모음 · affixes = ID·자릿수·소수점·단위·수식")
    with t_s:
        top_n = st.slider("단어 빈도 TOP N", 5, 30, 10, key="st_top")
        freq, ph = S.word_frequency(tok), S.phoneme_stats(res.phonemes)
        a, b = st.columns([3, 2])
        with a:
            show_fig(C.fig_top_words(freq, top_n), "top_words")
        with b:
            show_fig(C.fig_phoneme_donut(S.phoneme_type_summary(ph)), "ph_donut")
        show_fig(C.fig_phoneme_bar(ph), "ph_bar")
        a, b = st.columns(2)
        with a:
            metric = st.selectbox("문장 길이 기준", list(C.SENT_METRICS), format_func=C.SENT_METRICS.get, key="st_met")
            show_fig(C.fig_sentence_length(sent, metric), "sent_len")
        with b:
            st.write("")
            st.write("")
            show_fig(C.fig_state_heatmap(S.state_matrix(tok)), "heatmap")
        r3 = st.columns(3)
        with r3[0]:
            show_fig(C.fig_counts(S.count_by(coords, "pos_ko", "품사"), "품사", "품사 분포", True), "pos")
        with r3[1]:
            show_fig(C.fig_counts(S.count_by(coords, "slot", "구문 성분"), "구문 성분", "구문 성분 분포", True), "slot")
        with r3[2]:
            show_fig(C.fig_counts(S.count_by(coords, "confidence", "신뢰도"), "신뢰도", "데이터 신뢰도", True), "conf")
        with st.expander("단어 빈도 · 음소 통계 표"):
            show_df(freq)
            show_df(ph)
    with t_t:
        if sent.empty:
            st.info("데이터가 없습니다.")
        else:
            ids = [int(x) for x in sent["sent_id"]]
            lab = {int(r.sent_id): f"#{int(r.sent_id)} · {r.domain} · {r.source[:48]}" for r in sent.itertuples()}
            sid = st.selectbox("문장 선택", ids, format_func=lambda i: lab[i], key="tab_sid")
            show_fig(C.fig_tab_view(tok, res.transitions, sid), f"tab_{sid}")
    with t_d:
        g1, g2, g3, g4 = st.tabs(["진단", "문장 요약", "연산자 관계", "셀 간 상태 변화"])
        with g1:
            if diag.empty:
                st.success("오류·경고가 없습니다.")
            else:
                icon = {"ERROR": "⛔ ERROR", "WARN": "⚠️ WARN", "INFO": "ℹ️ INFO"}
                d = diag.assign(level=diag["level"].map(icon))
                lv_ = st.multiselect("표시 수준", list(icon.values()), default=list(icon.values())[:2], key="dg_lv")
                show_df(d[d["level"].isin(lv_)])
        with g2:
            show_df(sent)
        with g3:
            st.caption("괄호가 안쪽일수록 먼저 결합됩니다. (/ , ~) > -> > & > (+ -)  — §4.4.1")
            show_df(res.relations)
        with g4:
            show_df(res.transitions)
    with t_k:
        dname = st.selectbox("도메인 팩", list(L.DOMAINS), key="dc_dom")
        dom = L.DOMAINS[dname]
        st.caption(f"[{dom['status']}] {dom['desc']} · 단위 [{dom['unit'] or '없음'}] · Δt {dom['dt'] or '미정'}")
        d1, d2 = st.columns(2)
        with d1:
            show_df(pd.DataFrame([dict(현=i, 자음=L.STRING_INFO[i]["cons"], 해석우선=L.STRING_INFO[i]["priority"],
                                       범주=L.STRING_INFO[i]["ko"], 도메인_의미=dom["strings"][i]) for i in range(1, 7)]))
        with d2:
            show_df(pd.DataFrame([dict(프렛=i, 모음=L.VOWELS[i], 한국어=dom["frets_ko"][i], 영어=dom["frets"][i]) for i in range(10)]))
        idrows = [dict(현=s_, ID=i, 이름=n_) for s_ in range(1, 7) for i, n_ in dom["ids"][s_].items()]
        if idrows:
            show_df(pd.DataFrame(idrows))
        show_df(pd.DataFrame([dict(기호=k, 의미=v["ko"], 종류=v["kind"], 근거=v["sec"]) for k, v in L.OPERATORS.items()]))
        out = codec(st.text_input("수 표기 변환기 (예: 1250 · 12.5 · 1B2V5P3r5)", "1250", key="dc_num"))
        if out["ok"]:
            k_ = st.columns(4)
            k_[0].metric("값", f"{out['value']:g}")
            k_[1].metric("평문", out["plain"])
            k_[2].metric("정규 압축형", out["compact"])
            k_[3].metric("음성 단어", out["phonetic"])
        else:
            st.error(out["note"])
