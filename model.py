# -*- coding: utf-8 -*-
"""파싱 결과 → 시간 × 채널 *상태 스트림*. (프렛은 논리 상태(범주)로 다룹니다 — 크기 순서를 가정하지 않음)"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from . import lexicon as L


@dataclass
class Stream:
    domain: str
    pack: dict
    cells: pd.DataFrame          # t, sent_id, cell
    chan: pd.DataFrame           # key, string, id, label, name, kind
    state: pd.DataFrame          # T × label   (0–9, 보고 없으면 NaN)
    value: pd.DataFrame          # T × label   (3현 수치, 도메인 팩으로 복원한 값; 없으면 NaN)
    emph: pd.DataFrame           # T × label   (* 표시 여부)
    nodes: pd.DataFrame          # 악보에 그릴 노드 목록
    syntax_conflict: set         # 파서가 잡은 §5.2 Dissonance 의 t
    sent_end: set

    def where(self, t: int) -> str:
        r = self.cells[self.cells["t"] == t]
        return f"문장 #{int(r['sent_id'].iloc[0])} Δt{int(r['cell'].iloc[0])}" if len(r) else ""

    @property
    def dt(self):
        return self.pack.get("dt")


def build_stream(res, domain: str | None = None) -> Stream | None:
    tok = res.tokens
    co = tok[tok["token_type"] == "COORD"]
    if co.empty:
        return None
    domain = domain or co["domain"].value_counts().index[0]
    co = co[co["domain"] == domain]
    if co.empty:
        return None
    pack = L.DOMAINS[domain]
    cells = co[["sent_id", "cell"]].drop_duplicates().sort_values(["sent_id", "cell"]).reset_index(drop=True)
    cells["t"] = range(len(cells))
    co = co.merge(cells, on=["sent_id", "cell"])
    recs = []
    for r in co.itertuples():
        for i in (r.ids.split(",") if r.ids else [""]):
            key = f"{int(r.string)}:{i}" if i else str(int(r.string))
            name = r.id_name if (r.id_name and "," not in r.id_name) else ""
            st = float(r.state) if (r.state and len(r.state) == 1) else np.nan
            v = r.decoded if pd.notna(r.decoded) else r.value
            recs.append((int(r.t), key, int(r.string), int(i) if i else 0, name, st, v, r.role, r.confidence,
                         r.modifiers, r.clef, r.key, r.unit))
    N = pd.DataFrame(recs, columns=["t", "key", "string", "id", "name", "state", "value", "role", "confidence",
                                    "mods", "clef", "ksig", "unit"])
    chan = (N.groupby("key").agg(string=("string", "first"), id=("id", "first"),
                                 name=("name", lambda s: next((v for v in s if v), "")),
                                 unit=("unit", lambda s: next((v for v in s if v), "")),
                                 has_state=("state", lambda s: s.notna().any()),
                                 has_value=("value", lambda s: s.notna().any())).reset_index())
    chan = chan.sort_values(["string", "id"]).reset_index(drop=True)
    chan["label"] = [f"{k} {n}".strip() for k, n in zip(chan["key"], chan["name"])]
    chan["kind"] = np.where(chan["has_state"], "state", "value")
    lab = dict(zip(chan["key"], chan["label"]))
    N["label"] = N["key"].map(lab)
    T = len(cells)
    st = N.pivot_table(index="t", columns="label", values="state", aggfunc="last").reindex(range(T))
    va = N.pivot_table(index="t", columns="label", values="value", aggfunc="last").reindex(range(T))
    em = N.assign(e=N["mods"].str.contains("*", regex=False)).pivot_table(index="t", columns="label", values="e", aggfunc="max").reindex(range(T)).fillna(False).astype(bool)
    order = list(chan["label"])
    st = st.reindex(columns=[c for c in order if c in st.columns])
    va = va.reindex(columns=[c for c in order if c in va.columns])
    em = em.reindex(columns=order, fill_value=False)
    d = res.diagnostics
    d = d[d["message"].str.startswith("Dissonance")]
    tmap = {(int(a), int(b)): int(t) for a, b, t in zip(cells["sent_id"], cells["cell"], cells["t"])}
    syn = {tmap[(int(r.sent_id), int(r.cell))] for r in d.itertuples() if (int(r.sent_id), int(r.cell)) in tmap}
    ends = set(cells.groupby("sent_id")["t"].max().astype(int))
    return Stream(domain, pack, cells, chan, st, va, em, N, syn, ends)
