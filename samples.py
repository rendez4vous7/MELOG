# -*- coding: utf-8 -*-
"""내장 샘플 — README 예시와 README 표(ROBOTICS 프렛)만으로 쓴 문장"""

README_EXAMPLE = r"""// README §4.10 의 예시 그대로 (도메인 선언만 추가)
$DOMAIN ROBOTICS
1'3 2'2 4'0 ;
1'4 2'2 4'1 ;
1'5 2'2 4'1 ||
"""

ROBOTICS_HAND = r"""// README 의 ROBOTICS 표(현·프렛)만 사용한 손글씨 문장
$DOMAIN ROBOTICS [deg]

// 1) 활성화(#) · 동작(F>) : 팔꿈치(ID 3) 정방향 회전(출력), 목표값 30°(입력), 이어서 모터 ON, 시퀀스 완료
# F> 1'1 6:2'0 ; 2:3'1^ 3'30_ ; 4'1 5'9 ||

// 2) 충돌 경고(6:3'4)가 *강조*되고, 인과(->)로 어깨 정지(2:2'0) — 도메인 팩의 인터록 규칙과 같은 모양
G> 6:3'4* -> 2:2'0 ||

// 3) §5.2 불협화: 같은 대상(2:1)에 상반된 상태가 한 셀에 동시에
G> 2:1'1 2:1'2 ||

// 4) §5.2 도메인 충돌(팩 정의): 토크 경고인데 모든 관절 정지
G> 6:2'4 2:1'0 2:2'0 2:3'0 2:4'0 ||

// 5) 값(3현): 단위 소문자 부착, 자릿수 표지 1V2P5 = 125
F> 2:2'1^ 3'1V2P5mm_ ||

// 6) 확신도: ?? 불안정 · ~? 추정
G> 6:2'4?? 3'30~? ||
"""

PHONETIC = r"""// §3 단어 생성(자음+모음). README 예시의 'NE' 도 읽힙니다.
$DOMAIN ROBOTICS
NE Toe ; NA Tia ; Mu Lwa ||
"""

VIOLATIONS = r"""// README 를 어긴 입력 — 엄격 모드가 무엇을 잡는지 확인하세요
2:3'1^ ||
$DOMAIN ROBOTICS
2:3'1^ F> ||
F> # 2:3'1 ||
3'0 / ; 3'45 ||
3'50+ ||
4'13 ||
$DOMAIN FOO
2'1 ||
"""

SAMPLES = {
    "README §4.10 예시": README_EXAMPLE,
    "ROBOTICS 손글씨 문장 (README 표)": ROBOTICS_HAND,
    "음성 표기 (NE, Toe …)": PHONETIC,
    "README 위반 모음 (엄격 모드 확인)": VIOLATIONS,
}
