# -*- coding: utf-8 -*-
"""examples/ 의 예시를 도메인 정의에 대해 평가하고, 기대한 계약 결과와 D> 유효성을 확인한다.
실행: python tools/check_examples.py   (저장소 루트에서)"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import melogcheck as M  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent.parent / "examples"
dom = M.parse_def((ROOT / "servo.melogdef").read_text(encoding="utf-8"))

EXPECT = {
    "servo_slip.melog": dict(satisfied=["C2", "C3", "C4"], violated={"C5": "disagrees"}),
    "servo_late_current.melog": dict(violated={"C2": "late"}, unknown=["C3"], untriggered=["C4"]),
}
fails = 0
for name, exp in EXPECT.items():
    _, sents = M.parse_document((ROOT / name).read_text(encoding="utf-8"))
    obs = [s for _, s, _ in sents if s.clef[0] in "GF"]
    tl = M.build_timeline(obs, dom.dt)
    summ = {cid: M.summarize(M.evaluate(c, tl)) for cid, c in dom.contracts.items()}
    ok = True
    for cid in exp.get("satisfied", []):
        ok &= summ[cid]["satisfied"] > 0 and summ[cid]["violated"] == 0
    for cid, why in exp.get("violated", {}).items():
        ok &= summ[cid]["violated"] > 0 and why in summ[cid]["reasons"]
    for cid in exp.get("unknown", []):
        ok &= summ[cid]["unknown"] > 0 and summ[cid]["violated"] == 0
    for cid in exp.get("untriggered", []):
        ok &= summ[cid]["triggers"] == 0
    for _, s, _ in sents:
        if s.clef == "D>":
            probs = M.check_diagnosis(s, dom, summ)
            ok &= not probs
            if probs:
                print("   D>", s.meta.get("id"), probs)
    print(("OK   " if ok else "FAIL ") + name)
    fails += 0 if ok else 1
sys.exit(1 if fails else 0)
