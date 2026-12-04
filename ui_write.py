# -*- coding: utf-8 -*-
"""✍️ 작성·변환: 에디터 + 한국어 풀이 · 측정값→MELOG 변환 · 도메인 팩 편집"""
import json

import pandas as pd
import streamlit as st

from . import domain
from . import lexicon as L
from .convert import convert
from .demo import DEMOS
from .explain import explain_sentence
from .io_utils import read_numeric_csv
from .ui import show_df


def _apply():
    st.session_state["editor"] = st.session_state["cv"].text
    st.session_state["cv_msg"] = "✅ 에디터에 적용했습니다. 🎼 악보 탭을 여세요."


def render_write(res):
    s1, s2, s3 = st.tabs(["📝 문장 작성·한국어 풀이", "🧪 측정값 → MELOG 변환", "🧩 도메인 팩 편집"])
    with s1:
        cl, cr = st.columns([5, 6], gap="medium")
        with cl:
            st.text_area("MELOG 소스", key="editor", height=640, label_visibility="collapsed")
            st.caption("`$DOMAIN 이름 [단위]` 로 시작 · `;` 시간 셀 · `||` 문장 끝 · `//` 주석(도구 전처리, README 문법 아님)")
        with cr:
            st.markdown("##### 📖 한국어 풀이")
            if res is None or res.sentences.empty:
                st.info("왼쪽에 MELOG 를 쓰거나 🚀 시작하기의 데모를 누르세요.")
            else:
                sent = res.sentences
                ids = [int(x) for x in sent["sent_id"]]
                lab = {int(r.sent_id): f"#{int(r.sent_id)} · {r.domain} · {r.source[:50]}" for r in sent.itertuples()}
                sid = st.selectbox("문장 선택", ids, format_func=lambda i: lab[i], key="explain_sid")
                st.markdown(explain_sentence(res, sid))
    with s2:
        st.caption("README: 측정값을 *논리 상태*로 변환해 기록합니다. 변환 규칙(어느 값이 어느 프렛인가)은 **도메인 팩**이 정합니다 — 전문가가 정의·검토하세요.")
        src = st.radio("데이터", ["데모", "CSV 업로드"], horizontal=True, key="cv_src")
        df, pack = None, None
        if src == "데모":
            dn = st.selectbox("데모", list(DEMOS), key="cv_demo")
            df, info = DEMOS[dn]()
            pack = info["domain"]
            st.caption(info["desc"])
        else:
            up = st.file_uploader("수치 CSV (첫 줄 = 열 이름)", type=["csv"], key="cv_up")
            if up is not None:
                try:
                    df = read_numeric_csv(up)
                except Exception as e:  # noqa: BLE001
                    st.error(f"CSV 를 읽지 못했습니다: {e}")
        if df is not None:
            packs = [n for n, d in L.DOMAINS.items() if d["rules"] or d["values"]]
            if not packs:
                st.warning("변환 규칙이 있는 도메인 팩이 없습니다. '🧩 도메인 팩 편집'에서 만드세요.")
            else:
                pack = st.selectbox("도메인 팩", packs, index=packs.index(pack) if pack in packs else 0, key="cv_pack")
                d = L.DOMAINS[pack]
                st.caption(f"[{d['status']}] {d['desc']}")
                window = st.slider("한 문장당 시간 셀 수", 5, 60, 20, key="cv_win")
                if st.button("🔄 MELOG 로 변환", key="cv_run", type="primary"):
                    try:
                        st.session_state["cv"] = convert(df, pack, window)
                        st.session_state.pop("cv_msg", None)
                    except ValueError as e:
                        st.error(str(e))
        cv = st.session_state.get("cv")
        if cv is not None:
            st.divider()
            k = list(cv.stats)
            for c_, k_ in zip(st.columns(len(k)), k):
                c_.metric(k_, f"{cv.stats[k_]:,}" if isinstance(cv.stats[k_], int) else cv.stats[k_])
            st.caption("문자 비율은 1 안팎(또는 그 이하)입니다 — 이 변환의 이득은 글자 수가 아니라 *의미 있는 상태로 읽히는 것*입니다.")
            show_df(cv.report)
            st.code(cv.text[:1500] + ("\n…" if len(cv.text) > 1500 else ""), language="text")
            st.button("✅ 에디터로 보내기", on_click=_apply, key="cv_apply", type="primary")
            if st.session_state.get("cv_msg"):
                st.success(st.session_state["cv_msg"])
    with s3:
        st.caption("도메인 팩 = README 의 '정의된 도메인'. 현·프렛 의미, ID 이름, 단위, Δt, 변환 규칙, 충돌, 인터록을 JSON 으로 정의합니다.")
        name = st.selectbox("팩", list(L.DOMAINS), key="pk_sel")
        txt = st.text_area("JSON", domain.pack_json(name), height=420, key=f"pk_txt_{name}")
        c1, c2 = st.columns(2)
        if c1.button("적용(등록)", key="pk_apply"):
            try:
                st.success(f"'{domain.register(json.loads(txt))}' 등록 완료")
                st.cache_data.clear()
            except Exception as e:  # noqa: BLE001
                st.error(f"팩 오류: {e}")
        up = c2.file_uploader("팩 JSON 업로드", type=["json"], key="pk_up")
        if up is not None:
            try:
                st.success(f"'{domain.register(json.loads(up.getvalue().decode('utf-8')))}' 등록 완료")
                st.cache_data.clear()
            except Exception as e:  # noqa: BLE001
                st.error(f"팩 오류: {e}")
        st.markdown("**규칙 형식**: `rules`: `{column, string, id, feature, edges, states, emphasize}` — feature 는 `value`·`diff:k`·`pct:k`·`rollstd:k`·`rollmean:k`, "
                    "`states` 는 구간마다의 프렛(개수 = edges + 1). `values`: `{\"3:ID\": {column, offset, scale, unit}}`.")
