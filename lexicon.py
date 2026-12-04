# -*- coding: utf-8 -*-
"""
MELOG 명세 사전 — README 에 *적혀 있는 것만* 담습니다.
(도메인별 의미는 domain.py 의 '도메인 팩'이 채우는 DOMAINS 레지스트리에 들어갑니다.)
"""
from __future__ import annotations

# §3 String(자음) = 데이터 범주,  §4.7 해석 우선순위
STRING_INFO = {
    1: dict(cons="N", category="Time / Order / Frequency", ko="시간·순서·주파수", pos="TIM", slot="TIME", priority="Fret"),
    2: dict(cons="T", category="Subject / Object / Variable", ko="주체·대상·변수", pos="SUB", slot="TOPIC", priority="ID"),
    3: dict(cons="K", category="Value / Quantity / Range", ko="값·수량·범위", pos="NUM", slot="VALUE", priority="Value"),
    4: dict(cons="M", category="Status / Attribute / Property", ko="상태·속성", pos="STA", slot="STATE", priority="Fret"),
    5: dict(cons="L", category="Relation / Logic / Operation", ko="관계·논리·연산", pos="REL", slot="ACTION", priority="Fret"),
    6: dict(cons="S", category="Environment / Background / Domain", ko="환경·배경·영역", pos="ENV", slot="BACKGROUND", priority="ID"),
}
CONS_TO_STRING = {v["cons"]: k for k, v in STRING_INFO.items()}
CONSONANTS = [STRING_INFO[i]["cons"] for i in range(1, 7)]

# §4.1 문장 슬롯 순서 [Time/Background][Subject^][Action][Object_][Conclusion] 의 권장 순위(제 해석)
SLOT_RANK = {"TIME": 0, "BACKGROUND": 0, "SUBJECT": 1, "TOPIC": 1, "VALUE": 2, "STATE": 2, "ACTION": 2,
             "RELAY": 2, "OBJECT": 3}
POS_TAGS = {"TIM": "시간사", "SUB": "체언(주체·대상)", "NUM": "수량사", "STA": "상태사", "REL": "관계·연산사",
            "ENV": "환경사", "MOD": "수식 접사", "OP": "연산자", "KEY": "조표", "CLEF": "음자리표",
            "DOM": "영역 표지", "UNK": "미상"}
SLOT_KO = {"SUBJECT": "주어(^ 출력)", "OBJECT": "목적어(_ 입력)", "RELAY": "중계(| 실시간)", "TIME": "시간",
           "TOPIC": "주제어", "VALUE": "값", "STATE": "상태", "ACTION": "동작", "BACKGROUND": "배경"}

# §3 Fret(모음) = 논리 상태 (일반 의미)
VOWELS = {0: "a", 1: "e", 2: "i", 3: "o", 4: "u", 5: "oi", 6: "ʌ", 7: "ɯ", 8: "y", 9: "wa"}
VOWEL_TO_FRET = {v: k for k, v in VOWELS.items()}
GENERAL_FRETS = ["Neutral / Origin", "Positive / Internal / Forward", "Negative / External / Backward",
                 "Repeat / Set / Multiple", "Deep / Lower / Fixed", "Expansion / Upper / Modified",
                 "Interior / Auxiliary / Waiting", "Horizontal / Equilibrium / Pending",
                 "Focus / Emphasis / Special", "Complex / Complete / Total"]
GENERAL_FRETS_KO = ["중립·원점", "긍정·내부·전진", "부정·외부·후진", "반복·묶음·다수", "깊음·하위·고정",
                    "확장·상위·수정", "내부·보조·대기", "수평·평형·보류", "집중·강조·특수", "복합·완전·전체"]

# §4.5 자릿수 표지
PLACE_MARKERS = {"B": dict(phon="b", power=1000), "V": dict(phon="v", power=100), "P": dict(phon="p", power=10)}

# §2.2 입출력 표지
ROLE_MARKERS = {"^": dict(ko="출력(Up-stem) · 주격", slot="SUBJECT"),
                "_": dict(ko="입력(Down-stem) · 목적격", slot="OBJECT"),
                "|": dict(ko="중계·실시간(Through-stem)", slot="RELAY")}

# §4.3 / §4.4 연산자.  kind: binary(두 노드 사이) / postfix(앞 노드에 붙음)
OPERATORS = {
    "/":   dict(ko="Vector · 연속 전이(Slur)", kind="binary", sec="§2.2 §4.3"),
    ",":   dict(ko="Pulse · 이산 점프", kind="binary", sec="§2.2"),
    "~":   dict(ko="연결 · 소속", kind="binary", sec="§4.3"),
    "->":  dict(ko="인과 관계(Slur)", kind="binary", sec="§4.3"),
    "&":   dict(ko="동시 발생 · 선택적 병렬", kind="binary", sec="§4.3"),
    "+":   dict(ko="증가", kind="binary", sec="§4.3"),
    "-":   dict(ko="감소", kind="binary", sec="§4.3"),
    "!":   dict(ko="부정(정지)", kind="postfix", sec="§4.3"),
    "*":   dict(ko="강조(임계점)", kind="postfix", sec="§4.3"),
    "?":   dict(ko="질문 · 미확정", kind="postfix", sec="§4.3"),
    "??":  dict(ko="진동 오류(Zigzag·불안정)", kind="postfix", sec="§4.3"),
    "~?":  dict(ko="추정값(Dashed)", kind="postfix", sec="§4.3"),
    "~~~": dict(ko="비브라토(허용오차 내 진동)", kind="postfix", sec="§2.1"),
    ">>":  dict(ko="크레셴도(가속)", kind="postfix", sec="§4.3"),
    "<<":  dict(ko="데크레셴도(감속)", kind="postfix", sec="§4.3"),
    "\\":  dict(ko="미세 보정(Fine Calibration)", kind="postfix", sec="§4.4"),
    ".":   dict(ko="단일 펄스 실행", kind="postfix", sec="§4.4"),
}
# §4.4.1 결합 강도(큰 수가 먼저). README 표에 없는 ',' '~' 는 '/' 와 같은 Flux 계열로 둔 제 가정.
BIND = {"/": 5, ",": 5, "~": 5, "->": 4, "&": 3, "+": 2, "-": 2}
ASSUMED_BIND = {",", "~"}
RELATION_KO = {"/": "벡터(연속 전이)", ",": "펄스(이산 점프)", "~": "연결·소속", "->": "인과",
               "&": "동시·병렬", "+": "증가 결합", "-": "감소 결합"}

# §5.1 조표 / §4.2 음자리표
KEY_SIGS = {"#": "Sharp · 시스템 활성화 / 가중치 증가 모드", "b": "Flat · 대기 / 보수·감소 모드",
            "♮": "Natural · 이전 문맥 변수 전체 초기화"}
CLEFS = {"G>": "High Clef · 상태 선언(정적 관측 데이터)", "F>": "Low Clef · 동작 선언(동적 에너지 흐름)"}

DOMAINS: dict = {}          # domain.py 가 도메인 팩을 등록하는 레지스트리
