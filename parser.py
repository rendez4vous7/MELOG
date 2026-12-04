# -*- coding: utf-8 -*-
"""
MELOG 파서 (README 엄격 준수)
==============================
입력 → 문장(||) → 시간 셀(;) → 토큰 → 연산자 우선순위 트리 → 좌표별 형태소·품사·의미(도메인 팩) → 진단

진단 메시지에는 README 절 번호(§)를 붙입니다.  README 가 정의하지 않은 것은 *추측해 받아들이지 않고*
오류/경고로 알립니다(strict=True 기본).  '제 해석'이 들어간 곳은 INFO 로 표시합니다.
"""
from __future__ import annotations

import re
from collections import defaultdict
from dataclasses import dataclass, field
from typing import Optional

import pandas as pd

from . import domain as _domain  # noqa: F401  (도메인 팩 레지스트리 로드)
from . import lexicon as L
from .explain import coord_reading
from .numbers import fret_text_to_phonemes, parse_number

COMMENT_RE = re.compile(r"//.*$")                     # 주석은 README 에 없는 '도구용 전처리'
DOMAIN_RE = re.compile(r"^\s*\$DOMAIN\s+([A-Za-z_0-9]+)\s*(?:\[([^\]]*)\])?\s*$")
LOCAL_DOMAIN_RE = re.compile(r"^\s*\(([A-Za-z_0-9]+)\)")
VALUE = r"(?:\d+B)?(?:\dV)?(?:\dP)?\d*(?:r\d+)?"
TOKEN_RE = re.compile(
    r"""
    (?P<ws>\s+)
  | (?P<domain>\([A-Za-z_0-9]+\))
  | (?P<clef>[GF]>)
  | (?P<key>♮|\#|(?<![\w'])b(?=\s|$|[GF]>))
  | (?P<coord>(?P<s>[1-6])(?::(?P<ids>\d+(?:,\d+)*))?(?:'(?P<fret>""" + VALUE + r""")(?P<unit>[a-z%°]+)?)?(?P<role>[\^_|])?)
  | (?P<op>~~~|->|>>|<<|\?\?|~\?|[+\-!*?~&/\\.,])
    """,
    re.X,
)
# §3 단어 생성: 자음 + 모음 (README 예시 'NE' 처럼 대문자도 허용)
WORD_RE = re.compile(r"(?<!\w)([NTKMLS])((?i:oi|wa|[aeiouyʌɯbvpr])*)(?![\w'])")
PH_PIECE = re.compile(r"oi|wa|[aeiouyʌɯ]|[bvp]|r")
POSTFIX = {o for o, v in L.OPERATORS.items() if v["kind"] == "postfix"}
LABEL_KO = dict(CAT="범주", ID="ID", STATE="상태", NUM="수", PLACE="자릿수", DEC="소수점", UNIT="단위", MOD="수식")

TOKEN_COLUMNS = [
    "sent_id", "cell", "chain", "tok_id", "domain", "token_type", "surface", "reading", "word", "root", "affixes",
    "morphemes", "string", "consonant", "category", "ids", "id_name", "state", "state_meaning", "state_ko",
    "value", "decoded", "num_form", "unit", "role", "slot", "pos", "pos_ko", "modifiers", "confidence",
    "clef", "key", "gloss"]
SENT_COLUMNS = ["sent_id", "line", "domain", "mode", "n_cells", "n_tokens", "n_unique_words", "n_chars",
                "terminated", "errors", "warnings", "dissonance", "source"]
REL_COLUMNS = ["sent_id", "cell", "chain", "operator", "relation", "left", "right", "expr"]
TRANS_COLUMNS = ["sent_id", "from_cell", "to_cell", "flux", "string", "ids", "target", "from_value", "to_value", "delta"]
DIAG_COLUMNS = ["level", "sent_id", "cell", "message", "snippet"]
PHON_COLUMNS = ["sent_id", "cell", "tok_id", "word", "phoneme", "ptype"]


@dataclass
class Coord:
    text: str
    string: int
    ids: list
    has_colon: bool
    fret: Optional[str]
    unit: str
    role: str
    start: int
    end: int
    dom_name: str
    key: str = ""
    clef: str = ""
    mods: list = field(default_factory=list)
    chain: int = 0

    @property
    def canon(self) -> str:
        s = str(self.string)
        if self.has_colon:
            s += ":" + ",".join(str(i) for i in self.ids)
        if self.fret is not None:
            s += "'" + self.fret + self.unit
        return s + self.role + "".join(self.mods)


@dataclass
class Op:
    sym: str
    start: int
    end: int


@dataclass
class AnalysisResult:
    tokens: pd.DataFrame
    sentences: pd.DataFrame
    relations: pd.DataFrame
    transitions: pd.DataFrame
    diagnostics: pd.DataFrame
    phonemes: pd.DataFrame


class Collector:
    def __init__(self, strict: bool):
        self.strict = strict
        self.tokens, self.phonemes, self.relations = [], [], []
        self.transitions, self.diags, self.sentences = [], [], []
        self.tok_id = 0
        self._seen: set = set()

    def diag(self, level, sid, cell, msg, snippet=""):
        if level == "INFO":
            if msg in self._seen:
                return
            self._seen.add(msg)
        self.diags.append(dict(level=level, sent_id=sid, cell=cell, message=msg, snippet=snippet))

    def rule(self, sid, cell, msg, snippet=""):          # strict 에서는 오류, 아니면 경고
        self.diag("ERROR" if self.strict else "WARN", sid, cell, msg, snippet)


# ───────────────────── 1. 문장 분리 ─────────────────────
def split_sentences(text: str, default_domain: str = "") -> list[dict]:
    """`$DOMAIN` 은 다음 `$DOMAIN` 이나 입력 끝까지 유효 (README 의 '세션 종료' 표기가 없어서). `||` = 문장 종결."""
    out, g_dom, g_unit, buf, start = [], default_domain, "", [], None

    def flush(term):
        nonlocal buf, start
        raw = " ".join(buf).strip()
        if raw:
            out.append(dict(raw=raw, line=start, domain=g_dom, unit=g_unit, terminated=term))
        buf, start = [], None

    for ln, line in enumerate(text.splitlines(), 1):
        line = COMMENT_RE.sub("", line)
        if not line.strip():
            continue
        m = DOMAIN_RE.match(line)
        if m:
            flush(False)
            g_dom, g_unit = m.group(1).upper(), (m.group(2) or "").strip()
            continue
        parts = line.split("||")
        for i, part in enumerate(parts):
            if part.strip():
                start = start or ln
                buf.append(part.strip())
            if i < len(parts) - 1 and buf:
                flush(True)
    flush(False)
    return out


# ───────────────────── 2. 음성 표기 ─────────────────────
def looks_phonetic(text: str) -> bool:
    return "'" not in text and bool(WORD_RE.search(text))


def phonetic_to_linear(text: str, col: Collector, sid: int) -> str:
    """§3·§4.5·§4.8:  `NE` → `1'1`,  `Toe` → `2'31`,  `Kebivoip` → `3'1B2V5P`."""
    def conv(m):
        cons, rest = m.group(1), m.group(2).lower()
        digits, i = [], 0
        while i < len(rest):
            pm = PH_PIECE.match(rest, i)
            if not pm:
                col.diag("ERROR", sid, 0, f"음성 표기 오류: '{m.group(0)}'", m.group(0))
                return m.group(0)
            tok, i = pm.group(0), pm.end()
            digits.append(str(L.VOWEL_TO_FRET[tok]) if tok in L.VOWEL_TO_FRET else (tok.upper() if tok in "bvp" else "r"))
        return str(L.CONS_TO_STRING[cons]) + ("'" + "".join(digits) if digits else "")
    return WORD_RE.sub(conv, text)


# ───────────────────── 3. 토큰화 ─────────────────────
def tokenize(cell: str) -> list[dict]:
    toks, pos, n = [], 0, len(cell)
    while pos < n:
        m = TOKEN_RE.match(cell, pos)
        if m is None:
            end = pos
            while end < n and not cell[end].isspace():
                end += 1
            toks.append(dict(kind="unk", text=cell[pos:end], start=pos, end=end, m=None))
            pos = end
            continue
        kind = next(k for k in ("ws", "domain", "clef", "key", "coord", "op") if m.group(k) is not None)
        toks.append(dict(kind=kind, text=m.group(0), start=m.start(), end=m.end(), m=m))
        pos = m.end()
    return toks


def make_coord(t, ctx, dom_name) -> Coord:
    m = t["m"]
    ids_txt = m.group("ids")
    return Coord(text=t["text"], string=int(m.group("s")), ids=[int(x) for x in ids_txt.split(",")] if ids_txt else [],
                 has_colon=ids_txt is not None, fret=m.group("fret"), unit=m.group("unit") or "",
                 role=m.group("role") or "", start=t["start"], end=t["end"], dom_name=dom_name,
                 key=ctx["key"], clef=ctx["clef"])


# ───────────────────── 4. 연산자 트리 (§4.4.1) ─────────────────────
def build_tree(seq):
    pos = 0

    def parse(min_bind):
        nonlocal pos
        left = seq[pos]
        pos += 1
        while pos < len(seq) and L.BIND[seq[pos].sym] >= min_bind:
            op = seq[pos]
            pos += 1
            left = (op.sym, left, parse(L.BIND[op.sym] + 1))
        return left
    return parse(0)


def render(n) -> str:
    return n.canon if isinstance(n, Coord) else f"({render(n[1])} {n[0]} {render(n[2])})"


def walk(n, out):
    if isinstance(n, tuple):
        walk(n[1], out)
        walk(n[2], out)
        out.append(n)


# ───────────────────── 5. 좌표 하나 ─────────────────────
def describe_coord(c: Coord, base_unit: str):
    dom = L.DOMAINS[c.dom_name]
    s, sinfo = c.string, L.STRING_INFO[c.string]
    cons, notes = sinfo["cons"], []
    ids, fret = list(c.ids), (c.fret or None)
    if c.fret == "":
        notes.append(("ERROR", "틱(')만 있고 상태/값이 없습니다 (§2.2.1)"))
    state, value, num_form, implicit = "", None, "", False

    def numeric(txt):
        nonlocal value, num_form
        pr = parse_number(txt)
        if pr.ok:
            value, num_form = pr.value, ("compact" if pr.compact else "plain")
            if pr.note:
                notes.append(("INFO", f"'{txt}': {pr.note}"))
        else:
            notes.append(("ERROR", f"수치 '{txt}' 해석 불가 — {pr.note} (§4.5 §4.6)"))

    if fret is not None:
        digits = fret.isdigit()
        if s == 3:                                                 # §4.7: 3현은 항상 물리량
            numeric(fret)
        elif s in (2, 6) and not c.has_colon:                      # §4.7: ID 우선
            if not digits:
                notes.append(("ERROR", f"{s}현(ID 우선)에는 숫자 프렛만 쓸 수 있습니다: '{fret}'"))
            else:
                implicit = True
                ids, state = ([int(fret)], "") if len(fret) == 1 else ([int(fret[:-1])], fret[-1])
                if len(fret) > 1:
                    notes.append(("INFO", "2·6현의 `2'31` 형태(ID+상태 연속)는 §4.8 발음 규칙에서 유추한 해석입니다 — 명세 보완 제안 P-8"))
        elif digits and len(fret) == 1:
            state = fret
        else:                                                      # §4.7: 9 초과 = 수치 또는 복합 상태(도메인 정의)
            numeric(fret)
            if s in (4, 5) and digits:
                notes.append(("WARN", f"{s}현 '{fret}': 수치인지 복합 상태인지 도메인 정의가 필요합니다. 복합 상태는 관계 합성(예 `4'1&4'3`)을 권장합니다 (§4.7)"))

    id_dict = dom["ids"].get(s, {})
    id_names = [id_dict.get(i, "") for i in ids]
    state_meaning = " + ".join(dom["frets"][int(d)] for d in state) if state else ("수치" if value is not None else "")
    state_ko = " + ".join(dom["frets_ko"][int(d)] for d in state) if state else ""

    if c.has_colon and ids:
        seqs, id_len = [str(i) + (fret or "") for i in ids], len(str(ids[0]))
    else:
        seqs = [fret or ""]
        id_len = (1 if len(fret) == 1 else len(fret) - 1) if (implicit and fret) else 0
    words, phonemes = [], []
    for seq in seqs:
        ph = [(cons, "C")] + fret_text_to_phonemes(seq)
        words.append("".join(p for p, _ in ph))
        phonemes.extend(ph)

    segs = [(cons, "CAT")]
    for idx, ch in enumerate(seqs[0]):
        if idx < id_len:
            segs.append((L.VOWELS[int(ch)], "ID"))
        elif ch.isdigit():
            segs.append((L.VOWELS[int(ch)], "NUM" if value is not None else "STATE"))
        elif ch in L.PLACE_MARKERS:
            segs.append((L.PLACE_MARKERS[ch]["phon"], "PLACE"))
        elif ch == "r":
            segs.append(("r", "DEC"))
    if c.unit:
        segs.append((c.unit, "UNIT"))
    segs += [(m_, "MOD") for m_ in c.mods]

    vmap = dom["values"].get(f"{s}:{ids[0]}") if ids else None
    decoded = None
    if value is not None and vmap and "offset" in vmap:
        decoded = float(vmap["offset"]) + value * float(vmap.get("scale", 1))
    unit = c.unit or ((vmap or {}).get("unit", "") if decoded is not None else "") or (
        base_unit if (s == 3 and value is not None) else "")

    pos = "NUM" if s == 3 else sinfo["pos"]
    slot = L.ROLE_MARKERS[c.role]["slot"] if c.role else sinfo["slot"]
    conf = ("unstable" if "??" in c.mods else "estimated" if "~?" in c.mods else
            "undetermined" if "?" in c.mods else "confirmed")
    word = "·".join(words)
    row = dict(
        token_type="COORD", surface=c.canon, word=word,
        root="".join(f for f, t in segs if t in ("CAT", "STATE", "NUM")),
        affixes=" · ".join(f"{f}[{LABEL_KO[t]}]" for f, t in segs if t not in ("CAT", "STATE", "NUM")),
        morphemes=" + ".join(f"{f}({LABEL_KO[t]})" for f, t in segs),
        string=s, consonant=cons, category=dom["strings"][s], ids=",".join(str(i) for i in ids),
        id_name=", ".join(n for n in id_names if n), state=state, state_meaning=state_meaning, state_ko=state_ko,
        value=value, decoded=decoded, num_form=num_form, unit=unit, role=c.role, slot=slot, pos=pos,
        pos_ko=L.POS_TAGS[pos], modifiers=" ".join(c.mods), confidence=conf, clef=c.clef, key=c.key,
        domain=c.dom_name, gloss=f"{sinfo['ko']} ▸ {state_meaning}" if state_meaning else sinfo["ko"],
        _phon=phonemes, _skey=(state, value))
    row["reading"] = coord_reading(row)
    return row, notes


def simple_row(kind, text, pos, gloss, **extra):
    return dict(token_type=kind, surface=text, reading=gloss, pos=pos, pos_ko=L.POS_TAGS[pos], gloss=gloss, **extra)


# ───────────────────── 6. 시간 셀 ─────────────────────
def parse_cell(col, sid, cell_no, text, ctx, dom_name, base_unit):
    entries, items = [], []
    for t in tokenize(text):
        k = t["kind"]
        if k == "ws":
            continue
        if k == "domain":
            col.rule(sid, cell_no, "(DOMAIN) 지역 재정의는 문장 맨 앞, Key Signature 바로 앞에만 쓸 수 있습니다 (§4.0)", t["text"])
            entries.append((t["start"], simple_row("DOMAIN", t["text"], "DOM", "위치 위반 — 무시됨")))
        elif k == "clef":
            if ctx["seen_coord"]:
                col.rule(sid, cell_no, "음자리표(Clef)는 좌표보다 앞에 와야 합니다 (§4.1)", t["text"])
            ctx["clef"] = t["text"]
            entries.append((t["start"], simple_row("CLEF", t["text"], "CLEF", L.CLEFS[t["text"]])))
        elif k == "key":
            if ctx["seen_coord"] or ctx["clef"]:
                col.rule(sid, cell_no, "조표(Key Sig)는 Clef·좌표보다 앞에 와야 합니다 (§4.1)", t["text"])
            if t["text"] == "♮":
                ctx["key"], ctx["clef"] = "", ""
            else:
                ctx["key"] = t["text"]
            entries.append((t["start"], simple_row("KEY", t["text"], "KEY", L.KEY_SIGS[t["text"]])))
        elif k == "unk":
            hint = ""
            prev = items[-1] if items else None
            if t["text"][0] in "BVP" and isinstance(prev, Coord) and prev.end == t["start"]:
                hint = " (자릿수 표지는 최상위 단위부터: 1250 → 1B2V5P, §4.5)"
            elif t["text"][0].isdigit():
                hint = " (현 번호는 1–6)"
            col.diag("ERROR", sid, cell_no, f"알 수 없는 기호 '{t['text']}'{hint}", t["text"])
            entries.append((t["start"], simple_row("UNK", t["text"], "UNK", "해석 불가")))
        elif k == "coord":
            ctx["seen_coord"] = True
            items.append(make_coord(t, ctx, dom_name))
        else:
            items.append(Op(t["text"], t["start"], t["end"]))

    # 셀 경계의 연산자: README 는 '/' 가 셀(;)을 넘는 표기를 정의하지 않음
    for edge in (0, -1):
        if items and isinstance(items[edge], Op) and (edge == 0 or items[edge].sym not in POSTFIX):
            op = items.pop(edge)
            msg = (f"'{op.sym}' 가 셀 경계에 있습니다. README 는 Vector(/)·Pulse(,)를 *노드 사이*에서만 정의하고, "
                   f"셀(;)을 넘어 연결하는 표기는 정의하지 않습니다 (명세 보완 제안 P-2, §4.9)"
                   if op.sym in ("/", ",") else f"연산자 '{op.sym}' 의 {'왼쪽' if edge == 0 else '오른쪽'}에 피연산자가 없습니다")
            col.diag("ERROR", sid, cell_no, msg, op.sym)

    out = []
    for it in items:
        if isinstance(it, Coord):
            out.append(it)
        elif it.sym in POSTFIX:
            prev = out[-1] if out and isinstance(out[-1], Coord) else None
            if prev is None:
                col.diag("ERROR", sid, cell_no, f"수식 기호 '{it.sym}' 가 붙을 앞 노드가 없습니다 (§4.4.1)", it.sym)
            else:
                prev.mods.append(it.sym)
            entries.append((it.start, simple_row("MOD", it.sym, "MOD", L.OPERATORS[it.sym]["ko"])))
        else:
            out.append(it)
            entries.append((it.start, simple_row("OP", it.sym, "OP", L.OPERATORS[it.sym]["ko"])))
            if it.sym in L.ASSUMED_BIND:
                col.diag("INFO", sid, cell_no, f"'{it.sym}' 의 결합 순위는 §4.4.1 표에 없어 '/' 와 같은 Flux 계열로 가정했습니다 (제안 P-9)")

    chains, cur = [], []
    for it in out:
        if isinstance(it, Coord):
            if cur and isinstance(cur[-1], Coord):
                chains.append(cur)
                cur = [it]
            else:
                cur.append(it)
        elif not cur or isinstance(cur[-1], Op):
            col.diag("ERROR", sid, cell_no, f"연산자 '{it.sym}' 앞에 피연산자가 없습니다", it.sym)
        else:
            cur.append(it)
    if cur and isinstance(cur[-1], Op):
        col.diag("ERROR", sid, cell_no, f"연산자 '{cur.pop().sym}' 뒤에 피연산자가 없습니다")
    if cur:
        chains.append(cur)

    op_left = defaultdict(set)
    for ci, ch in enumerate(chains, 1):
        for it in ch:
            if isinstance(it, Coord):
                it.chain = ci
        if len(ch) > 1:
            tree = build_tree(ch)
            nodes: list = []
            walk(tree, nodes)
            for n in nodes:
                col.relations.append(dict(sent_id=sid, cell=cell_no, chain=ci, operator=n[0],
                                          relation=L.RELATION_KO[n[0]], left=render(n[1]), right=render(n[2]),
                                          expr=render(tree)))
                if n[0] in "+-":
                    op_left[render(n[1])].add(n[0])
    for left, ops in op_left.items():                      # §5.2: 동시에 + 와 −
        if len(ops) > 1:
            col.diag("WARN", sid, cell_no, f"Dissonance(§5.2): 같은 대상 {left} 에 + 와 − 가 한 셀에서 동시에 쓰였습니다", left)

    pairs = []
    for it in out:
        if isinstance(it, Coord):
            unit = base_unit if it.dom_name == dom_name else L.DOMAINS[it.dom_name]["unit"]
            row, notes = describe_coord(it, unit)
            for lvl, msg in notes:
                col.diag(lvl, sid, cell_no, msg, it.canon)
            row["chain"] = it.chain
            entries.append((it.start, row))
            pairs.append((it, row))

    # §4.1 권장 슬롯 순서 (제 해석이므로 경고)
    ranks = [L.SLOT_RANK.get(r["slot"], 2) for _, r in pairs]
    if any(b < a for a, b in zip(ranks, ranks[1:])):
        col.diag("WARN" if col.strict else "INFO", sid, cell_no,
                 "§4.1 권장 순서 [Time/Background][Subject^][Action][Object_] 를 벗어난 배치입니다", "")

    # §5.2 Dissonance: 같은 현·ID 에 서로 다른 상태/값이 한 셀에서 동시에
    groups = defaultdict(list)
    for c, r in pairs:
        groups[(r["string"], r["ids"])].append((c, r))
    for (s, ids), lst in groups.items():
        hit = any(a[1]["_skey"] != b[1]["_skey"] and a[0].chain != b[0].chain
                  and ("", None) not in (a[1]["_skey"], b[1]["_skey"])
                  for i, a in enumerate(lst) for b in lst[i + 1:])
        if hit:
            col.diag("WARN", sid, cell_no, f"Dissonance(§5.2): {s}현{(' ID ' + ids) if ids else ''} 에 한 셀 안에서 상충하는 데이터가 동시에 있습니다",
                     " / ".join(c.canon for c, _ in lst))
    return sorted(entries, key=lambda e: e[0]), pairs


def commit(col, sid, cell_no, entries, default_domain):
    for _, row in entries:
        col.tok_id += 1
        phon = row.pop("_phon", [])
        row.pop("_skey", None)
        row.update(sent_id=sid, cell=cell_no, tok_id=col.tok_id)
        row.setdefault("domain", default_domain)
        col.tokens.append(row)
        for ph, pt in phon:
            col.phonemes.append(dict(sent_id=sid, cell=cell_no, tok_id=col.tok_id, word=row["word"], phoneme=ph, ptype=pt))


# ───────────────────── 7. 문장 ─────────────────────
def parse_sentence(col, sid, item, mode, fallback):
    raw_src, text, local = item["raw"], item["raw"], None
    m = LOCAL_DOMAIN_RE.match(text)
    if m:
        local, text = m.group(1).upper(), text[m.end():].strip()
    dom_name = local or item["domain"]
    if not dom_name:
        col.rule(sid, 0, "도메인이 선언되지 않았습니다. 데이터 전에 `$DOMAIN 이름` 을 먼저 써야 합니다 (§4.0)", raw_src[:30])
        dom_name = fallback
    if dom_name not in L.DOMAINS:
        col.rule(sid, 0, f"정의되지 않은 도메인 '{dom_name}' — 도메인 팩이 필요합니다 (domains/ 폴더 또는 ✍️ 탭에서 등록). GENERAL 로 대체합니다", dom_name)
        dom_name = "GENERAL"
    base_unit = item["unit"] if (not local and item["unit"]) else L.DOMAINS[dom_name]["unit"]

    sent_mode = "Linear"
    if mode == "phonetic" or (mode == "auto" and looks_phonetic(text)):
        sent_mode, text = "Phonetic", phonetic_to_linear(text, col, sid)
    if not item["terminated"]:
        col.diag("WARN", sid, 0, "문장 종결 부호 '||' 가 없습니다 (§4.2)", raw_src[-30:])

    ctx = {"key": "", "clef": "", "seen_coord": False}
    cell_pairs, cell_no = {}, 0
    for raw_cell in text.split(";"):
        if not raw_cell.strip():
            continue
        guess = cell_no + 1
        entries, pairs = parse_cell(col, sid, guess, raw_cell, ctx, dom_name, base_unit)
        commit(col, sid, guess, entries, dom_name)
        if pairs:
            cell_no = guess
            cell_pairs[cell_no] = pairs
    if not cell_pairs:
        col.diag("INFO", sid, 0, "분석할 좌표가 없는 문장입니다", raw_src[:40])

    cells = sorted(cell_pairs)                              # 셀 간 상태 변화 = Quantized Jump (§4.9-1)
    for a, b in zip(cells, cells[1:]):
        ma = {(r["string"], r["ids"]): r for _, r in cell_pairs[a]}
        for _, rb in cell_pairs[b]:
            ra = ma.get((rb["string"], rb["ids"]))
            if ra is None:
                continue
            va = ra["state"] or ra["value"]
            vb = rb["state"] or rb["value"]
            if va != vb:
                both = isinstance(ra["value"], (int, float)) and isinstance(rb["value"], (int, float))
                col.transitions.append(dict(sent_id=sid, from_cell=a, to_cell=b, flux="Jump", string=rb["string"],
                                            ids=rb["ids"], target=rb["id_name"], from_value=str(va), to_value=str(vb),
                                            delta=(rb["value"] - ra["value"]) if both else None))
    all_rows = [r for ps in cell_pairs.values() for _, r in ps]
    col.sentences.append(dict(
        sent_id=sid, line=item["line"], domain=dom_name, mode=sent_mode, n_cells=cell_no, n_tokens=len(all_rows),
        n_unique_words=len({w for r in all_rows for w in r["word"].split("·")}), n_chars=len(raw_src),
        terminated=item["terminated"], source=raw_src))


def analyze_text(text: str, mode: str = "auto", default_domain: str = "GENERAL", strict: bool = True) -> AnalysisResult:
    """strict=True: README 위반(도메인 미선언·순서·정의 없는 표기)을 오류로 보고. False: 경고로 낮추고 default_domain 사용."""
    col = Collector(strict)
    for sid, item in enumerate(split_sentences(text, "" if strict else default_domain), 1):
        parse_sentence(col, sid, item, mode, default_domain)
    tokens = pd.DataFrame(col.tokens, columns=TOKEN_COLUMNS)
    for c in ("sent_id", "cell", "chain", "tok_id", "string"):
        tokens[c] = pd.to_numeric(tokens[c], errors="coerce").astype("Int64")
    for c in ("value", "decoded"):
        tokens[c] = pd.to_numeric(tokens[c], errors="coerce").astype("float64")
    for c in tokens.columns:
        if c not in ("sent_id", "cell", "chain", "tok_id", "string", "value", "decoded"):
            tokens[c] = tokens[c].fillna("").astype(str)
    sentences = pd.DataFrame(col.sentences, columns=SENT_COLUMNS)
    diags = pd.DataFrame(col.diags, columns=DIAG_COLUMNS)
    if not diags.empty:
        diags = diags.sort_values(["sent_id", "cell"], kind="stable").reset_index(drop=True)
    for name in ("errors", "warnings", "dissonance"):
        if sentences.empty:
            sentences[name] = []
            continue
        sel = (diags[diags["level"] == "ERROR"] if name == "errors" else diags[diags["level"] == "WARN"]
               if name == "warnings" else diags[diags["message"].str.startswith("Dissonance")])
        sentences[name] = sentences["sent_id"].map(sel.groupby("sent_id").size()).fillna(0).astype(int)
    sentences = sentences.reindex(columns=SENT_COLUMNS)
    transitions = pd.DataFrame(col.transitions, columns=TRANS_COLUMNS)
    transitions["delta"] = pd.to_numeric(transitions["delta"], errors="coerce").astype("float64")
    return AnalysisResult(tokens, sentences, pd.DataFrame(col.relations, columns=REL_COLUMNS), transitions, diags,
                          pd.DataFrame(col.phonemes, columns=PHON_COLUMNS))
