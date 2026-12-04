# -*- coding: utf-8 -*-
"""
MELOG Workbench — README 문법에 충실한 MELOG 읽기·악보·모니터·질의 도구
실행:  streamlit run app.py
"""
import hashlib

import pandas as pd
import streamlit as st

from melog import lexicon as L
from melog import patterns as P
from melog import stats as ST
from melog.convert import convert
from melog.demo import DEMOS
from melog.guide import GUIDE_MD
from melog.io_utils import load_uploaded, to_csv_bytes, to_excel_bytes
from melog.model import build_stream
from melog.monitor import domain_conflicts, events, run_monitor
from melog.parser import analyze_text
from melog.samples import SAMPLES
from melog.specnotes import SPEC_MD
from melog.ui import download, show_df
from melog.ui_lang import render_language
from melog.ui_studio import render_listen, render_monitor, render_query, render_score, render_state
from melog.ui_write import render_write

st.set_page_config(page_title="MELOG Workbench", page_icon="🎼", layout="wide", initial_sidebar_state="expanded")
st.markdown("""<style>
.block-container { padding-top: 1.2rem; padding-bottom: 2rem; }
textarea { font-family: 'JetBrains Mono','D2Coding','Consolas',monospace !important; font-size: 0.88rem !important; }
div[data-testid="stMetric"] { background: rgba(127,127,127,0.08); border-radius: 8px; padding: 8px 14px; }
</style>""", unsafe_allow_html=True)

MODES = {"자동 감지 (문장별)": "auto", "Linear (기호)": "linear", "Phonetic (발음)": "phonetic"}
DATA_KEYS = ["match_ts", "q_res", "q_text", "q_t", "wav", "live_pos", "score_t0", "listen_t0", "score_jump", "cv"]


@st.cache_data(show_spinner=False)
def c_analyze(text, mode, strict, fb):
    return analyze_text(text, mode=mode, default_domain=fb, strict=strict)


@st.cache_data(show_spinner=False)
def c_stream(text, mode, strict, fb, domain):
    return build_stream(c_analyze(text, mode, strict, fb), domain)


@st.cache_data(show_spinner="상태 스트림을 분석하는 중…")
def c_monitor(text, mode, strict, fb, domain, warmup, q, h):
    S = c_stream(text, mode, strict, fb, domain)
    mon = run_monitor(S, warmup, 6.0, h, q)
    rules = {}
    for r in S.pack.get("interlocks", []):
        try:
            rules[r] = P.check_rule(S, r, S.pack.get("interlock_window", 5))
        except ValueError:
            pass
    return mon, events(mon), domain_conflicts(S), rules


def _quick(name):
    df, info = DEMOS[name]()
    cr = convert(df, info["domain"])
    st.session_state["editor"] = cr.text
    st.session_state["quick_msg"] = (f"✅ '{name}' → 도메인 팩 `{info['domain']}` 규칙으로 MELOG 변환 완료 "
                                     f"({cr.stats['채널수']}채널 × {cr.stats['시간셀']}셀). 위쪽 **🎼 악보** 탭을 여세요.")


if "editor" not in st.session_state:
    df0, info0 = DEMOS[list(DEMOS)[2]]()
    st.session_state["editor"] = convert(df0, info0["domain"]).text


def _load_sample():
    st.session_state["editor"] = SAMPLES[st.session_state["sample_choice"]]


def _on_upload():
    f = st.session_state.get("uploader")
    if f is not None:
        st.session_state["editor"] = load_uploaded(f)


text = st.session_state["editor"]
sig = hashlib.md5(text.encode("utf-8")).hexdigest()
if st.session_state.get("sig") != sig:
    for k in DATA_KEYS:
        st.session_state.pop(k, None)
    st.session_state["sig"] = sig

with st.sidebar:
    st.title("🎼 MELOG Workbench")
    st.caption("README 문법에 충실 · 도메인 팩으로 확장")
    st.selectbox("내장 샘플", list(SAMPLES), key="sample_choice")
    st.button("샘플 불러오기", on_click=_load_sample)
    st.file_uploader("MELOG TXT / CSV 업로드", type=["txt", "csv"], key="uploader", on_change=_on_upload,
                     help="측정값 CSV 는 ✍️ → '측정값→MELOG 변환' 에서 올리세요.")
    st.subheader("문법 검증")
    strict = st.checkbox("엄격 모드 (README 위반 = 오류)", True, key="sb_strict",
                         help="끄면 도메인 미선언 등을 경고로 낮추고 아래 기본 도메인을 씁니다.")
    fb = st.selectbox("기본 도메인 (엄격 모드가 꺼졌을 때만)", list(L.DOMAINS), key="sb_fb")
    mode = MODES[st.radio("표기 방식", list(MODES), key="sb_mode")]

res = c_analyze(text, mode, strict, fb) if text.strip() else None
doms = sorted(set(res.tokens.loc[res.tokens["token_type"] == "COORD", "domain"])) if res is not None else []
with st.sidebar:
    st.subheader("악보·모니터 설정")
    dsel = st.selectbox("악보로 볼 도메인", doms or ["—"], key="sb_dom")
    warm = st.slider("워밍업(셀) — 이 동안 규칙을 배움", 10, 100, 20, key="sb_warm")
    q = st.select_slider("예외 민감도 (과거 분포의 상위 분위수)", [0.95, 0.98, 0.99, 0.995, 0.999], value=0.99, key="sb_q")
    h = st.slider("조합 새로움 최소 (채널 수)", 1, 5, 2, key="sb_h")

S, why = None, ""
if res is None or not doms:
    why = "분석할 좌표가 없습니다. 🚀 시작하기의 데모 버튼을 누르거나 ✍️ 탭에서 MELOG 를 쓰세요."
else:
    S = c_stream(text, mode, strict, fb, dsel)
    if S is None or not S.state.notna().any().any():
        why, S = "상태(프렛) 채널이 없어 악보·모니터를 만들 수 없습니다 (3현 수치 채널만 있음).", None
    elif len(S.state) < 12:
        why, S = f"시간 셀이 {len(S.state)}개뿐입니다 (최소 12).", None
if S is not None:
    mon, ev, conf, rules = c_monitor(text, mode, strict, fb, dsel, warm, q, h)


def need():
    if S is None:
        st.info(why)
    return S is not None


st.markdown("### 🎼 MELOG Workbench")
if res is not None and not res.sentences.empty:
    nerr = int((res.diagnostics["level"] == "ERROR").sum()) if not res.diagnostics.empty else 0
    nw = int((res.diagnostics["level"] == "WARN").sum()) if not res.diagnostics.empty else 0
    m = st.columns(5)
    m[0].metric("문장", len(res.sentences))
    m[1].metric("시간 셀", int(res.sentences["n_cells"].sum()))
    m[2].metric("README 위반(오류)", nerr)
    m[3].metric("경고", nw)
    m[4].metric("도메인", ", ".join(doms) or "—")

(t_start, t_score, t_state, t_live, t_query, t_listen, t_write, t_spec, t_lang, t_export) = st.tabs(
    ["🚀 시작하기", "🎼 악보", "🧭 상태 분석", "📡 실시간 모니터", "🔍 질의·규칙", "🔊 듣기", "✍️ 작성·변환", "🧾 명세 대조", "🔧 언어 도구", "💾 내보내기"])

with t_start:
    st.markdown("#### 데모로 바로 체험")
    st.caption("측정값 → (도메인 팩 규칙) → MELOG 문장 → 악보·모니터까지 자동입니다.")
    for col, name in zip(st.columns(len(DEMOS)), DEMOS):
        col.button(name, on_click=_quick, args=(name,), key=f"quick_{name}")
    if st.session_state.get("quick_msg"):
        st.success(st.session_state["quick_msg"])
    st.divider()
    st.markdown(GUIDE_MD)
with t_score:
    if need():
        render_score(S, mon, ev, conf)
with t_state:
    if need():
        render_state(S)
with t_live:
    if need():
        render_monitor(S, mon, ev, conf, rules)
with t_query:
    if need():
        render_query(S, ev)
with t_listen:
    if need():
        render_listen(S, mon)
with t_write:
    render_write(res)
with t_spec:
    if res is not None and not res.diagnostics.empty:
        bad = res.diagnostics[res.diagnostics["level"].isin(["ERROR", "WARN"])]
        st.markdown(f"#### 이 입력의 README 위반·경고 ({len(bad)}건)")
        if len(bad):
            show_df(bad, height=220)
        else:
            st.success("엄격 검증을 통과했습니다.")
    st.markdown(SPEC_MD)
with t_lang:
    render_language(res)
with t_export:
    if res is None:
        st.info("데이터가 없습니다.")
    else:
        freq, ph = ST.word_frequency(res.tokens), ST.phoneme_stats(res.phonemes)
        tables = {"Morphology": res.tokens, "Sentences": res.sentences, "WordFreq": freq, "Phonemes": ph,
                  "Relations": res.relations, "Transitions": res.transitions, "Diagnostics": res.diagnostics}
        if S is not None:
            tables.update({"States": S.state.rename_axis("t").reset_index(), "Monitor": mon.rename_axis("t").reset_index(),
                           "Events": ev, "Conflicts_5.2": conf})
            if rules:
                tables["Interlocks"] = pd.concat([v.assign(규칙=k) for k, v in rules.items()])
        st.markdown(f"**전체 결과 Excel** (시트 {len(tables)}개)")
        download("⬇️ 분석 결과 Excel", to_excel_bytes(tables), "melog_analysis.xlsx",
                 "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", "dl_x")
        pick = st.selectbox("표 하나만 CSV 로", list(tables), key="ex_pick")
        download(f"⬇️ {pick}.csv (UTF-8 BOM)", to_csv_bytes(tables[pick]), f"melog_{pick.lower()}.csv", "text/csv", "dl_c")
        download("⬇️ MELOG 원문 (.txt)", text.encode("utf-8"), "melog_source.txt", "text/plain", "dl_t")
        download("⬇️ 명세 대조·보완 제안 (.md)", SPEC_MD.encode("utf-8"), "SPEC_NOTES.md", "text/markdown", "dl_s")
