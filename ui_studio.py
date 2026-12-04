# -*- coding: utf-8 -*-
"""🎼 악보 · 🧭 상태 분석 · 📡 실시간 모니터 · 🔍 질의·규칙 · 🔊 듣기"""
import numpy as np
import pandas as pd
import streamlit as st

from . import patterns as P
from . import scoreview as V
from . import sonify
from .ui import show_df, show_fig


def _clamp(key, lo, hi, default):
    st.session_state[key] = int(min(max(st.session_state.get(key, default), lo), hi))


def cell_text(S, t) -> str:
    """컴퓨터가 MELOG 로 말하기: t 셀의 상태 노드를 §4.1 권장 순서로 적는다."""
    n = S.nodes[(S.nodes["t"] == t) & S.nodes["state"].notna()]
    n = n.assign(rank=n["string"].map({1: 0, 6: 0, 2: 1}).fillna(2)).sort_values(["rank", "string", "id"])
    return " ".join(f"{r.key}'{int(r.state)}{r.mods.replace(' ', '')}" for r in n.itertuples())


def read_cells(S, t0, t1, max_cells=8) -> str:
    ko = S.pack["frets_ko"]
    out = []
    for t in range(t0, min(t1, t0 + max_cells - 1) + 1):
        n = S.nodes[S.nodes["t"] == t]
        parts = [f"{r.label} = " + (ko[int(r.state)] if r.state == r.state else f"{r.value:.4g}{r.unit}") + ("〔강조〕" if "*" in r.mods else "") for r in n.itertuples()]
        out.append(f"- **t={t}** ({S.where(t)}) — " + " ／ ".join(parts[:8]) + (f" … 외 {len(parts) - 8}" if len(parts) > 8 else ""))
    return "\n".join(out)


# ═════════════════════ 🎼 악보 ═════════════════════
def _jump(targets):
    i = st.session_state.get("score_jump", 0)
    if i and i - 1 < len(targets):
        st.session_state["score_t0"] = targets[i - 1]


def render_score(S, mon, ev, conf):
    lo, hi, T = int(S.state.index[0]), int(S.state.index[-1]), len(S.state)
    ck = set(conf["t"]) if len(conf) else set()
    c1, c2, c3 = st.columns(3)
    c1.metric("불협화 §5.2 (충돌)", len(ck))
    c2.metric("예외 사건 (통계 보조)", len(ev))
    c3.metric("셀 / 채널", f"{T} / {S.state.shape[1]}")
    c1, c2 = st.columns([2, 3])
    length = c1.slider("창 길이(셀)", min(10, T), min(160, T), min(60, T), key="score_len")
    jumps = [("⚡ 예외 " + f"t={r.시작}–{r.끝} · {r.종류} · {r.주범_채널}", int(r.시작)) for r in ev.sort_values("최대_bit", ascending=False).head(15).itertuples()]
    jumps += [("🔴 불협화 " + f"t={t} · {conf.loc[conf['t'] == t, '내용'].iloc[0][:30]}", int(t)) for t in sorted(ck)[:10]]
    names = ["(직접 이동)"] + [j[0] for j in jumps]
    c2.selectbox("사건으로 이동", range(len(names)), format_func=lambda i: names[i], key="score_jump", on_change=_jump,
                 args=([max(lo, j[1] - length // 3) for j in jumps],))
    maxs = max(lo, hi - length + 1)
    _clamp("score_t0", lo, maxs, lo)
    t0 = st.slider("시작 위치 t", lo, maxs, key="score_t0") if maxs > lo else lo
    t1 = min(hi, t0 + length - 1)
    show_fig(V.fig_events(mon, ck, t0, t1), "ov")
    mt = st.session_state.get("match_ts") or []
    show_fig(V.fig_score(S, t0, t1, ck, set(mon.index[mon["alert"]]), None, set(mt)), "score")
    st.caption("▲ 출력(^) ▼ 입력(_) ◆ 중계(|) · 채운 점 = 확정 / 빈 점 = 추정 `~?` / × = 불안정 `??` · ★ = 강조 `*` · "
               "빨간 띠 = §5.2 불협화 · 주황 띠 = 예외 · 노란 띠 = 질의 결과 · 이중 세로선 = `||` · 줄 이름 = 도메인 팩 의미. "
               "Tie·Slur·f/p 는 README 에 Linear 표기가 없어 그리지 않습니다.")
    with st.expander("이 창을 한국어로 읽기", expanded=True):
        st.markdown(read_cells(S, t0, t1))
    with st.expander("컴퓨터가 이 구간을 MELOG 로 받아 적기 (처음 6셀)"):
        st.code("G> " + " ; ".join(cell_text(S, t) for t in range(t0, min(t1, t0 + 5) + 1)) + " ||", language="text")


# ═════════════════════ 🧭 상태 분석 ═════════════════════
def render_state(S):
    ko = S.pack["frets_ko"]
    show_fig(V.fig_timeline(S), "tl")
    st.caption("색 = 상태 번호(논리 상태, 범주). 값의 크기가 아닙니다. 0 회색 · 1 하늘 · 2 분홍 · 3 주황 · 4 빨강 …")
    cols = [c for c in S.state.columns if S.state[c].notna().any()]
    if not cols:
        st.info("상태(프렛) 채널이 없습니다.")
        return
    ch = st.selectbox("채널", cols, key="stt_ch")
    s = S.state[ch].dropna().astype(int)
    runs = (s != s.shift()).cumsum()
    dwell = s.groupby(runs).agg(["first", "size"]).groupby("first")["size"].mean()
    occ = s.value_counts(normalize=True).sort_index()
    show_df(pd.DataFrame({"상태": occ.index, "의미(도메인)": [ko[i] for i in occ.index], "비율(%)": (occ.values * 100).round(1),
                          "평균 체류(셀)": [round(float(dwell.get(i, 0)), 1) for i in occ.index]}))
    m = pd.crosstab(s.shift().iloc[1:].astype(int), s.iloc[1:], rownames=["이전"], colnames=["다음"])
    lab = lambda i: f"{i} {ko[i][:7]}"
    m.index, m.columns = [lab(i) for i in m.index], [lab(i) for i in m.columns]
    show_fig(V.fig_heat(m, f"상태 전이 횟수 · {ch}", "Blues", 360), "stt_tr")
    rare = [(a, b, int(c)) for a, row in pd.crosstab(s.shift().iloc[1:].astype(int), s.iloc[1:]).iterrows() for b, c in row.items() if 0 < c <= 2]
    if rare:
        st.markdown("**드문 전이 (≤2회)** — 예외 후보")
        show_df(pd.DataFrame([(f"{a} {ko[a]}", f"{b} {ko[b]}", c) for a, b, c in rare[:12]], columns=["이전 상태", "다음 상태", "횟수"]))
    if len(cols) > 1:
        c1, c2 = st.columns(2)
        a_, b_ = c1.selectbox("채널 A", cols, key="stt_a"), c2.selectbox("채널 B", cols, index=1, key="stt_b")
        both = S.state[[a_, b_]].dropna().astype(int)
        ct = pd.crosstab(both[a_], both[b_], rownames=[a_], colnames=[b_])
        ct.index, ct.columns = [lab(i) for i in ct.index], [lab(i) for i in ct.columns]
        show_fig(V.fig_heat(ct, "두 채널의 상태 동시 출현 (어떤 상태 조합이 자주 함께 나타나는가)", "Viridis", 360), "stt_co")


# ═════════════════════ 📡 실시간 ═════════════════════
def _live_body(S, mon, ev, conf, rules, win, step, playing):
    lo, hi = int(S.state.index[0]), int(S.state.index[-1])
    pos = int(min(max(st.session_state.get("live_pos", lo), lo), hi))
    if playing and pos < hi:
        pos = min(hi, pos + step)
        st.session_state["live_pos"] = pos
    new = st.slider("재생 위치 (지금)", lo, hi, pos, key=f"live_slider_{pos}")
    if new != pos:
        pos = new
        st.session_state["live_pos"] = pos
    r = mon.loc[pos]
    ck = set(conf["t"]) if len(conf) else set()
    state = "⚪ 학습 중" if r["learning"] else ("🔴 불협화(§5.2)" if pos in ck else (f"🟠 예외 · {r['kind']}" if r["alert"] else "🟢 안정"))
    m = st.columns(4)
    m[0].metric("상태", state)
    m[1].metric("전이 놀람", f"{r['melodic']:.1f} bit")
    m[2].metric("조합 새로움", int(r["novelty"]))
    m[3].metric("주목 채널", r["top"] if not r["learning"] else "—")
    st.markdown("**컴퓨터의 현황 보고 (MELOG)**")
    st.code("G> " + cell_text(S, pos) + " ||", language="text")
    show_fig(V.fig_score(S, max(lo, pos - win + 1), pos, ck, set(mon.index[mon["alert"]]), pos), f"live_{pos % 2}")
    viol = [(rule, v[v["시작"] <= pos]) for rule, v in rules.items()]
    rows = [dict(규칙=rule, 지금까지_발동=len(v), 위반=int((v["판정"] == "위반").sum())) for rule, v in viol]
    if rows:
        st.markdown("**인터록 규칙 현황** (지금까지)")
        show_df(pd.DataFrame(rows))
    past = ev[ev["시작"] <= pos].tail(5)
    if len(past):
        st.markdown("**최근 예외 사건**")
        show_df(past)


def render_monitor(S, mon, ev, conf, rules):
    st.markdown("저장된 데이터를 **한 셀씩 흘려보내며**, 컴퓨터가 *그 시점까지의 과거만* 보고 판단합니다 (README 의 '실시간 변화' 시나리오).")
    c1, c2, c3, c4 = st.columns(4)
    playing = c1.checkbox("▶ 자동 재생", key="live_play")
    step = c2.slider("한 번에 진행(셀)", 1, 10, 2, key="live_step")
    every = c3.slider("갱신 간격(초)", 0.3, 3.0, 0.8, 0.1, key="live_every")
    win = c4.slider("보이는 창(셀)", 15, 100, 40, key="live_win")
    if st.button("⏮ 처음으로", key="live_reset"):
        st.session_state["live_pos"] = int(S.state.index[0])
    if hasattr(st, "fragment"):
        def live_panel():
            _live_body(S, mon, ev, conf, rules, win, step, playing)
        try:
            st.fragment(run_every=(every if playing else None))(live_panel)()
            return
        except TypeError:
            pass
    if playing:
        st.info("이 Streamlit 버전은 자동 재생을 지원하지 않습니다. 슬라이더로 직접 옮기세요 (pip install -U streamlit).")
    _live_body(S, mon, ev, conf, rules, win, step, False)


# ═════════════════════ 🔍 질의·규칙 ═════════════════════
def _make_pattern(S):
    t = int(st.session_state.get("q_t", int(S.state.index[0])))
    n = int(st.session_state.get("q_n", 1))
    st.session_state["q_text"] = " ; ".join(cell_text(S, x) for x in range(t, min(int(S.state.index[-1]), t + n - 1) + 1))


def render_query(S, ev):
    lo, hi = int(S.state.index[0]), int(S.state.index[-1])
    st.markdown("**패턴과 규칙을 MELOG 문법 그대로** 씁니다.  `2:1'4` 상태 4 · `2:1?` 보고만 되면 됨(§4.3 `?`) · `2:1'4*` 강조 표시 · "
                "`a ; b` 이 순서로 연속 · `A -> B` 인과 인터록")
    st.markdown("#### 🔍 장면 찾기")
    e = ev.sort_values("최대_bit", ascending=False)
    _clamp("q_t", lo, hi, int(e.iloc[0]["시작"]) if len(e) else lo)
    if "q_text" not in st.session_state:
        _make_pattern(S)
    c1, c2, c3 = st.columns(3)
    c1.number_input("기준 시점 t", lo, hi, key="q_t", step=1)
    c2.slider("장면 길이(셀)", 1, 5, 1, key="q_n")
    c3.write("")
    c3.button("🧬 이 순간으로 질의문 만들기", on_click=_make_pattern, args=(S,), key="q_make")
    st.text_area("패턴 (MELOG)", key="q_text", height=90)
    mm = st.slider("허용 불일치 (채널 수)", 0, 4, 1, key="q_mm")
    if st.button("🔍 찾기", key="q_go", type="primary"):
        try:
            r = P.find_matches(S, P.parse_pattern(st.session_state["q_text"]), mm)
            st.session_state["q_res"] = r
            st.session_state["match_ts"] = [t for a, b in zip(r["시작"], r["끝"]) for t in range(a, b + 1)]
        except ValueError as ex:
            st.error(str(ex))
    r = st.session_state.get("q_res")
    if r is not None:
        st.success(f"{len(r)}건 — 🎼 악보 탭에서 노란 띠로 표시됩니다.")
        show_df(r, height=240)
    st.markdown("#### 🛡 인터록 규칙 (`앞 장면 -> 뒤 장면`)")
    default = "\n".join(S.pack.get("interlocks", []))
    st.text_area("규칙 (한 줄에 하나)", default, key=f"rules_{S.domain}", height=90)
    win = st.number_input("시간 창 W (셀) — README 에 `->` 의 시간 정의가 없어 도메인 팩 값을 씁니다", 1, 1000, int(S.pack.get("interlock_window", 5)), key=f"rw_{S.domain}")
    for line in [x.strip() for x in st.session_state[f"rules_{S.domain}"].splitlines() if x.strip()]:
        try:
            v = P.check_rule(S, line, int(win))
            st.markdown(f"`{line}` → 발동 {len(v)}회 · **위반 {int((v['판정'] == '위반').sum())}회**")
            if int((v["판정"] == "위반").sum()):
                show_df(v[v["판정"] == "위반"], height=160)
        except ValueError as ex:
            st.error(f"`{line}`: {ex}")


# ═════════════════════ 🔊 듣기 ═════════════════════
def render_listen(S, mon):
    lo, hi = int(S.state.index[0]), int(S.state.index[-1])
    st.markdown("README 의 **기타 TAB 을 그대로 연주**합니다: N번 줄 M번 프렛 = 기타 N번 줄 M번 프렛의 음. 한 셀 = 한 박, 셀 안의 노드는 동시에. "
                "상태가 바뀌면 크게, 같으면 작게. 불협화·예외는 거친 음 덩어리. (3현 수치 값은 프렛이 아니라 연주하지 않음)")
    ev_ts = set(mon.index[mon["alert"]])
    first = min(ev_ts) if ev_ts else lo
    _clamp("listen_t0", lo, hi, max(lo, first - 25))
    c1, c2, c3 = st.columns(3)
    t0 = c1.number_input("시작 t", lo, hi, key="listen_t0", step=1)
    length = c2.slider("길이(셀)", min(10, hi - lo + 1), min(300, hi - lo + 1), min(100, hi - lo + 1), key="listen_len")
    speed = c3.slider("속도 (셀/초)", 2, 16, 6, key="listen_speed")
    if st.button("▶ 연주 생성", key="listen_go", type="primary"):
        try:
            wav, secs = sonify.render_wav(S, int(t0), int(length), speed, ev_ts)
            st.session_state["wav"] = (wav, secs, int(t0), int(length))
        except ValueError as ex:
            st.error(str(ex))
    if st.session_state.get("wav"):
        wav, secs, a, n = st.session_state["wav"]
        st.audio(wav, format="audio/wav")
        st.caption(f"t={a}–{a + n - 1} · {secs:.1f}초")
    st.caption("한계: 같은 줄에 여러 ID 가 있으면(예: 2번 줄의 관절 4개) 같은 프렛은 같은 음이라 *한 음으로 합쳐 들립니다* — TAB 을 글자 그대로 연주한 결과입니다.")
    with st.expander("줄·음역 대응"):
        show_df(sonify.tab_table(S))
