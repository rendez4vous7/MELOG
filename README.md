# MELOG (Musical Engineering LOgic Graph)

**MELOG** is a music-based engineering notation that mediates between humans and computers. It converts the 6-line system of guitar TAB tablature into data categories, fret numbers into logical states, and the grid of *Jeongganbo* (traditional Korean notation) into an absolute time axis — and, in v0.2, adds **Contracts** (what must hold) and **Diagnoses** (what probably went wrong) so that the language can express **systemic dissonance**: a system that misbehaves even though every sensor, taken alone, reports correctly.

> **Status:** v0.2 — design decisions of Appendix F applied · First target domain: `ROBOTICS.SERVO` (robot servo loop) · [Korean specification](./README_KR.md)

---

![MELOG IDE Layout](./assets/Layout.png)

## 📑 Table of Contents
1. [Philosophy and Purpose](#1-philosophy-and-purpose)
2. [System and Symbol Definitions](#2-system-and-symbol-definitions)
3. [Morphology and Phonology](#3-morphology-and-phonology)
4. [Syntax](#4-syntax)
5. [Advanced Control Logic](#5-advanced-control-logic)
6. [Domain Definition File](#6-domain-definition-file)
7. [Example: $DOMAIN ROBOTICS.SERVO](#7-example-domain-roboticsservo)
8. [Conformance Levels](#8-conformance-levels)
9. [Appendices](#9-appendices)
10. [Korean Documentation](#korean-documentation)

---

## 1. Philosophy and Purpose
*   **Language Type:** An engineering language aiming for Logical Rigor and non-ambiguity, readable by both humans and machines.
*   **Core Objective (v0.2):** To let a human and a computer *write down, read, and agree on* how a multi-component system is supposed to behave, and to localize **where the coordination between components breaks**.
*   **Non-goals:** Data compression, numeric signal processing, and statistics are *not* the job of MELOG. Raw waveforms, spectra and filters are handled by external **Feature Adapters** that emit MELOG nodes (states, values, trends). MELOG begins where those adapters end.

### Guiding Principles
*   **[Principle 1]** Every symbolic unit is anchored to explicit structural coordinates within the TAB framework, and every relationship is calculated using musical symbols.
*   **[Principle 2]** The **Linear Mode** is for recording thoughts, while the **Graphical Mode** is for sharing insights.
*   **[Principle 3]** All numbers are automatically interpreted as 'Frets' or 'Numeric Values' based on the defined domain.
*   **[Principle 4] Round-trip.** Linear and Graphical Mode are two views of one structure. Editing either must produce a well-defined edit of the other (§2.3).
*   **[Principle 5] Three-Way Separation.** *Observation* (what is), *Contract* (what must be) and *Diagnosis* (what probably explains the gap) are different kinds of sentences and are never mixed (§4.2).
*   **[Principle 6] Dissonance is a relation, not a value.** A fault that no single node can reveal is found by comparing nodes against a contract (§5.2).
*   **[Principle 7] Every symbol has three faces:** a Linear form, a Graphical form, and checkable semantics. A symbol missing any of the three is not part of the language.

## 🌐 Potential Applications
The first domain is developed to completion before any other is added.

*   **Robotics — Servo loop (first domain):** Command → driver → motor → transmission → load, with encoders and current sensors. Typical systemic faults: coupling slip, driver latency, frozen encoder, lost handshake, brake drag.
*   **Next (planned order):** multi-joint manipulators → industrial PLC sequences → autonomous driving stacks → biomedical monitoring chains. Each is a new *Domain Definition File* (§6) over the same grammar.

---

## 2. System and Symbol Definitions

### 2.1 Graphical Mode
The Graphical Mode serves as a system log sheet focusing on visual spatiality and simultaneity. Observations are written on a **grand staff** — `G>` (upper staff) over `F>` (lower staff). Contracts are drawn as brackets across the staves, and diagnoses as **chord symbols** above the staff.

*   **X-axis (Jeongganbo Grid):** Absolute time clock. Every cell has physically identical horizontal length, representing a fixed unit of time Δt, declared by the domain (§4.0). Coordinates within a single cell are processed in parallel.
*   **Y-axis (6-line TAB):** Data Domain. Strings 1 through 6 are responsible for fixed data categories (§3).
*   **Data Node (Rhythmic Number):** Numbers within the grid represent states (frets), and stems control the data flow:
    *   **Up-stem:** Output (Transmission)
    *   **Down-stem:** Input (Reception)
    *   **Through-stem:** Relay and real-time processing
*   **Stem Texture:**
    *   **Solid line:** Confirmed data
    *   **Dashed line:** Estimated data
    *   **Zigzag line:** Noise or unstable data
*   **Symbolic Operations:**
    *   **Tie:** The node is *latched*: the source holds the value and new sampling is ignored until the tie ends. (Distinct from a value that is merely sampled again and happens to be equal — that distinction is what exposes stale or frozen data.)
    *   **Slur:** Connects a node to the next node of the same address with smooth interpolation (Vector).
    *   **Rest:** The channel is alive and *observed to be silent* in this cell. A blank cell is different: it means *not observed*.
    *   **Dynamics (f, p):** Evidence weight and sampling priority (`f`: strong / trusted, `p`: weak / low priority).
    *   **Vibrato (~~~):** Vibration within the tolerance range.
    *   **Bracket `{a..b}`:** A time window or duration bound, measured in cells.
*   **Derived marks (never source):** A red clash band over cells where a contract is violated, and hatching where a contract's result is *unknown*. These are *evaluation results*; they are drawn by the tool and have no Linear token.

### 2.2 Linear Mode
The Linear Mode converts score coordinates into strings, optimized for AI and data communication.

*   **Coordinate Notation:** `String'Fret` (e.g., `2'1`)
*   **Flux Marks (suffix of a node):** `/` **Vector** — continuous transition to the next node of the same address (Slur); `,` **Pulse** — an explicit discrete jump. No flux mark means **Quantized Jump** (§4.3).
*   **Input/Output Markers:** `^` (Output/Active), `_` (Input/Passive), `|` (Relay/Real-time)
*   **Word Generation:** `Consonant (String) + Vowel (Fret)` (e.g., `NE`)
*   **Multi-digit Notation:** Multi-digit values may be written continuously after the string number. Interpretation depends on the active domain rules and the primitive/composite rules of §4.8.
*   **Unit Declaration:** The base unit for the 3rd string is declared with the domain using brackets (e.g., `[kg]`). Channel-specific units are given in the domain definition (§6). If a unit change is needed within a sentence, the standard English abbreviation in lowercase is attached directly to the value.

#### 2.2.1 Hierarchical Notation
*   **Single Tick (`'`):** Calls a logical state (fret number) or a value.
*   **Colon (`:`):** Designates a unique ID. IDs may be **nested** to any depth: `2:3:1` = string 2, component 3, sub-component 1.
*   **Braces `{ }` after a colon:** Collectively designate multiple IDs at one level: `2:{1,2,3}'7`.
*   **Complex Notation:** When designating both ID and state: `String:ID'State`.

#### Structural Binding Rule
The colon (`:`) is used only for structural binding and hierarchical designation, such as ID association or scoped assignment. Semantic operations and logical transformations use dedicated logical operators instead of overloading the colon symbol.

Linear Mode is semantically equivalent to Graphical Mode. Layout (spatial grouping, stem geometry, visual layering) is implementation-dependent and is **not** part of the meaning (see §2.3 for what *is* preserved).

### 2.3 Round-trip and Canonical Form
A conforming editor keeps one **syntax tree** as the source of truth. The Graphical view and the Linear text are both renderings of that tree.

| Graphical element | Linear token |
| :--- | :--- |
| Staff line *n* | `n` |
| Note head with fret number | `'d` |
| Stem up / down / through | `^` / `_` / `\|` |
| Dashed / zigzag texture | `~?` / `??` |
| Star above the note | `*` |
| Rest symbol | `'x` |
| Tie arc | `=` |
| Slur curve to next same-address node | `/` |
| Pulse (staccato) mark | `,` |
| Vibrato wave / hairpins | `~~~` / `>>` `<<` |
| `f` / `p` | `@f` / `@p` |
| Bracket over cells | `{a..b}` |
| Thin barline between cells | `;` |
| Double barline | `\|\|` |
| Clef | `G>` `F>` `C>` `D>` |
| Key signature | `#` `b` `♮` |
| Contract arrow with bracket | `->{a..b}` / `<-{a..b}` |
| Chord symbol above the staff | a `D>` sentence |
| Red clash band, hatching | *none — derived evaluation result* |

**Canonical Linear form** (what an editor writes back after a graphical edit, so that unrelated text does not change):
1. One sentence per line; sentence order preserved; comments stay attached to their sentence.
2. Cells separated by ` ; `; nodes in a cell separated by one space.
3. Nodes in a cell ordered by slot rank (§4.1), then string, then address, then content.
4. Node marks in this fixed order: role → `!` `*` → `?` family → `~~~` `>>` `<<` → `\` `.` → `@f` `@p` → `=` `/` `,` → `{…}`.
5. Numbers in their decomposed form of §4.5; ID sets sorted ascending.
6. Layout hints, if any, live in non-semantic comments of the form `//~ key=value`.

---

## 3. Morphology and Phonology

### String (Consonant) - Data Category
| String | Category | Consonant | Phonetic (KR) |
| :--- | :--- | :--- | :--- |
| 1 | Time / Order / Frequency | **N** | ㄴ (Alveolar Nasal) |
| 2 | Subject / Object / Variable | **T** | ㄷ (Alveolar Plosive) |
| 3 | Value / Quantity / Range | **K** | ㄱ (Velar Plosive) |
| 4 | Status / Attribute / Property | **M** | ㅁ (Bilabial Nasal) |
| 5 | Relation / Logic / Operation | **L** | ㄹ (Liquid) |
| 6 | Environment / Background / Domain | **S** | ㅅ (Alveolar Fricative) |

### Fret (Vowel) - Logical State
| Fret | Meaning | Pronunciation |
| :--- | :--- | :--- |
| 0 | Neutral / Origin | **a** (아) |
| 1 | Positive / Internal / Forward | **e** (에) |
| 2 | Negative / External / Backward | **i** (이) |
| 3 | Repeat / Set / Multiple | **o** (오) |
| 4 | Deep / Lower / Fixed | **u** (우) |
| 5 | Expansion / Upper / Modified | **oi** (외) |
| 6 | Interior / Auxiliary / Waiting | **ʌ** (어) |
| 7 | Horizontal / Equilibrium / Pending | **ɯ** (으) |
| 8 | Focus / Emphasis / Special | **y** (위) |
| 9 | Complex / Complete / Total | **wa** (와) |

Frets are **categories**, not magnitudes. No ordering, distance or averaging between frets is implied.

### Other symbols in the fret position
| Symbol | Meaning | Pronunciation |
| :--- | :--- | :--- |
| `x` | **Rest** — observed absence | **ø** |
| `+` `-` `=` `±` (ASCII alias of `±`: `pm`) | **Trend** versus the previous cell: increased / decreased / level / changed | written only |
| `m` before a number | **Negative sign** | **m** |

*Phonetic mode covers coordinate words only (string, ID, state, number, Rest). Marks and operators are written, not spoken. Phonetic expansion of IDs (§4.9) is defined for depth-1 addresses.*

---

## 4. Syntax

### 4.0 Domain Declaration
The domain must be declared with the highest priority before any data packet or sentence group begins.

1.  **Global Declaration:**
    *   **Linear:** `$DOMAIN NAME [unit] @dt=<n><unit>` at the top of the file/stream. It stays valid until the next `$DOMAIN` line or the end of the input. A session ends only at the explicit `$END` line.
    *   **Graphical:** Marked at the top-left of the first page, including Δt.
2.  **Local Override:**
    *   **Linear:** Mark as `(DOMAIN)` immediately before the [Key Signature]. Valid until the end of the sentence (`||`).
    *   **Graphical:** Written in parentheses above a specific measure (grid).
3.  **Δt:** `@dt=1ms` declares the real duration of one time cell. A domain without `@dt` is *untimed*: windows may then be written in cells only.
4.  **Inheritance:** A dotted name inherits from its parent: `ROBOTICS.SERVO` starts from `ROBOTICS` (strings, frets, IDs, units) and overrides only what its definition file states (§6).

### 4.1 Sentence Structure
*   **Linear:** `(Local Domain) [Key Sig] Clef [Meta …] Body ||`
*   **Clef is required.** (A v0.1 sentence without a clef is read as `G>`.)
*   **Meta** items are `@key=value`: `@id` (label), `@t` (absolute index of the first cell), `@ev` (evidence list), `@ok` (components found healthy), `@p` (score 0–1).
*   **Body** of `G>` / `F>`: Time Cells separated by `;`. Body of `C>`: one *clause* (§5.3). Body of `D>`: one *hypothesis* (§5.5).
*   **Slot order** inside a cell (recommended; canonical order): Time/Background (strings 1, 6) → Subject `^` / Topic (string 2) → Value, State, Action (strings 3, 4, 5) → Object `_`.

```
sentence := [ "(" DOMAIN ")" ] [ keysig ] clef { meta } body "||"
keysig   := "#" | "b" | "♮"
clef     := "G>" | "F>" | "C>" | "D>"
cell     := node { node }                       (nodes of one cell are parallel)
node     := STRING [ ":" path ] [ "'" content ] marks
path     := elem { ":" elem }         elem := INT | "{" INT { "," INT } "}"
content  := state | [ "m" ] number [ unit ] | "x" | "+" | "-" | "=" | "±"
marks    := [role] [! *] [?-family] [~~~ >> <<] [\ .] [@f @p] [= / ,] [bounds]
bounds   := "{" ( n | a..b | a.. | ..b | "±" tol [unit] )  …  "}"
```

### 4.2 Key Declarators and Case Markers
Four clefs separate the kinds of statement (Principle 5):

| Clef | Role | Time | May be evaluated as evidence? |
| :--- | :--- | :--- | :--- |
| **G>** (High Clef) | **Observation** — state declaration, static observed data | absolute cells | yes |
| **F>** (Low Clef) | **Action** — commands issued and dynamic energy flow | absolute cells | yes |
| **C>** (Contract Clef) | **Contract** — what must hold | relative windows | no (it is the yardstick) |
| **D>** (Diagnosis Clef) | **Diagnosis** — a hypothesis explaining violated contracts | refers by `@ev` | no (it is an output) |

*   **^ / _ :** Nominative (Agent / Output) / Objective (Target / Input).
*   **|| (Double Barline):** Sentence termination. (Session end is `$END`, §4.0.)

### 4.3 Time
*   **Cells.** `;` separates consecutive Time Cells (§4.10). Each cell is one Δt.
*   **Anchor.** `@t=4200` gives the absolute cell index of the first cell, so logs and contracts can be aligned.
*   **Quantized Jump** (no flux mark): the transition is instantaneous at the clock edge.
*   **Vector `/`** (suffix): ramp smoothly to the **next node of the same address**, in a later cell. `3:1'30/ ; 3:1'45` ramps from 30 to 45.
*   **Pulse `,`** (suffix): an explicit discrete jump (e.g., a commanded step), as opposed to a measured one.
*   **Tie `=`** (suffix): latch. The node is written once with `=`; following cells repeat the bare address with `=` (e.g., `4:3'1=` ; `4:3=` ; `4:3=`). The tie ends in the first cell that does not carry it.
*   **Rest vs. blank.** `'x` is a positive observation of silence. A node that is simply absent from a cell is *unobserved*.
*   **Bounds `{…}`** are measured in cells, or in time units converted through Δt (`{5ms}`). Forms: `{n}` = `{0..n}`; `{a..b}`; `{a..}` (at least); `{..b}` (at most). Placed after a **node** they bound its *duration* (the length of the run during which it holds); placed after an **arrow** they bound the *delay* (§5.3).
*   **Recurrence `@{p±e}`** (suffix): the node recurs every *p* cells, within ±*e*.

### 4.4 Addressing
*   `S:ID:ID…` is a path from coarse to fine. The meaning of each level is given by the domain definition (§6).
*   `S:{…}` or `…:{…}` designates a set at that level.
*   **Wiring** (who feeds whom) is declared in the domain definition with the existing symbols: `2:1^ ~ 2:2_` — "the output of 2:1 is connected to the input of 2:2" (`~` = connection).

### 4.5 Values
*   **Digit markers:** `P` ($10^1$), `V` ($10^2$), `B` ($10^3$), `r` decimal point. *Decomposition always starts from the highest marker (B > V > P).*
*   **Numerical Decomposition Rules:**
    1. If a **Thousands unit (`B`)** exists, the value is decomposed on `B` as the primary reference (the coefficient of `B` may have several digits).
    2. If the value is below a thousand, the **Hundreds unit (`V`)** takes priority.
*   **Sign.** A negative value is written with the prefix `m`: `3:3'm45` = −45.
*   **Unit.** Lowercase abbreviation attached to the value: `3:2'12r5a` = 12.5 A.
*   **Tolerance.** `{±2deg}` after a value, or inside an agreement relation (§5.3). Tolerance is a property of the *comparison*, not of the stored number.
*   **Trend** contents `'+` `'-` `'=` `'±` describe *change since the previous cell* and are used when the exact value is unknown or irrelevant. In a pattern, `'±` matches an observed `'+` **or** `'-` (any change); `'=` matches an observed level; a trend never matches an unobserved (blank) cell.
*   **No derivatives.** Contracts and observations cannot differentiate or filter values. Rates are computed by a Feature Adapter and delivered as trend nodes (`'+ '- '= '±`) or as state nodes (for example a "high speed" fret).

### 4.6 Logical, Relational and Precision Notation
*   `!` / `*` : Negation (Halt; in a contract, *prohibition*) / Emphasis (Critical Point)
*   `?` : Question/Undetermined (`??`: Oscillating error, `~?`: Estimated value)
*   `~` : Connection / Belonging (also: *node belongs to fault mode*, §5.5)
*   `&` : Simultaneous Occurrence (same cell) / Selective Parallel
*   `;` : Sequence of cells (inside a contract pattern)
*   `+` / `-` : Increase / Decrease — arithmetic on values
*   `->{w}` : Causal Relationship — *response* (§5.3); `<-{w}`: *precondition*
*   `<=>` : Agreement (§5.3)
*   `\` : **Fine Calibration** · `.` : **Single Pulse Execution**
*   `>>` / `<<` : Crescendo (Acceleration) / Decrescendo (Deceleration)

### 4.7 Operator Binding Priority
Unless explicitly grouped with `( )` or overridden by an explicitly declared domain rule, operators bind in the order below (tightest first). Operators on the same level are evaluated from left to right.

1. Node marks (`! * ? ?? ~? ~~~ >> << \ . = / , @f @p {…}`) — `?` binds to the immediately preceding symbolic unit
2. `~`
3. `+ -`
4. `&`
5. `;`
6. `<=>`
7. `->` `<-`

*(v0.1 bound `->` tighter than `&`, which made `A & B -> C` read as `A & (B -> C)`. v0.2 binds arrows loosest so that a contract relates whole conjunctions; see Appendix B.)*

### 4.8 Interpretation Priority
| String | Default Interpretation |
| :--- | :--- |
| 1, 4, 5 | Fret Priority |
| 2, 6 | ID Priority |
| 3 | Always interpreted as Physical Value |

String 3 prioritizes numeric decomposition semantics, while other strings prioritize logical fret interpretation unless domain-defined otherwise.

On strings 2 and 6, a **two-digit** fret without a colon is read as *ID digit + state digit* (`2'31` = ID 3, state 1), matching the pronunciation rule of §4.9. Use `2:3'1` for anything deeper.

#### Primitive and Composite State Rule
Frets from 0 to 9 are treated as primitive atomic logical states. Values above 9 are interpreted as numeric values unless explicitly redefined within a domain specification. Composite states **must** be expressed through relational composition (`4'1&4'3`) rather than by expanding the primitive fret inventory.

### 4.9 Phonetic Expansion for ID Designation
Pronunciation rules when designating a specific target on String 2 (T) or String 6 (S):
*   **Rule:** `String Consonant + ID Fret Vowel + State Fret Vowel` (depth-1 addresses only)

### 4.10 Time Cell Delimiter
In Linear Mode, a semicolon (`;`) separates consecutive Time Cells. Each Time Cell corresponds to a single Jeongganbo grid cell in Graphical Mode and represents one discrete temporal frame (Δt).

```
$DOMAIN ROBOTICS
G> 1'3 2'2 4'0 ;
   1'4 2'2 4'1 ;
   1'5 2'2 4'1 ||
```
This sequence contains three consecutive Time Cells followed by sentence termination.

### 4.11 Comments and Directives
*   `//` starts a comment that runs to the end of the line. Comments carry no meaning.
*   Lines beginning with `@` inside a **domain definition file** are directives (§6). Inside a sentence, `@` introduces meta items, `@f`/`@p` weights and `@{…}` recurrence.

---

## 5. Advanced Control Logic

### 5.1 Key Signature
A key signature states the **mode context** of the sentence it prefixes.
*   **Sharp (#):** System **active**. Nodes in the sentence default to weight `@f`.
*   **Flat (b):** System **standby**. Nodes default to weight `@p`.
*   **Natural (♮):** Reset all previous context variables (mode, clef, anchor, open ties).

In `G>`/`F>` sentences the key signature *records* the mode of those cells. In a `C>` sentence it *scopes* the contract: the contract is evaluated only in cells whose recorded mode matches. In a `D>` sentence it states the mode in which the hypothesis was formed.

### 5.2 Systemic Dissonance
**Dissonance** is a violation of a contract by observations that are individually valid. It arises from the *relation* between nodes, never from one node alone. The earlier v0.1 case — conflicting data within a single cell (e.g., simultaneous `+` and `-` on one target) — is the **vertical** kind below.

| Kind | Contract asks for … | Typical servo-loop cause |
| :--- | :--- | :--- |
| **Vertical** | co-occurrence or exclusion in one cell | status says ON, current is zero |
| **Horizontal** | an order of events | acknowledge without request |
| **Rhythmic** | latency window, duration, recurrence | late response, timeout, jitter |
| **Rest** | a response *must* appear (or stay silent) | lost acknowledgement |
| **Causal pair** | an effect follows a command | command given, nothing moves |
| **Concordance** | redundant measurements agree | motor and load encoders disagree |
| **Modal** | mode-specific constraints | motion while in standby |
| **Structural** | propagation along wiring | driver output changes, motor input does not |

A system that satisfies every *node-local* check but violates a contract is said to be in **systemic dissonance**.

### 5.3 Contracts (`C>`)
A contract is a single clause. It never describes what happened; it is evaluated against `G>`/`F>` evidence.

*   **Pattern:** nodes joined by `&` (same cell) and `;` (consecutive cells).
*   **Response:** `P ->{a..b} Q` — whenever `P` holds at cell *t*, `Q` must hold at some cell in [*t*+*a*, *t*+*b*].
*   **Window rule:** the window of an arrow **must have an upper bound** (`{b}`, `{a..b}`, `{5ms}`). An unbounded arrow cannot be decided and is rejected.
*   **Precondition:** `Q <-{a..b} P` — whenever `Q` holds at *t*, `P` must have held at some cell in [*t*−*b*, *t*−*a*].
*   **Chain:** `A ->{w1} B ->{w2} C` means `A ->{w1} B` and `B ->{w2} C`.
*   **Prohibition:** `( P )!` — `P` must never hold. `( P & Q )!` — mutual exclusion.
*   **Duration:** `N{a..b}` — whenever node `N` holds, its run lasts between *a* and *b* cells.
*   **Recurrence:** `N@{p±e}`.
*   **Agreement:** `X <=>{±tol a..b} Y` — values (or states) of `X` and `Y` agree within the tolerance, allowing `Y` to lag by *a*…*b* cells.
*   **Structural:** `2:2'1^ ->{0..1} 2:3'1_` — output side of one component, input side of the next.
*   **Scope:** a key signature before `C>` restricts the contract to a mode (§5.1).

```
C> @id=C2 3:2'+ ->{1..4} 3:3'+ ||                     // commanded current rises → measured current rises in 1–4 cells
C> @id=C5 3:4 <=>{±2deg 0..3} 3:5 ||                  // motor-side and load-side position agree
b C> @id=C6 ( 4:3'1 )! ||                             // in standby the motor must never be active
```

### 5.4 Evaluation Semantics
Every contract, at every trigger, yields one of three results:
*   **Satisfied** — the required relation was observed.
*   **Violated** — it was not, although all the evidence the window needs was observed. A violation record carries `(contract, trigger cell, kind, reason)` where *reason* is one of: *missing*, *late*, *early*, *forbidden-present*, *too-short*, *too-long*, *off-period*, *disagrees*.
*   **Unknown** — a needed node was *unobserved* (blank), or the window runs past the end of the data. **Unknown is never counted as a violation**, and a Rest (`'x`) is *observed* evidence, not a gap.

Each trigger is evaluated independently; overlapping triggers do not merge. Evaluation is causal: a result about the window ending at cell *t* may be reported no earlier than *t*.

### 5.5 Diagnoses (`D>`)
A diagnosis is a hypothesis: *this component is in this fault mode, and that explains these violations.*

```
D> @id=H1 @ev=C5 @ok=2:1,2:2,2:3,6:1,6:2,6:3 @p=0.7 2:4 ~ slip ||
```
*   **Hypothesis:** `address ~ fault-name` (`~` = belonging: the component belongs to that fault mode). Fault names are lowercase identifiers defined in the domain definition (§6).
*   **`@ev`** lists the contracts explained; it must name at least one violated contract. **`@ok`** lists components found healthy.
*   **Confidence:** no mark = confirmed (e.g., by an intervention); `~?` = estimated; `?` = open candidate; `??` = evidence conflicts. **`@p`** is an optional score; a ranking among hypotheses is expressed by `@rank=n`.
*   **Validity rules.** A `D>` sentence is *well-formed* only if (1) every cited contract has, in the domain's wiring or ownership relations, a path to the hypothesised component; (2) no component is both hypothesised and listed in `@ok`; (3) it does not cite contracts that were satisfied or unknown.

### 5.6 Localization Principles (normative minimum)
This specification does not prescribe an algorithm. It requires only that a conforming diagnosing tool:
1.  reports hypotheses as `D>` sentences, never as free text;
2.  keeps *node-local* faults apart from *relational* ones (a hypothesis that is fully explained by a single node's own range or rate check is not systemic dissonance);
3.  lists the components it exonerated, and why, in `@ok`;
4.  marks a result **Unknown** rather than guessing when evidence is unobserved.
Informative guidance is in Appendix C.

---

## 6. Domain Definition File
Principle 3 says numbers mean what the *defined domain* says. This section defines how a domain is defined. A file with the extension `.melogdef` consists of directives, one per line (comments with `//`):

| Directive | Meaning |
| :--- | :--- |
| `$DOMAIN NAME[.SUB] [unit] @dt=…` | name, optional parent, base unit, Δt |
| `@string n "text"` | domain meaning of string *n* |
| `@fret d "text"` / `@fret n:ID d "text"` | meaning of fret *d*, globally or only on one address |
| `@id path "NAME" [unit]` | name of an address (and the unit of a value channel) |
| `@wire X^ ~ Y_` | the output of *X* feeds the input of *Y* |
| `@measure S ~ X` | sensor/value channel *S* measures component *X* |
| `@mode name #\|b` | names an operating mode |
| `@contract` *sentence* | a `C>` sentence belonging to the domain |
| `@fault name ~ path prior=… explains=C1,C2` | fault mode, its host component, prior, and the contracts it typically violates |
| `@adapter name ...` | declares an external Feature Adapter that emits nodes (§1 non-goals) |

---

## 7. Example: $DOMAIN ROBOTICS.SERVO

### 7.1 Definition (excerpt)
```
$DOMAIN ROBOTICS.SERVO [deg] @dt=1ms          // child of ROBOTICS (frets 0–9 as in the ROBOTICS table)

@string 1 "Loop timing / sequence"
@string 2 "Component"
@string 3 "Command or measured value"
@string 4 "Component status"
@string 5 "Link / handshake phase between components"
@string 6 "Sensor, environment, safety"

@id 2:1 "CTRL"        ; @id 2:1:1 "POS_LOOP" ; @id 2:1:2 "VEL_LOOP" ; @id 2:1:3 "CUR_LOOP"
@id 2:2 "DRV"         ; @id 2:2:1 "GATE"     ; @id 2:2:2 "POWER"
@id 2:3 "MOT"         ; @id 2:4 "TRN"        ; @id 2:5 "LOAD" ; @id 2:5:2 "BRAKE"
@id 6:1 "ENC_M"  ; @id 6:2 "CUR_S" ; @id 6:3 "ENC_L" ; @id 6:4 "TEMP_M" ; @id 6:5 "VBUS" ; @id 6:6 "ESTOP"
@id 3:1 "CMD_POS" deg ; @id 3:2 "CMD_CUR" a ; @id 3:3 "I_PHASE" a
@id 3:4 "POS_M"  deg ; @id 3:5 "POS_L"  deg ; @id 3:6 "VEL_M" rpm

@fret 5:1 1 "REQ"  ; @fret 5:1 2 "ACK" ; @fret 5:1 9 "DONE"

@wire 2:1^ ~ 2:2_ ; @wire 2:2^ ~ 2:3_ ; @wire 2:3^ ~ 2:4_ ; @wire 2:4^ ~ 2:5_
@measure 6:1 ~ 2:3 ; @measure 6:2 ~ 2:2 ; @measure 6:3 ~ 2:5
@measure 3:2 ~ 2:1:3 ; @measure 3:3 ~ 6:2 ; @measure 3:4 ~ 6:1 ; @measure 3:5 ~ 6:3 ; @measure 3:6 ~ 6:1
@measure 4:1 ~ 2:1 ; @measure 4:2 ~ 2:2 ; @measure 4:3 ~ 2:3 ; @measure 4:4 ~ 2:4 ; @measure 4:5 ~ 2:5 ; @measure 5:1 ~ 2:2

@contract C> @id=C1 5:1'1 ->{1..3} 5:1'2 ->{1..5} 4:3'1 ||
@contract C> @id=C2 3:2'+ ->{1..4} 3:3'+ ||
@contract C> @id=C3 3:3'+ ->{2..10} 3:6'± ||
@contract C> @id=C4 3:6'± ->{0..2} 3:4'± ||
@contract C> @id=C5 3:4 <=>{±2deg 0..3} 3:5 ||
@contract b C> @id=C6 ( 4:3'1 )! ||
@contract C> @id=C7 1'1@{10±1} ||
@contract C> @id=C8 6:6'1 ->{0..2} 4:2'0 & 4:3'0 ||

@fault slip        ~ 2:4   prior=0.02 explains=C5
@fault frozen_enc  ~ 6:1   prior=0.03 explains=C4
@fault drv_lag     ~ 2:2   prior=0.04 explains=C2
@fault ack_loss    ~ 5:1   prior=0.02 explains=C1
// second release (not yet defined): brake_drag, vbus_sag, thermal_derate
```
*The IDs, thresholds and priors above are an illustration for the first prototype; they must be reviewed by a servo-drive engineer.*

### 7.2 Case: coupling slip (every sensor is individually healthy)
```
$DOMAIN ROBOTICS.SERVO [deg] @dt=1ms
# G> @t=4200 3:2'+ 3:3'= 3:4'= 3:5'= 3:6'= ;
            3:2'= 3:3'+ 3:4'= 3:5'= 3:6'= ;
            3:2'= 3:3'= 3:4'= 3:5'= 3:6'= ;
            3:2'= 3:3'= 3:4'= 3:5'= 3:6'+ ;
            3:2'= 3:3'= 3:4'+ 3:5'= 3:6'+ ;
            3:2'= 3:3'= 3:4'1V8deg 3:5'9P2deg 3:6'= ||
```
*   Command current rises (cell 4200), measured current follows one cell later (C2 satisfied), velocity responds two cells after that (C3 satisfied), and the motor encoder moves (C4 satisfied) — **the electrical side and the motor side are healthy.**
*   At cell 4205 the motor-side position reads 108 deg and the load-side position 92 deg: **C5 violated (reason: disagrees)** — a *Concordance* dissonance.
*   Each encoder, taken alone, is plausible. Only the relation between them is wrong.

Diagnosis:
```
D> @id=H1 @ev=C5 @ok=2:1,2:2,2:3,6:1,6:2,6:3 @p=0.7 2:4 ~ slip ||
```
With the first-release fault dictionary only `slip` explains C5: the transmission lies between the healthy motor side and the unresponsive load side. (`brake_drag`, planned for the second release, would be the next candidate.)

### 7.3 Case: late current response (Rhythmic dissonance)
Command current rises at cell 5000; measured current rises at cell 5009. C2 demands 1–4 cells → **violated (reason: late)**. C3 stays *unknown* because the data ends before its window closes, and C4 is not triggered because the velocity has not changed yet; neither is counted as a violation.
```
D> @id=H3 @ev=C2 @p=0.5 2:2 ~ drv_lag ||
```

---

## 8. Conformance Levels
| Level | Requirements |
| :--- | :--- |
| **L1 Core** | Strict parse of `G>` `F>` sentences (§4); domain declaration with inheritance; error reporting with section numbers |
| **L2 Contract** | L1 + `C>` parsing and three-valued evaluation with violation records (§5.3–5.4) |
| **L3 Diagnosis** | L2 + `D>` well-formedness checking and generation (§5.5–5.6) |
| **LG Graphical** | Round-trip of §2.3 with canonical Linear output |

A conforming implementation **must not silently accept** notation that this specification does not define; it must report it.

---

## 9. Appendices

### Appendix A — Expressiveness checklist (servo loop)
Each failure class and the sentence that expresses it. A class that cannot be written is a defect of the specification.

| Failure class | Contract (`C>`) |
| :--- | :--- |
| Command not followed | `3:2'+ ->{1..4} 3:3'+` |
| Response too late / too early | `->{a..b}` window with *late* / *early* reasons |
| Lost handshake | `5:1'1 ->{1..3} 5:1'2` |
| Illegal order | `5:1'2 <-{1..3} 5:1'1` |
| Frozen / stuck sensor | `3:6'± ->{0..2} 3:4'±` |
| Redundant sensors disagree | `3:4 <=>{±2deg} 3:5` |
| Illegal state combination | `( 4:2'0 & 4:3'1 )!` |
| State stays too long | `4:3'4{..20}` |
| Timing jitter / lost heartbeat | `1'1@{10±1}` |
| Motion in standby | `b C> ( 4:3'1 )!` |
| Propagation failure along wiring | `2:2'1^ ->{0..1} 2:3'1_` |
| Safety stop not obeyed | `6:6'1 ->{0..2} 4:2'0 & 4:3'0` |
| Stale (latched) vs. re-sampled value | Tie `=` in observation + duration bound on the contract |
| **Out of scope:** waveform shape, spectral signatures | handled by a Feature Adapter that emits a node (e.g., `6:7'4` "vibration alarm") |

### Appendix B — Changes from v0.1
| Area | v0.1 | v0.2 | Reason |
| :--- | :--- | :--- | :--- |
| Purpose | compression, numeric data transport | mediation and systemic-dissonance localization | focus |
| Clefs | `G>` `F>` | + `C>` `D>`; clef required | Principle 5 |
| Δt | "domain or system configuration" | `@dt=` in the declaration | was not writable |
| Session end | `\|\|` (also sentence end) | `$END` | collision |
| Vector / Pulse | binary operators `/` `,` | node suffixes | cross-cell connection was not writable |
| Multi-ID | `,` | `{1,2,3}` | `,` was also Pulse |
| Tie | graphical only | `=` | had no Linear form |
| Dynamics f/p | graphical only | `@f` `@p` | had no Linear form |
| Negative numbers | none | `m` prefix | EEG, errors, angles |
| Rest | none | `'x` | absence ≠ unobserved |
| Trend | none | `'+ '- '= '±` | value unknown, change known |
| Nested IDs | one level | any depth | component hierarchies |
| `->` | meaning of time unspecified | window `{a..b}`, `<-` | contracts |
| Precedence | `->` tighter than `&` | arrows loosest | `A & B -> C` |
| `+` `-` | increase / decrease | arithmetic on values | comparisons |
| Composite states | allowed by domain | relational composition only | keep fret inventory primitive |
| Key signature | "weight increase" (undefined) | mode scope and default weight | testable |
| Harmonic Collision | §5.2, one kind | §5.2 Systemic Dissonance, eight kinds | core purpose |
| Phonetic | roles unspecified | depth-1 only; marks written | explicit scope |
| Comments | none | `//` | files and samples |
| Domain definition | informal | `.melogdef` (§6) | Principle 3 |
| Derivatives | unspecified | only through Feature Adapters | keep the language small and decidable |

### Appendix C — Informative: how to look for dissonance
Not normative; a suggested order of work for a diagnosing tool.
1.  **Node-local checks first** (range, rate, plausibility). Nodes that pass become "healthy candidates"; if the system still misbehaves, the cause is relational.
2.  **Evaluate all contracts** into satisfied / violated / unknown. Keep *unobserved* and *Rest* apart. Debounce: report a violation only when it persists for a domain-set number of cells.
3.  **Propose contracts from normal operation.** Mine frequently co-occurring states, state orders and command→response delay distributions from normal data, write them as `C>` sentences, and let a human approve them in the score. Approved contracts become monitored.
4.  **Localize on the wiring graph.** Treat the violated contracts as symptoms and the components as suspects. Prefer the *smallest set of components* that explains all violated contracts and none of the satisfied ones (model-based diagnosis, minimal hitting sets). When violations lie along the signal chain, look for the **boundary** between the last healthy link and the first unhealthy one; the components on both sides of that boundary are the first suspects.
5.  **Rank** by number of violations explained, simplicity, the domain's prior for each fault mode, and which violation began first (upstream first). Compare against the fault dictionary's `explains` lists; report *unknown pattern* when nothing matches.
6.  **Evaluate the whole pipeline** on fault-injection runs (latency, freeze, offset, wiring swap, mode error): top-*k* hit rate, time to detection, false-alarm rate. Do not claim performance without these numbers.

### Appendix D — Informative: corpora for validating the first domain
Public datasets mostly label anomalies on whole recordings; for *systemic* cases, plan to add your own fault-injection runs.
*   MERL **ME-AD** — Mitsubishi RV-7FM 6-DoF manipulator, a real progressive fault (gearbox lubricant removed from the joint-3 actuator): https://merl.com/research/downloads/ME-AD · data DOI https://doi.org/10.5281/zenodo.20817530
*   **AURSAD** — UR3e screwdriving, labelled anomalies, joint positions/velocities/currents/torques at 100 Hz: https://arxiv.org/pdf/2107.01955
*   **UR5e anomaly dataset** (Zenodo 5849300): https://zenodo.org/records/5849300
*   **Multi-Sensor Condition-Monitoring Dataset of a Brushed DC Servo Motor** (Mendeley Data): https://data.mendeley.com/datasets/g28trvywnx/7
*   **FactoryNet** — multi-embodiment fault-injected corpus: https://arxiv.org/html/2605.09081
*   A digital failure twin and open-source dataset for a servo-driven robot (ROS): https://arxiv.org/pdf/2411.01360v1

### Appendix E — Reserved symbols
`$` domain/session · `@` meta, directives, weights, recurrence · `#` `b` `♮` key · `G> F> C> D>` clefs · `'` content · `:` path · `{ }` ID set / bounds · `( )` local domain / grouping · `;` cell separator · `||` sentence end · `^ _ |` roles · `! * ? ?? ~?` · `~~~ >> <<` · `\ .` · `= / ,` · `-> <- <=> & ~ + -` · `x` rest · `m` sign · `//` comment. No extension may reuse these.

### Appendix F — Decisions (v0.2)
1. **Operator priority:** arrows bind loosest (§4.7), so `A & B -> C` reads "(A and B) implies C".
2. **Clef is mandatory** (§4.1). A v0.1 sentence without a clef is read as `G>`.
3. **First-release fault dictionary:** `slip`, `frozen_enc`, `drv_lag`, `ack_loss`. Planned for the second release: `brake_drag`, `vbus_sag`, `thermal_derate`.
4. **No derivatives in the language:** rates come from Feature Adapters as trend or state nodes (§4.5). Tolerance comparison of values (`<=>{±tol}`) stays in the language.

### Appendix G — Reference checker
`tools/melogcheck.py` is a small reference implementation of this specification (strict parser, canonical printer, domain-definition loader, three-valued contract evaluator, `D>` well-formedness checker). `tools/test_spec.py` runs every example of this document through it:
```
python tools/test_spec.py README.md
```
It is a consistency tool for the *specification*, not a production engine. Where the specification leaves a detail open, the checker's choice is a proposal (for example, how a violation's *reason* — late, early, missing — is classified). Runnable examples are in `examples/`; `python tools/check_examples.py` evaluates them.

---

## Korean Documentation
원어(한국어)로 된 규칙서는 아래 링크에서 확인하실 수 있습니다.
*   [Korean Specification (README_KR.md)](./README_KR.md)
