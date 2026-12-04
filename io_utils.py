# -*- coding: utf-8 -*-
"""파일 입력(TXT/CSV) 해석과 결과 내보내기(CSV/Excel)"""
from __future__ import annotations

import io

import pandas as pd
from openpyxl.utils import get_column_letter


def _decode(raw: bytes) -> str:
    for enc in ("utf-8-sig", "utf-8", "cp949", "euc-kr"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", errors="replace")


def load_uploaded(file) -> str:
    """
    업로드 파일 → 에디터에 넣을 MELOG 텍스트.
    · TXT : 그대로 사용
    · CSV : 'melog'/'sentence'/'text'/'문장' 열(없으면 첫 열)을 문장으로 사용.
            'domain'/'도메인' 열이 있으면 문장 앞에 (DOMAIN) 지역 재정의를 붙임.
            ※ 문장에 쉼표(Pulse)가 있으면 CSV 규칙대로 따옴표로 감싸야 합니다.
              CSV 로 읽지 못하면 줄 단위 TXT 로 취급합니다.
    """
    text = _decode(file.getvalue())
    if not file.name.lower().endswith(".csv"):
        return text
    try:
        df = pd.read_csv(io.StringIO(text), dtype=str, keep_default_na=False)
    except Exception:
        return text
    if df.empty:
        return ""
    names = {c: c.strip().lower() for c in df.columns}
    text_col = next((c for c, n in names.items()
                     if n in ("melog", "sentence", "text", "문장", "linear", "phonetic")), df.columns[0])
    dom_col = next((c for c, n in names.items() if n in ("domain", "도메인")), None)
    lines = []
    for _, r in df.iterrows():
        s = str(r[text_col]).strip()
        if not s:
            continue
        if "||" not in s:
            s += " ||"
        if dom_col and str(r[dom_col]).strip() and not s.startswith("("):
            s = f"({str(r[dom_col]).strip().upper()}) {s}"
        lines.append(s)
    return "\n".join(lines)


def to_csv_bytes(df: pd.DataFrame) -> bytes:
    """엑셀에서 한글이 깨지지 않도록 BOM 포함 UTF-8."""
    return df.to_csv(index=False).encode("utf-8-sig")


def to_excel_bytes(tables: dict[str, pd.DataFrame]) -> bytes:
    """여러 표를 시트별로 담은 .xlsx 바이트."""
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as xw:
        for name, df in tables.items():
            sheet = name[:31]
            df.to_excel(xw, sheet_name=sheet, index=False)
            ws = xw.sheets[sheet]
            ws.freeze_panes = "A2"
            for i, col in enumerate(df.columns, 1):
                longest = max([len(str(col))] + [len(str(v)) for v in df[col].head(200)])
                ws.column_dimensions[get_column_letter(i)].width = min(60, longest + 2)
    return buf.getvalue()


def read_numeric_csv(file) -> pd.DataFrame:
    """수치 CSV(헤더 포함)를 DataFrame 으로. 한글 인코딩 자동 처리."""
    return pd.read_csv(io.StringIO(_decode(file.getvalue())))
