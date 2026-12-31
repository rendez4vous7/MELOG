# -*- coding: utf-8 -*-
"""
MELOG v0.2 reference checker
=============================
README.md 의 명세를 *그대로* 구현한 검증용 파서입니다 (운영용 아님).
  · parse_document / parse_sentence : 엄격한 구문 분석 (정의되지 않은 표기는 MelogError)
  · print_sentence                  : 정규 선형 형태(§2.3) 출력  → 왕복 검증
  · parse_def                       : 도메인 정의 파일(.melogdef, §6)
  · build_timeline / evaluate       : G>/F> 관측에 대한 C> 계약의 3값 평가(§5.4)
  · check_diagnosis                 : D> 유효성 규칙(§5.5)
"""
from __future__ import annotations

import itertools
import math
import re
from dataclasses import dataclass, field
from typing import Optional

CLEFS = ("G>", "F>", "C>", "D>")
KEYMODE = {"#": "active", "b": "standby", "♮": None}
UNIT_S = {"us": 1e-6, "ms": 1e-3, "s": 1.0}
VALUE_RE = re.compile(r"(?:\d+B)?(?:\dV)?(?:\dP)?\d*(?:r\d+)?")
NUM_RE = re.compile(r"(?:(\d+)B)?(?:(\d)V)?(?:(\d)P)?(\d*)(?:r(\d+))?")


class MelogError(Exception):
    pass


# ───────────────────────── AST ─────────────────────────
@dataclass
class Bounds:
    tol: Optional[tuple] = None          # (float, unit)
    form: str = ""                       # "" | "n" | "range"
    lo: Optional[int] = None
    hi: Optional[int] = None
    unit: str = ""

    def text(self) -> str:
        parts = []
        if self.tol:
            parts.append(f"±{self.tol[0]:g}{self.tol[1]}")
        if self.form == "n":
            parts.append(f"{self.hi}{self.unit}")
        elif self.form == "range":
            parts.append(f"{'' if self.lo is None else self.lo}..{'' if self.hi is None else self.hi}{self.unit}")
        return "{" + " ".join(parts) + "}"


@dataclass
class Content:
    kind: str            # state | value | idstate | rest | trend
    text: str            # 정규화된 원문 (value 는 부호·단위 포함)

    def number(self) -> Optional[float]:
        if self.kind != "value":
            return None
        m = re.fullmatch(r"(m?)(.+?)([a-z%°]*)", self.text)
        return (-1 if m.group(1) else 1) * number_value(m.group(2))


@dataclass
class Marks:
    role: str = ""
    neg: bool = False
    emph: bool = False
    conf: str = ""
    tone: str = ""
    prec: str = ""
    weight: str = ""
    link: str = ""
    bounds: Optional[Bounds] = None
    recur: Optional[tuple] = None        # (p, e)


@dataclass
class Node:
    string: int
    path: list                           # [[int,...], ...]  요소마다 정수 리스트(집합이면 여러 개)
    content: Optional[Content]
    marks: Marks = field(default_factory=Marks)


@dataclass
class Group:
    inner: object
    neg: bool = False


@dataclass
class Bin:
    op: str                              # & ; + - ~
    items: list


@dataclass
class Compare:
    left: object
    right: object
    bounds: Optional[Bounds]


@dataclass
class Chain:
    items: list
    arrows: list                         # [(op, Bounds|None)]


@dataclass
class Hypothesis:
    node: Node
    fault: str


@dataclass
class Sentence:
    local: str
    keysig: str
    clef: str
    meta: dict
    body: object
    legacy: bool = False


# ───────────────────────── 수 ─────────────────────────
def number_value(txt: str) -> float:
    if re.fullmatch(r"\d+(?:r\d+)?", txt):
        ip, _, dec = txt.partition("r")
        return float(f"{int(ip)}.{dec}") if dec else int(ip)
    m = NUM_RE.fullmatch(txt)
    if not m or not any(m.group(k) for k in (1, 2, 3)):
        raise MelogError(f"수 표기 '{txt}': 자릿수 표지는 최상위(B>V>P)부터 분해해야 함 (§4.5)")
    b, v, p, ones, dec = m.groups()
    for name, c in (("B", b), ("V", v), ("P", p)):
        if c is not None and int(c) == 0:
            raise MelogError(f"수 표기 '{txt}': {name} 앞 계수가 0")
    if len(ones) > 1:
        raise MelogError(f"수 표기 '{txt}': 표지 뒤 일의 자리는 한 자리 (§4.6)")
    n = int(b or 0) * 1000 + int(v or 0) * 100 + int(p or 0) * 10 + int(ones or 0)
    return float(f"{n}.{dec}") if dec else n


# ───────────────────────── 커서 ─────────────────────────
class Cur:
    def __init__(self, s: str):
        self.s, self.i = s, 0

    def ws(self):
        while self.i < len(self.s) and self.s[self.i].isspace():
            self.i += 1

    def at(self, t: str) -> bool:
        return self.s.startswith(t, self.i)

    def eat(self, t: str):
        if not self.at(t):
            self.err(f"'{t}' 가 필요합니다")
        self.i += len(t)

    def err(self, msg):
        raise MelogError(f"{msg}  (위치 {self.i}: …{self.s[max(0, self.i - 12):self.i + 12]!r}…)")

    def peek(self, k=0) -> str:
        j = self.i + k
        return self.s[j] if j < len(self.s) else ""

    def rx(self, pat):
        return re.compile(pat).match(self.s, self.i)


# ───────────────────────── 노드 ─────────────────────────
def parse_bounds(c: Cur) -> Bounds:
    c.eat("{")
    end = c.s.find("}", c.i)
    if end < 0:
        c.err("'}' 가 없습니다")
    body, c.i = c.s[c.i:end], end + 1
    b = Bounds()
    toks = body.split()
    if not toks:
        raise MelogError("빈 범위 {}")
    for tk in toks:
        mt = re.fullmatch(r"(?:±|pm)(\d+(?:\.\d+)?)([a-z%°]*)", tk)
        if mt:
            b.tol = (float(mt.group(1)), mt.group(2))
            continue
        mt = re.fullmatch(r"(\d+)?(\.\.)?(\d+)?(us|ms|s)?", tk)
        if not mt or not any(mt.groups()[:3]):
            raise MelogError(f"범위 '{tk}' 를 해석할 수 없습니다 (§4.3)")
        a, dots, z, unit = mt.groups()
        b.unit = unit or ""
        if dots:
            b.form, b.lo, b.hi = "range", (int(a) if a else None), (int(z) if z else None)
        else:
            if z:
                raise MelogError(f"범위 '{tk}'")
            b.form, b.lo, b.hi = "n", 0, int(a)
    return b


def parse_path(c: Cur) -> list:
    path = []
    while c.at(":"):
        c.eat(":")
        if c.at("{"):
            end = c.s.find("}", c.i)
            items = c.s[c.i + 1:end].split(",")
            if end < 0 or not all(x.strip().isdigit() for x in items):
                c.err("ID 집합 {…} 는 정수 목록이어야 합니다")
            path.append([int(x) for x in items])
            c.i = end + 1
        else:
            m = c.rx(r"\d+")
            if not m:
                c.err("ID 가 필요합니다")
            path.append([int(m.group())])
            c.i = m.end()
    return path


def parse_content(c: Cur, string: int, has_path: bool) -> Content:
    c.eat("'")
    ch = c.peek()
    if ch in "+-=±":
        c.i += 1
        return Content("trend", ch)
    if c.at("pm") and not c.peek(2).isalpha():
        c.i += 2
        return Content("trend", "±")
    if ch == "x" and not c.peek(1).isalpha():
        c.i += 1
        return Content("rest", "x")
    sign = ""
    if ch == "m" and c.peek(1).isdigit():
        sign, c.i = "m", c.i + 1
    m = VALUE_RE.match(c.s, c.i)
    if not m or not m.group():
        c.err("프렛/값이 필요합니다")
    raw, c.i = m.group(), m.end()
    number_value(raw)                                     # 수 표기 검증
    u = c.rx(r"[a-z%°]+")
    unit = u.group() if u else ""
    if u:
        c.i = u.end()
    if not sign and not unit and raw.isdigit() and len(raw) == 1 and string != 3:
        return Content("state", raw)
    if string in (2, 6) and not has_path and raw.isdigit() and len(raw) == 2 and not sign and not unit:
        return Content("idstate", raw)
    return Content("value", sign + raw + unit)


def parse_marks(c: Cur) -> Marks:
    mk = Marks()
    while c.i < len(c.s):
        if c.at("||"):
            break
        ch = c.peek()
        if ch in "^_|":
            mk.role = ch
            c.i += 1
        elif ch == "!":
            mk.neg = True
            c.i += 1
        elif ch == "*":
            mk.emph = True
            c.i += 1
        elif c.at("~~~"):
            mk.tone = "~~~"
            c.i += 3
        elif c.at("~?"):
            mk.conf = "~?"
            c.i += 2
        elif c.at("??"):
            mk.conf = "??"
            c.i += 2
        elif ch == "?":
            mk.conf = "?"
            c.i += 1
        elif c.at(">>") or c.at("<<"):
            mk.tone = c.s[c.i:c.i + 2]
            c.i += 2
        elif ch in "\\.":
            mk.prec = ch
            c.i += 1
        elif c.at("@f") or c.at("@p"):
            mk.weight = c.peek(1)
            c.i += 2
        elif c.at("@{"):
            c.i += 2
            end = c.s.find("}", c.i)
            m = re.fullmatch(r"(\d+)(?:±|pm)(\d+)", c.s[c.i:end] if end > 0 else "")
            if not m:
                c.err("주기 @{p±e} 형식 오류")
            mk.recur = (int(m.group(1)), int(m.group(2)))
            c.i = end + 1
        elif ch in "=/,":
            mk.link = ch
            c.i += 1
        elif ch == "{":
            mk.bounds = parse_bounds(c)
        else:
            break
    return mk


def parse_node(c: Cur, with_content=True) -> Node:
    c.ws()
    ch = c.peek()
    if ch not in "123456" or c.peek(1).isdigit():
        c.err("현 번호(1–6)로 시작하는 노드가 필요합니다")
    string = int(ch)
    c.i += 1
    path = parse_path(c)
    content = parse_content(c, string, bool(path)) if (with_content and c.at("'")) else None
    return Node(string, path, content, parse_marks(c))


# ───────────────────────── 계약 절 ─────────────────────────
def parse_factor(c: Cur):
    c.ws()
    if c.at("("):
        c.eat("(")
        inner = parse_chain(c)
        c.ws()
        c.eat(")")
        g = Group(inner)
        if c.at("!"):
            g.neg = True
            c.i += 1
        return g
    return parse_node(c)


def _op_ahead(c: Cur, ops) -> Optional[str]:
    c.ws()
    for o in ops:
        if c.at(o):
            return o
    return None


def parse_belong(c: Cur):
    items = [parse_factor(c)]
    while True:
        c.ws()
        if c.at("~") and c.peek(1) not in "?~":
            c.i += 1
            items.append(parse_factor(c))
        else:
            break
    return items[0] if len(items) == 1 else Bin("~", items)


def parse_arith(c: Cur):
    node = parse_belong(c)
    while True:
        c.ws()
        if c.peek() == "+" or (c.peek() == "-" and c.peek(1) != ">"):
            op = c.peek()
            c.i += 1
            node = Bin(op, [node, parse_belong(c)])
        else:
            break
    return node


def parse_conj(c: Cur):
    items = [parse_arith(c)]
    while True:
        c.ws()
        if c.peek() == "&":
            c.i += 1
            items.append(parse_arith(c))
        else:
            break
    return items[0] if len(items) == 1 else Bin("&", items)


def parse_seq(c: Cur):
    items = [parse_conj(c)]
    while True:
        c.ws()
        if c.peek() == ";":
            c.i += 1
            items.append(parse_conj(c))
        else:
            break
    return items[0] if len(items) == 1 else Bin(";", items)


def parse_compare(c: Cur):
    left = parse_seq(c)
    c.ws()
    if c.at("<=>"):
        c.i += 3
        b = parse_bounds(c) if c.at("{") else None
        return Compare(left, parse_seq(c), b)
    return left


def parse_chain(c: Cur):
    items, arrows = [parse_compare(c)], []
    while True:
        c.ws()
        if c.at("->") or (c.at("<-")):
            op = c.s[c.i:c.i + 2]
            c.i += 2
            b = parse_bounds(c) if c.at("{") else None
            arrows.append((op, b))
            items.append(parse_compare(c))
        else:
            break
    return items[0] if not arrows else Chain(items, arrows)


# ───────────────────────── 문장 ─────────────────────────
def parse_sentence(text: str) -> Sentence:
    c = Cur(text.strip())
    local = ""
    m = c.rx(r"\(([A-Z0-9_.]+)\)")
    if m:
        local, c.i = m.group(1), m.end()
        c.ws()
    keysig = ""
    if c.peek() in "#♮" and c.peek():
        keysig, c.i = c.peek(), c.i + 1
    elif c.peek() == "b" and (c.peek(1).isspace() or c.peek(1) in "GFCD"):
        keysig, c.i = "b", c.i + 1
    c.ws()
    clef, legacy = "", False
    for cl in CLEFS:
        if c.at(cl):
            clef, c.i = cl, c.i + 2
            break
    if not clef:
        if c.peek() in "123456":
            clef, legacy = "G>", True                      # v0.1 호환: 음자리표 없음 = G>
        else:
            c.err("음자리표(G> F> C> D>)가 필요합니다 (§4.1)")
    meta = {}
    while True:
        c.ws()
        m = c.rx(r"@([a-z]+)=(\S+)")
        if not m:
            break
        if m.group(1) not in ("id", "t", "ev", "ok", "p", "rank"):
            c.err(f"알 수 없는 메타 키 '@{m.group(1)}'")
        meta[m.group(1)] = m.group(2)
        c.i = m.end()
    if "t" in meta and not meta["t"].isdigit():
        raise MelogError("@t 는 정수")
    if "p" in meta and not (0 <= float(meta["p"]) <= 1):
        raise MelogError("@p 는 0~1")
    kind = clef[0]
    if kind in "GF":
        cells, cur = [], []
        while True:
            c.ws()
            if c.at("||"):
                break
            if c.peek() == ";":
                cells.append(cur)
                cur = []
                c.i += 1
                continue
            if c.i >= len(c.s):
                c.err("문장 종결 '||' 가 없습니다 (§4.2)")
            cur.append(parse_node(c))
        cells.append(cur)
        body = cells
    elif kind == "C":
        body = parse_chain(c)
    else:
        n = parse_node(c, with_content=False)
        c.ws()
        c.eat("~")
        c.ws()
        m = c.rx(r"[a-z][a-z0-9_]*")
        if not m:
            c.err("고장 이름(소문자 식별자)이 필요합니다")
        c.i = m.end()
        body = Hypothesis(n, m.group())
    c.ws()
    if not c.at("||"):
        c.err("문장 종결 '||' 가 필요합니다")
    c.i += 2
    c.ws()
    if c.i != len(c.s):
        c.err("'||' 뒤에 남은 내용이 있습니다")
    return Sentence(local, keysig, clef, meta, body, legacy)


def parse_document(text: str):
    """$DOMAIN 머리말과 문장들을 분리. 반환: (headers, [(header, Sentence)])"""
    out, buf, hdr = [], [], None
    headers = []
    for line in text.splitlines():
        line = re.sub(r"//.*$", "", line)
        if not line.strip():
            continue
        m = re.match(r"^\s*\$DOMAIN\s+([A-Z0-9_]+(?:\.[A-Z0-9_]+)*)(?:\s+\[([^\]]*)\])?(?:\s+@dt=([0-9.]+)(us|ms|s))?\s*$", line)
        if m:
            if buf:
                raise MelogError("$DOMAIN 앞에 끝나지 않은 문장이 있습니다")
            hdr = dict(name=m.group(1), unit=m.group(2) or "", dt=(float(m.group(3)) * UNIT_S[m.group(4)]) if m.group(3) else None)
            headers.append(hdr)
            continue
        if re.match(r"^\s*\$END\s*$", line):
            hdr = None
            continue
        buf.append(line)
        joined = " ".join(buf)
        while "||" in joined:
            sent, joined = joined.split("||", 1)
            if hdr is None and not re.match(r"^\s*\(", sent):
                raise MelogError("도메인이 선언되지 않았습니다 (§4.0)")
            out.append((hdr, parse_sentence(sent + "||"), " ".join((sent + "||").split())))
        buf = [joined] if joined.strip() else []
    if buf:
        raise MelogError("문장 종결 '||' 가 없습니다")
    return headers, out


# ───────────────────────── 정규형 출력 ─────────────────────────
def _addr_text(n: Node) -> str:
    s = str(n.string)
    for el in n.path:
        s += ":" + (str(el[0]) if len(el) == 1 else "{" + ",".join(map(str, sorted(el))) + "}")
    return s


def print_node(n: Node) -> str:
    s = _addr_text(n)
    if n.content:
        s += "'" + n.content.text
    m = n.marks
    s += m.role + ("!" if m.neg else "") + ("*" if m.emph else "") + m.conf + m.tone + m.prec
    s += ("@" + m.weight if m.weight else "") + m.link
    if m.bounds:
        s += m.bounds.text()
    if m.recur:
        s += f"@{{{m.recur[0]}±{m.recur[1]}}}"
    return s


def _rank(n: Node):
    r = {1: 0, 6: 0, 2: 1}.get(n.string, 2)
    if n.marks.role == "^":
        r = 1
    if n.marks.role == "_":
        r = 3
    return (r, n.string, [e for e in n.path], n.content.text if n.content else "")


def print_clause(p) -> str:
    if isinstance(p, Node):
        return print_node(p)
    if isinstance(p, Group):
        return "( " + print_clause(p.inner) + " )" + ("!" if p.neg else "")
    if isinstance(p, Bin):
        sep = {"&": " & ", ";": " ; ", "+": " + ", "-": " - ", "~": " ~ "}[p.op]
        return sep.join(print_clause(x) for x in p.items)
    if isinstance(p, Compare):
        return print_clause(p.left) + " <=>" + (p.bounds.text() if p.bounds else "") + " " + print_clause(p.right)
    if isinstance(p, Chain):
        s = print_clause(p.items[0])
        for (op, b), it in zip(p.arrows, p.items[1:]):
            s += f" {op}{b.text() if b else ''} {print_clause(it)}"
        return s
    raise MelogError(f"출력할 수 없는 항목 {p!r}")


META_ORDER = ["id", "t", "ev", "ok", "p", "rank"]


def print_sentence(s: Sentence) -> str:
    head = (f"({s.local}) " if s.local else "") + (s.keysig + " " if s.keysig else "") + s.clef
    meta = "".join(f" @{k}={s.meta[k]}" for k in META_ORDER if k in s.meta)
    if s.clef[0] in "GF":
        body = " ; ".join(" ".join(print_node(n) for n in sorted(cell, key=_rank)) for cell in s.body)
    elif s.clef[0] == "C":
        body = print_clause(s.body)
    else:
        body = print_node(s.body.node) + " ~ " + s.body.fault
    return f"{head}{meta} {body} ||"


# ───────────────────────── 도메인 정의 ─────────────────────────
def _addr(txt: str) -> tuple:
    return tuple(int(x) for x in txt.split(":"))


@dataclass
class Domain:
    name: str = ""
    unit: str = ""
    dt: Optional[float] = None
    strings: dict = field(default_factory=dict)
    ids: dict = field(default_factory=dict)
    wires: list = field(default_factory=list)
    measures: dict = field(default_factory=dict)
    contracts: dict = field(default_factory=dict)
    faults: dict = field(default_factory=dict)
    frets: dict = field(default_factory=dict)


def parse_def(text: str) -> Domain:
    d = Domain()
    for raw in text.splitlines():
        line = re.sub(r"//.*$", "", raw).strip()
        if not line:
            continue
        m = re.match(r"^\$DOMAIN\s+([A-Z0-9_]+(?:\.[A-Z0-9_]+)*)(?:\s+\[([^\]]*)\])?(?:\s+@dt=([0-9.]+)(us|ms|s))?$", line)
        if m:
            d.name, d.unit = m.group(1), m.group(2) or ""
            d.dt = float(m.group(3)) * UNIT_S[m.group(4)] if m.group(3) else None
            continue
        parts = [line] if line.startswith("@contract") else [x.strip() for x in line.split(" ; ")]
        for p in parts:
            if p.startswith("@contract"):
                s = parse_sentence(p[len("@contract"):].strip())
                if s.clef != "C>" or "id" not in s.meta:
                    raise MelogError("@contract 는 @id 가 있는 C> 문장이어야 합니다")
                d.contracts[s.meta["id"]] = s
            elif p.startswith("@string"):
                m = re.fullmatch(r'@string\s+(\d)\s+"(.*)"', p)
                d.strings[int(m.group(1))] = m.group(2)
            elif p.startswith("@fret"):
                m = re.fullmatch(r'@fret\s+(?:([\d:]+)\s+)?(\d)\s+"(.*)"', p)
                d.frets[(_addr(m.group(1)) if m.group(1) else None, int(m.group(2)))] = m.group(3)
            elif p.startswith("@id"):
                m = re.fullmatch(r'@id\s+([\d:]+)\s+"(.*?)"(?:\s+([a-z%°]+))?', p)
                d.ids[_addr(m.group(1))] = (m.group(2), m.group(3) or "")
            elif p.startswith("@wire"):
                m = re.fullmatch(r"@wire\s+([\d:]+)\^\s+~\s+([\d:]+)_", p)
                d.wires.append((_addr(m.group(1)), _addr(m.group(2))))
            elif p.startswith("@measure"):
                m = re.fullmatch(r"@measure\s+([\d:]+)\s+~\s+([\d:]+)", p)
                d.measures[_addr(m.group(1))] = _addr(m.group(2))
            elif p.startswith("@fault"):
                m = re.fullmatch(r"@fault ([a-z][a-z0-9_]*)\s+~ ([\d:]+)\s+prior=([0-9.]+)\s+explains=(\S+)", p)
                if not m:
                    raise MelogError(f"@fault 형식 오류: {p}")
                d.faults[m.group(1)] = (_addr(m.group(2)), float(m.group(3)), m.group(4).split(","))
            elif p.startswith("@"):
                raise MelogError(f"알 수 없는 지시문: {p}")
            else:
                raise MelogError(f"도메인 정의 파일에서 해석할 수 없는 줄: {p}")
    return d


# ───────────────────────── 관측 타임라인 ─────────────────────────
@dataclass
class Obs:
    content: Optional[Content]
    role: str = ""
    emph: bool = False
    latched: bool = False


class Timeline:
    def __init__(self):
        self.cells: dict = {}
        self.modes: dict = {}
        self.dt = None

    @property
    def tmin(self):
        return min(self.cells)

    @property
    def tmax(self):
        return max(self.cells)


def expand(n: Node):
    sets = [[n.string]] + n.path
    return [tuple(x) for x in itertools.product(*sets)]


def build_timeline(sentences, dt=None) -> Timeline:
    tl = Timeline()
    tl.dt = dt
    t = None
    for s in sentences:
        if s.clef[0] not in "GF":
            continue
        t0 = int(s.meta["t"]) if "t" in s.meta else (0 if t is None else t + 1)
        latched = {}
        for k, cell in enumerate(s.body):
            tt = t0 + k
            tl.cells.setdefault(tt, {})
            tl.modes[tt] = KEYMODE.get(s.keysig) if s.keysig else None
            seen = set()
            for n in cell:
                for addr in expand(n):
                    content, lat = n.content, False
                    if content is None and n.marks.link == "=" and addr in latched:
                        content, lat = latched[addr], True
                    tl.cells[tt][addr] = Obs(content, n.marks.role, n.marks.emph, lat)
                    if n.marks.link == "=":
                        latched[addr] = content
                        seen.add(addr)
            for a in list(latched):
                if a not in seen:
                    del latched[a]
        t = t0 + len(s.body) - 1
    return tl


# ───────────────────────── 3값 평가 ─────────────────────────
def and3(vals):
    if "F" in vals:
        return "F"
    return "U" if "U" in vals else "T"


def not3(v):
    return {"T": "F", "F": "T", "U": "U"}[v]


def _obs_value(o: Obs):
    return o.content.number() if (o and o.content) else None


def obs_trend(tl: Timeline, addr, t):
    o = tl.cells.get(t, {}).get(addr)
    if o is None or o.content is None:
        return None
    if o.content.kind == "trend":
        return o.content.text
    a, b = _obs_value(o), _obs_value(tl.cells.get(t - 1, {}).get(addr))
    if a is None or b is None:
        return None
    return "+" if a > b else "-" if a < b else "="


def atom(tl: Timeline, n: Node, t: int):
    res = []
    for addr in expand(n):
        o = tl.cells.get(t, {}).get(addr)
        if o is None:
            res.append("U")
            continue
        c, r = n.content, "T"
        if c is None:
            r = "F" if (o.content and o.content.kind == "rest") else "T"
        elif c.kind == "rest":
            r = "T" if (o.content and o.content.kind == "rest") else "F"
        elif c.kind == "trend":
            ot = obs_trend(tl, addr, t)
            r = "U" if ot is None else ("T" if (ot in "+-" if c.text == "±" else ot == c.text) else "F")
        elif c.kind in ("state", "idstate"):
            r = "U" if (o.content is None) else ("T" if o.content.text == c.text else "F")
        elif c.kind == "value":
            ov, pv = _obs_value(o), c.number()
            tol = n.marks.bounds.tol[0] if (n.marks.bounds and n.marks.bounds.tol) else 0
            r = "U" if ov is None else ("T" if abs(ov - pv) <= tol else "F")
        if r != "U" and n.marks.emph and not o.emph:
            r = "F"
        if r != "U" and n.marks.role and o.role and o.role != n.marks.role:
            r = "F"
        res.append(r)
    v = and3(res)
    return not3(v) if n.marks.neg else v


def ev(tl, p, t):
    """패턴 p 가 t 칸에서 시작해 성립하는가 → (T/F/U, 차지한 칸 수)"""
    if isinstance(p, Node):
        return atom(tl, p, t), 1
    if isinstance(p, Group):
        v, sp = ev(tl, p.inner, t)
        return (not3(v) if p.neg else v), sp
    if isinstance(p, Bin) and p.op == "&":
        rs = [ev(tl, x, t) for x in p.items]
        return and3([r[0] for r in rs]), max(r[1] for r in rs)
    if isinstance(p, Bin) and p.op == ";":
        cur, vals = t, []
        for x in p.items:
            v, sp = ev(tl, x, cur)
            vals.append(v)
            cur += sp
        return and3(vals), cur - t
    raise MelogError(f"이 패턴 형태는 평가할 수 없습니다: {print_clause(p)}")


def _cells(b: Optional[Bounds], dt, need_hi=True):
    if b is None or b.form == "":
        if need_hi:
            raise MelogError("화살표/지속 한계에는 상한이 있는 범위 {…} 가 필요합니다 (§5.3 창 규칙)")
        return 0, 0
    lo, hi = b.lo, b.hi
    if b.unit:
        if not dt:
            raise MelogError("시간 단위 범위에는 도메인의 @dt 가 필요합니다 (§4.0)")
        sc = UNIT_S[b.unit] / dt
        lo = None if lo is None else math.floor(lo * sc + 1e-9)
        hi = None if hi is None else math.ceil(hi * sc - 1e-9)
    if need_hi and hi is None:
        raise MelogError("화살표 창에는 상한이 필요합니다 (§5.3 창 규칙)")
    return (lo or 0), hi


def _arrow(tl, op, A, B, b, in_mode):
    lo, hi = _cells(b, tl.dt)
    recs = []
    tmin, tmax = tl.tmin, tl.tmax
    if op == "->":
        for t in range(tmin, tmax + 1):
            if not in_mode(t):
                continue
            va, sp = ev(tl, A, t)
            if va != "T":
                continue
            te = t + sp - 1
            found = unk = False
            for s in range(te + lo, te + hi + 1):
                if s > tmax:
                    unk = True
                    continue
                v, _ = ev(tl, B, s)
                if v == "T":
                    found = True
                    break
                unk = unk or v == "U"
            if found:
                recs.append((t, "satisfied", "", ""))
            elif unk:
                recs.append((t, "unknown", "", ""))
            else:
                early = any(ev(tl, B, s)[0] == "T" for s in range(te, te + lo) if tmin <= s <= tmax)
                late = any(ev(tl, B, s)[0] == "T" for s in range(te + hi + 1, min(tmax, te + 2 * hi + 1) + 1))
                recs.append((t, "violated", "response", "early" if early else "late" if late else "missing"))
    else:                                                    # Q <-{a..b} P
        for t in range(tmin, tmax + 1):
            if not in_mode(t):
                continue
            vq, sp = ev(tl, A, t)
            if vq != "T":
                continue
            te = t + sp - 1
            found = unk = False
            for s in range(te - hi, te - lo + 1):
                if s < tmin:
                    unk = True
                    continue
                v, _ = ev(tl, B, s)
                if v == "T":
                    found = True
                    break
                unk = unk or v == "U"
            recs.append((t, "satisfied" if found else "unknown" if unk else "violated", "" if found or unk else "precondition",
                         "" if found or unk else "missing"))
    return recs


def evaluate(sent: Sentence, tl: Timeline) -> list:
    """C> 문장을 평가해 (트리거 t, 결과, 종류, 사유) 목록을 돌려준다."""
    mode = KEYMODE.get(sent.keysig) if sent.keysig else None
    in_mode = lambda t: mode is None or tl.modes.get(t) == mode
    body, tmin, tmax = sent.body, tl.tmin, tl.tmax
    recs = []
    if isinstance(body, Chain):
        for i, (op, b) in enumerate(body.arrows):
            recs += _arrow(tl, op, body.items[i], body.items[i + 1], b, in_mode)
    elif isinstance(body, Compare):
        if not (body.bounds and body.bounds.tol):
            raise MelogError("일치 <=> 에는 허용 오차 {±…} 가 필요합니다 (§5.3)")
        lo, hi = _cells(body.bounds, tl.dt, need_hi=False)
        hi = lo if hi is None else hi
        tol = body.bounds.tol[0]
        for t in range(tmin, tmax + 1):
            if not in_mode(t):
                continue
            xo = tl.cells.get(t, {}).get(expand(body.left)[0])
            x = _obs_value(xo)
            if x is None:
                continue
            ys = [_obs_value(tl.cells.get(t + k, {}).get(expand(body.right)[0])) for k in range(lo, hi + 1)]
            ys = [y for y in ys if y is not None]
            if any(abs(x - y) <= tol for y in ys):
                recs.append((t, "satisfied", "", ""))
            elif not ys:
                recs.append((t, "unknown", "", ""))
            else:
                recs.append((t, "violated", "agreement", "disagrees"))
    elif isinstance(body, Group) and body.neg:
        for t in range(tmin, tmax + 1):
            if not in_mode(t):
                continue
            v, _ = ev(tl, body.inner, t)
            recs.append((t, {"T": "violated", "F": "satisfied", "U": "unknown"}[v], "prohibition" if v == "T" else "",
                         "forbidden-present" if v == "T" else ""))
    elif isinstance(body, Node) and body.marks.recur:
        p, e = body.marks.recur
        occ = [t for t in range(tmin, tmax + 1) if in_mode(t) and atom(tl, body, t) == "T"
               and (t == tmin or atom(tl, body, t - 1) != "T")]
        for a, b in zip(occ, occ[1:]):
            ok = p - e <= b - a <= p + e
            recs.append((b, "satisfied" if ok else "violated", "" if ok else "recurrence", "" if ok else "off-period"))
        if occ and tmax - occ[-1] > p + e:
            recs.append((occ[-1], "violated", "recurrence", "missing"))
        if len(occ) < 2 and not recs:
            recs.append((tmin, "unknown", "", ""))
    elif isinstance(body, Node) and body.marks.bounds:
        lo, hi = _cells(body.marks.bounds, tl.dt, need_hi=False)
        bn = Node(body.string, body.path, body.content, Marks(role=body.marks.role, neg=body.marks.neg, emph=body.marks.emph))
        t = tmin
        while t <= tmax:
            if in_mode(t) and atom(tl, bn, t) == "T":
                s = t
                while s + 1 <= tmax and atom(tl, bn, s + 1) == "T":
                    s += 1
                n = s - t + 1
                closed_end, closed_start = s < tmax, t > tmin
                if hi is not None and n > hi:
                    recs.append((s, "violated", "duration", "too-long"))
                elif n < lo and closed_start and closed_end:
                    recs.append((s, "violated", "duration", "too-short"))
                elif (n < lo) or not closed_end:
                    recs.append((s, "unknown", "", ""))
                else:
                    recs.append((s, "satisfied", "", ""))
                t = s + 1
            else:
                t += 1
    else:
        raise MelogError(f"이 계약 형태는 평가 규칙이 없습니다: {print_clause(body)}")
    return recs


def summarize(recs) -> dict:
    out = {"triggers": len(recs), "satisfied": 0, "violated": 0, "unknown": 0, "reasons": []}
    for _, r, _, why in recs:
        out[r] += 1
        if why and why not in out["reasons"]:
            out["reasons"].append(why)
    return out


# ───────────────────────── D> 유효성 ─────────────────────────
def _top(a: tuple) -> tuple:
    return a[:2] if a and a[0] == 2 else a


def related(a: tuple, b: tuple) -> bool:
    n = min(len(a), len(b))
    return a[:n] == b[:n]


def components_of(addr: tuple, dom: Domain) -> set:
    seen, cur = set(), addr
    while cur in dom.measures and cur not in seen:
        seen.add(cur)
        cur = dom.measures[cur]
    return {cur}


def closure(contract: Sentence, dom: Domain) -> set:
    nodes = []

    def walk(p):
        if isinstance(p, Node):
            nodes.append(p)
        elif isinstance(p, Group):
            walk(p.inner)
        elif isinstance(p, Bin):
            [walk(x) for x in p.items]
        elif isinstance(p, Compare):
            walk(p.left)
            walk(p.right)
        elif isinstance(p, Chain):
            [walk(x) for x in p.items]
    walk(contract.body)
    comps = set()
    for n in nodes:
        for a in expand(n):
            comps |= components_of(a, dom)
    graph = {}
    for a, b in dom.wires:
        graph.setdefault(a, set()).add(b)
        graph.setdefault(b, set()).add(a)
    tops = {_top(c) for c in comps}
    region = set(comps)
    for x, y in itertools.combinations(sorted(tops), 2):          # 배선 위 최단 경로의 모든 구성요소
        prev, queue = {x: None}, [x]
        while queue:
            u = queue.pop(0)
            for v in graph.get(u, ()):
                if v not in prev:
                    prev[v] = u
                    queue.append(v)
        if y in prev:
            u = y
            while u is not None:
                region.add(u)
                u = prev[u]
    return region


def check_diagnosis(d: Sentence, dom: Domain, summaries: dict) -> list:
    problems = []
    ev_ids = [x for x in d.meta.get("ev", "").split(",") if x]
    if not ev_ids:
        problems.append("@ev 가 없습니다: 위반된 계약을 하나 이상 인용해야 함 (§5.5)")
    host = tuple([d.body.node.string] + [e[0] for e in d.body.node.path])
    if d.body.fault not in dom.faults:
        problems.append(f"고장 이름 '{d.body.fault}' 가 도메인 정의에 없음")
    elif not related(dom.faults[d.body.fault][0], host):
        problems.append(f"고장 '{d.body.fault}' 의 소재({dom.faults[d.body.fault][0]})와 가설 대상({host})이 다름")
    for cid in ev_ids:
        if cid not in dom.contracts:
            problems.append(f"계약 {cid} 가 정의되어 있지 않음")
        elif summaries.get(cid, {}).get("violated", 0) == 0:
            problems.append(f"{cid} 는 위반되지 않았음(충족/알 수 없음/미발동)에도 인용됨 — 규칙 (3)")
        elif not any(related(r, host) for r in closure(dom.contracts[cid], dom)):
            problems.append(f"{cid} 에서 {host} 로 가는 배선·소유 경로가 없음 — 규칙 (1)")
    for ok in [x for x in d.meta.get("ok", "").split(",") if x]:
        if related(_addr(ok), host):
            problems.append(f"{ok} 가 @ok 에 있으면서 가설 대상과 겹침 — 규칙 (2)")
    return problems
