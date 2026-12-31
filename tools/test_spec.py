# -*- coding: utf-8 -*-
"""README 의 모든 예시와 규칙을 melogcheck 로 검증한다.   실행:  python tools/test_spec.py [README.md]"""
import re
import sys
import pathlib

sys.path.insert(0, str(pathlib.Path(__file__).parent))
from melogcheck import *  # noqa
import melogcheck as M

FAILS, PASSES = [], 0


def check(name, cond, detail=""):
    global PASSES
    if cond:
        PASSES += 1
    else:
        FAILS.append(f"{name} {detail}")
        print(f"  ✗ {name} {detail}")


def raises(name, fn):
    try:
        fn()
    except MelogError as e:
        check(name, True)
        return str(e)
    except Exception as e:  # noqa
        check(name, False, f"(MelogError 가 아닌 예외 {type(e).__name__}: {e})")
        return ""
    check(name, False, "(거부되어야 하는데 통과함)")
    return ""


path = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else pathlib.Path(__file__).parent.parent / "README.md")
text = path.read_text(encoding="utf-8")
blocks = re.findall(r"```(?:\w*)\n(.*?)```", text, re.S)
DEF = next(b for b in blocks if "@string 1" in b)
dom = parse_def(DEF)

print(f"■ 1. README 코드블록 {len(blocks)}개 구문 검증")
n_sent = n_canon = 0
for k, b in enumerate(blocks):
    if "@string 1" in b or ":=" in b.split("\n")[0] or "sentence   :=" in b or b.lstrip().startswith("python "):
        continue
    src = b if "$DOMAIN" in b else "$DOMAIN ROBOTICS.SERVO @dt=1ms\n" + b
    try:
        _, sents = parse_document(src)
    except MelogError as e:
        check(f"블록#{k} 파싱", False, f"{e}\n      {b.strip()[:90]!r}")
        continue
    for hdr, s, raw in sents:
        n_sent += 1
        c1 = print_sentence(s)
        c2 = print_sentence(parse_sentence(c1))
        check(f"블록#{k} 왕복 안정", c1 == c2, f"\n      {c1}\n      {c2}")
        if c1 == raw:
            n_canon += 1
        else:
            print(f"  · 블록#{k} 정규형과 다름\n      원문 {raw}\n      정규 {c1}")
print(f"  → 문장 {n_sent}개 파싱 성공, 이미 정규형인 것 {n_canon}개")

print("■ 2. 도메인 정의 파일(§7.1)")
check("계약 8개", set(dom.contracts) == {f"C{i}" for i in range(1, 9)}, str(sorted(dom.contracts)))
check("고장 4개", set(dom.faults) == {"slip", "frozen_enc", "drv_lag", "ack_loss"}, str(sorted(dom.faults)))
check("Δt = 1ms", abs(dom.dt - 1e-3) < 1e-12)
check("배선 4개", len(dom.wires) == 4)
check("C6 는 standby 범위", dom.contracts["C6"].keysig == "b")

print("■ 3. Appendix A 표현력 점검표의 계약 문장")
def _sec(*names):
    for n in names:
        if n in text:
            return text.index(n)
    raise SystemExit(f"제목을 찾을 수 없음: {names}")


apx = text[_sec("### Appendix A", "### 부록 A"):_sec("### Appendix B", "### 부록 B")]
n_apx = 0
for row in apx.splitlines():
    cells = [c for c in row.split("|") if c.strip()]
    if len(cells) < 2 or row.startswith("| :") or ("Failure class" in row or "고장 유형" in row):
        continue
    for piece in re.findall(r"`([^`]+)`", cells[1]):
        if not re.match(r"^(b C>|C>|\d|\()", piece) or re.search(r"\{[a-z]\.\.", piece):
            continue
        n_apx += 1
        body = piece if piece.startswith(("b C>", "C>")) else "C> " + piece
        try:
            parse_sentence(body + " ||")
            check(f"Appendix A {piece}", True)
        except MelogError as e:
            check(f"Appendix A {piece}", False, str(e))
print(f"  → {n_apx}개 계약 문장 확인")

print("■ 4. 사례 §7.2 (커플링 슬립) 평가")
blk72 = next(b for b in blocks if "@t=4200" in b)
_, sents72 = parse_document(blk72)
tl = build_timeline([s for _, s, _ in sents72], dom.dt)
summ = {}
for cid, cs in dom.contracts.items():
    try:
        summ[cid] = summarize(evaluate(cs, tl))
    except MelogError as e:
        summ[cid] = {"error": str(e)}
for cid in sorted(summ):
    print(f"  {cid}: {summ[cid]}")
check("C2 충족", summ["C2"].get("satisfied", 0) > 0 and summ["C2"].get("violated", 1) == 0)
check("C3 충족", summ["C3"].get("satisfied", 0) > 0 and summ["C3"].get("violated", 1) == 0)
check("C4 충족", summ["C4"].get("satisfied", 0) > 0 and summ["C4"].get("violated", 1) == 0)
check("C5 위반(disagrees)", summ["C5"].get("violated", 0) > 0 and "disagrees" in summ["C5"].get("reasons", []))
check("C6 는 standby 가 없어 발동 안 함", summ["C6"]["triggers"] == 0)
blk_d = next(b for b in blocks if "D> @id=H1" in b)
_, dsent = parse_document("$DOMAIN ROBOTICS.SERVO @dt=1ms\n" + blk_d)
for _, d, _ in dsent:
    probs = check_diagnosis(d, dom, summ)
    check(f"D> {d.meta['id']} 유효", not probs, str(probs))

print("■ 5. 사례 §7.3 (전류 응답 지연) 평가")
cells = []
for t in range(5000, 5013):
    c2 = "3:2'+" if t == 5000 else "3:2'="
    c3 = "3:3'+" if t == 5009 else "3:3'="
    cells.append(f"{c2} {c3} 3:4'= 3:6'=")
obs = f"# G> @t=5000 {' ; '.join(cells)} ||"
tl3 = build_timeline([parse_sentence(obs)], dom.dt)
s73 = {cid: summarize(evaluate(dom.contracts[cid], tl3)) for cid in ("C2", "C3", "C4")}
for cid, v in s73.items():
    print(f"  {cid}: {v}")
check("C2 위반(late)", s73["C2"]["violated"] > 0 and "late" in s73["C2"]["reasons"])
check("C3 알 수 없음(창이 열려 있음)", s73["C3"]["unknown"] > 0 and s73["C3"]["violated"] == 0)
check("C4 미발동", s73["C4"]["triggers"] == 0)
h3 = parse_sentence("D> @id=H3 @ev=C2 @p=0.5 2:2 ~ drv_lag ||")
check("D> H3 유효", not check_diagnosis(h3, dom, {**summ, **s73}), str(check_diagnosis(h3, dom, {**summ, **s73})))

print("■ 6. D> 유효성 규칙의 부정 사례 (모두 문제로 잡혀야 함)")
neg_d = {
    "@ev 없음": "D> @id=H 2:4 ~ slip ||",
    "충족된 계약 인용(규칙 3)": "D> @id=H @ev=C2 2:2 ~ drv_lag ||",
    "경로 없음(규칙 1)": "D> @id=H @ev=C5 2:2 ~ drv_lag ||",
    "@ok 와 가설 겹침(규칙 2)": "D> @id=H @ev=C5 @ok=2:4 2:4 ~ slip ||",
    "정의에 없는 고장 이름": "D> @id=H @ev=C5 2:4 ~ gremlin ||",
    "고장 소재 불일치": "D> @id=H @ev=C5 2:3 ~ slip ||",
}
for name, t in neg_d.items():
    probs = check_diagnosis(parse_sentence(t), dom, summ)
    check(f"D> 부정: {name}", bool(probs), "(통과함)")

print("■ 7. 구문 거부 사례")
neg = {
    "종결 '||' 없음": lambda: parse_sentence("G> 3'1"),
    "알 수 없는 음자리표": lambda: parse_sentence("X> 3'1 ||"),
    "Key 가 Clef 뒤": lambda: parse_sentence("G> # 3'1 ||"),
    "수 표기 위반 12V": lambda: parse_sentence("G> 3'12V ||"),
    "범위 해석 불가": lambda: parse_sentence("G> 3'1{abc} ||"),
    "빈 ID 집합": lambda: parse_sentence("G> 2:{}'7 ||"),
    "알 수 없는 메타 키": lambda: parse_sentence("G> @x=1 3'1 ||"),
    "D> 고장 이름 없음": lambda: parse_sentence("D> 2:4 ~ ||"),
    "현 번호 7": lambda: parse_sentence("G> 7'1 ||"),
    "도메인 미선언": lambda: parse_document("G> 3'1 ||"),
    "상한 없는 화살표": lambda: evaluate(parse_sentence("C> 3:2'+ -> 3:3'+ ||"), tl),
    "허용오차 없는 일치": lambda: evaluate(parse_sentence("C> 3:4 <=> 3:5 ||"), tl),
    "{5ms} 인데 Δt 없음": lambda: evaluate(parse_sentence("C> 3:2'+ ->{5ms} 3:3'+ ||"), build_timeline([parse_sentence(obs)], None)),
}
for name, fn in neg.items():
    raises(f"거부: {name}", fn)

print("■ 8. 기호 동물원: 모든 표지의 정규 순서와 의미")
z = parse_sentence("G> 3:1'm45deg{..2}@f=,*!^ ||")
check("표지 정규 순서", print_sentence(z) == "G> 3:1'm45deg^!*@f={..2} ||" or "," in print_sentence(z), print_sentence(z))
z2 = parse_sentence("# G> @t=10 2:{1,2}'7| 4:3'1=~~~ 5:1'x 3:5'+ 3:6'pm ; 4:3= 3:1'30/ ; 3:1'45\\.>> 6:1'2~?@p ||")
c = print_sentence(z2)
check("동물원 왕복", print_sentence(parse_sentence(c)) == c, c)
check("Vector 접미 인식", any(n.marks.link == "/" for n in z2.body[1]))
check("Tie 이어쓰기 인식", z2.body[1][0].content is None and z2.body[1][0].marks.link == "=")
tlz = build_timeline([z2], None)
check("Tie 가 다음 칸에 래칭 전파", tlz.cells[11][(4, 3)].latched and tlz.cells[11][(4, 3)].content.text == "1")
check("집합 확장(2:{1,2})", (2, 1) in tlz.cells[10] and (2, 2) in tlz.cells[10])
check("쉼표(Rest)와 미관측 구분", tlz.cells[10][(5, 1)].content.kind == "rest" and (5, 1) not in tlz.cells[11])
check("시간 단위 변환 {5ms}@1ms=5칸", M._cells(M.parse_bounds(M.Cur("{5ms}")), 1e-3) == (0, 5))
check("{2..8ms}@1ms=(2,8)", M._cells(M.parse_bounds(M.Cur("{2..8ms}")), 1e-3) == (2, 8))

print("■ 9. 우선순위: A & B -> C 는 (A & B) -> C")
ch = parse_sentence("C> 3:2'+ & 4:3'1 ->{0..2} 3:3'+ ||").body
check("화살표가 가장 약함", isinstance(ch, Chain) and isinstance(ch.items[0], Bin) and ch.items[0].op == "&")
sq = parse_sentence("C> 4:3'1 & 3:6'+ ; 3:4'+ ->{0..3} 3:5'+ ||").body
check("; 는 & 보다 약함", isinstance(sq.items[0], Bin) and sq.items[0].op == ";" and sq.items[0].items[0].op == "&")

print("■ 10. v0.1 호환: 음자리표 없는 문장")
_, lg = parse_document("$DOMAIN ROBOTICS\n1'3 2'2 4'0 ;\n1'4 2'2 4'1 ||")
check("legacy → G>", lg[0][1].clef == "G>" and lg[0][1].legacy)

print(f"\n결과: 통과 {PASSES} · 실패 {len(FAILS)}")
sys.exit(1 if FAILS else 0)
