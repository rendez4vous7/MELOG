# -*- coding: utf-8 -*-
"""
도메인 팩 (Domain Pack)
========================
README Principle 3: "모든 숫자는 *정의된 도메인*에 따라 프렛 또는 수치로 해석된다."
README §2.1: Δt 는 "활성 도메인 또는 시스템 설정"이 정한다.  §5.2: 충돌은 "미리 정한 우선순위"로 처리한다.
→ 이 모든 '도메인이 정하는 것'을 JSON 파일(도메인 팩)에 담습니다. 문법(언어) 바깥의 *도구 설정*입니다.

  status = "spec"     README 에 표로 적힌 내용 (ROBOTICS 의 현·프렛 의미)
  status = "example"  제가 만든 예시. 해당 분야 전문가가 검토·수정해야 합니다.
"""
from __future__ import annotations

import json
import pathlib

from . import lexicon as L

DOMAIN_DIR = pathlib.Path(__file__).resolve().parent.parent / "domains"
REQUIRED = ("name", "strings", "frets")


def _validate(p: dict):
    for k in REQUIRED:
        if k not in p:
            raise ValueError(f"도메인 팩에 '{k}' 가 없습니다.")
    if len(p["strings"]) != 6:
        raise ValueError("strings 는 6개(1~6현 의미)여야 합니다.")
    if len(p["frets"]) != 10:
        raise ValueError("frets 는 10개(프렛 0~9 의미)여야 합니다.")
    for r in p.get("rules", []):
        for k in ("column", "string", "feature", "edges", "states"):
            if k not in r:
                raise ValueError(f"rules 항목에 '{k}' 가 없습니다: {r}")
        if len(r["states"]) != len(r["edges"]) + 1:
            raise ValueError(f"rules[{r['column']}]: states 개수는 edges 개수 + 1 이어야 합니다.")
        if any(not (0 <= int(s) <= 9) for s in r["states"]):
            raise ValueError(f"rules[{r['column']}]: states 는 0~9 프렛이어야 합니다.")


def normalize(p: dict) -> dict:
    _validate(p)
    ids = {int(s): {int(i): n for i, n in d.items()} for s, d in p.get("ids", {}).items()}
    return dict(
        name=p["name"].upper(), status=p.get("status", "example"), desc=p.get("desc", ""),
        unit=p.get("unit", ""), dt=p.get("dt"),
        strings=dict(zip(range(1, 7), p["strings"])), frets=dict(zip(range(10), p["frets"])),
        frets_ko=dict(zip(range(10), p.get("frets_ko") or p["frets"])),
        ids={s: ids.get(s, {}) for s in range(1, 7)},
        values={k: v for k, v in p.get("values", {}).items()},          # "3:2": {offset, scale, unit}
        rules=p.get("rules", []), conflicts=p.get("conflicts", []),
        interlocks=p.get("interlocks", []), interlock_window=int(p.get("interlock_window", 5)),
        raw=p)


def register(p: dict) -> str:
    n = normalize(p)
    L.DOMAINS[n["name"]] = n
    return n["name"]


def load_all():
    L.DOMAINS.clear()
    register(dict(name="GENERAL", status="spec", desc="README §3 의 일반 의미 (도메인 미특화)",
                  strings=[L.STRING_INFO[i]["category"] for i in range(1, 7)],
                  frets=L.GENERAL_FRETS, frets_ko=L.GENERAL_FRETS_KO))
    for f in sorted(DOMAIN_DIR.glob("*.json")):
        register(json.loads(f.read_text(encoding="utf-8")))


def pack_json(name: str) -> str:
    return json.dumps(L.DOMAINS[name]["raw"], ensure_ascii=False, indent=2)


load_all()
