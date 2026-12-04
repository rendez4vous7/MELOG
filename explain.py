# -*- coding: utf-8 -*-
"""MELOG 문장을 한국어로 '풀어 읽어' 주는 해석기 (도메인 팩의 의미를 사용)"""
from __future__ import annotations

import pandas as pd

from . import lexicon as L

ROLE_KO = {"^": "출력", "_": "입력", "|": "중계"}
CONF_KO = {"estimated": "추정값", "unstable": "불안정", "undetermined": "미확정"}
MOD_KO = {"!": "정지·부정", "*": "강조(임계점)", "~~~": "허용오차 내 진동", ">>": "가속", "<<": "감속",
          "\\": "미세 보정", ".": "단일 펄스"}
CLEF_KO = {"G>": "관측(상태 보고)", "F>": "동작(명령·흐름)"}
KEY_KO = {"#": "활성화·가중 모드", "b": "대기·보수 모드"}
LEVEL_ICON = {"ERROR": "⛔", "WARN": "⚠️", "INFO": "ℹ️"}


def coord_reading(r: dict) -> str:
    info = L.STRING_INFO[r["string"]]
    who = r["id_name"] or (f"ID {r['ids']}" if r["ids"] else "")
    head = info["ko"] + (f"·{who}" if who else "")
    dec, val, unit = r.get("decoded"), r["value"], r["unit"]
    if dec is not None:
        body = f"{dec:.4g}{unit}"
    elif val is not None:
        body = f"{val:g}{unit}"
    elif r["state"]:
        body = r["state_ko"] or r["state_meaning"]
    else:
        body = ""
    text = f"{head} = {body}" if body else head
    notes = []
    if r["role"]:
        notes.append(ROLE_KO[r["role"]])
    if r["confidence"] in CONF_KO:
        notes.append(CONF_KO[r["confidence"]])
    notes += [MOD_KO[m] for m in r["modifiers"].split() if m in MOD_KO]
    return text + (f"  〔{', '.join(notes)}〕" if notes else "")


def _short(r) -> str:
    return r["reading"].split("  〔")[0]


def explain_sentence(res, sid: int, max_cells: int = 30) -> str:
    srow = res.sentences[res.sentences["sent_id"] == sid]
    if srow.empty:
        return ""
    s = srow.iloc[0]
    t = res.tokens[res.tokens["sent_id"] == sid]
    co = t[t["token_type"] == "COORD"]
    out = [f"**문장 #{sid}** · 도메인 `{s['domain']}` · {s['mode']} 표기 · 시간 셀 {s['n_cells']}개 · 좌표 {s['n_tokens']}개"]
    ctx = [CLEF_KO[c] for c in sorted(set(co["clef"])) if c in CLEF_KO] + [KEY_KO[k] for k in sorted(set(co["key"])) if k in KEY_KO]
    if ctx:
        out.append("- 선언: " + " / ".join(ctx))
    for slot, label in (("SUBJECT", "주어(출력 ^)"), ("OBJECT", "목적어(입력 _)"), ("RELAY", "중계 |")):
        sub = co[co["slot"] == slot]
        if not sub.empty:
            out.append(f"- **{label}**: " + " ｜ ".join(_short(r) for _, r in sub.head(4).iterrows()) + (" …" if len(sub) > 4 else ""))
    out += ["", "**시간 순서대로 읽기**"]
    cells = sorted({int(c) for c in co["cell"]})
    for cell in cells[:max_cells]:
        rows = co[co["cell"] == cell]
        parts = [r["reading"] for _, r in rows.head(8).iterrows()]
        out.append(f"- **Δt{cell}** — " + "  ／  ".join(parts) + (f" … 외 {len(rows) - 8}개" if len(rows) > 8 else ""))
    if len(cells) > max_cells:
        out.append(f"- … 이후 {len(cells) - max_cells}개 셀 생략")
    rel = res.relations[res.relations["sent_id"] == sid]
    if not rel.empty:
        out += ["", "**연산자 관계** (괄호 안쪽이 먼저 결합)"]
        out += [f"- Δt{r['cell']}: `{r['expr']}` → {r['relation']}" for _, r in rel.drop_duplicates("expr").head(12).iterrows()]
    tr = res.transitions[res.transitions["sent_id"] == sid]
    if not tr.empty:
        out += ["", "**셀 사이 상태 변화 (Quantized Jump, §4.9)**"]
        for _, r in tr.head(10).iterrows():
            ids = f" ID {r['ids']}" if r["ids"] else ""
            delta = f" (Δ{r['delta']:+g})" if pd.notna(r["delta"]) else ""
            out.append(f"- Δt{r['from_cell']}→Δt{r['to_cell']} · {r['string']}현{ids}: {r['from_value']} → {r['to_value']}{delta}")
        if len(tr) > 10:
            out.append(f"- … 외 {len(tr) - 10}건")
    dg = res.diagnostics[(res.diagnostics["sent_id"] == sid) & (res.diagnostics["level"] != "INFO")]
    if not dg.empty:
        out += ["", "**진단**"] + [f"- {LEVEL_ICON[r['level']]} {r['message']}" for _, r in dg.head(10).iterrows()]
    return "\n".join(out)
