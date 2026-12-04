# -*- coding: utf-8 -*-
"""체험용 다변량 데모 데이터 (고정 시드). 일부러 '사건'을 심어 두어 탐지 기능을 확인할 수 있습니다."""
from __future__ import annotations

import numpy as np
import pandas as pd


def demo_biomed(seed: int = 7):
    """EEG 4채널 + 심박 + SpO2.  6–8초 구간에 발작 유사 3Hz 스파이크-웨이브(Fp1·Fp2·C3)와 심박 상승."""
    rng = np.random.default_rng(seed)
    fs, n = 50, 600
    t = np.arange(n) / fs
    ev = ((t >= 6) & (t < 8)).astype(float)
    sw = np.sin(2 * np.pi * 3 * t) * ev
    nz = lambda s=1.0: rng.normal(0, s, n)
    df = pd.DataFrame({
        "EEG_Fp1": 20 * np.sin(2 * np.pi * 10 * t) + 8 * np.sin(2 * np.pi * 20 * t + .5) + nz(6) + 60 * sw,
        "EEG_Fp2": 18 * np.sin(2 * np.pi * 10 * t + .3) + 7 * np.sin(2 * np.pi * 18 * t) + nz(6) + 55 * sw,
        "EEG_C3": 15 * np.sin(2 * np.pi * 10 * t + 1.0) + nz(9) + 30 * sw,
        "EEG_O1": 25 * np.sin(2 * np.pi * 10 * t + 2.0) + nz(5),
        "HR_bpm": 72 + 3 * np.sin(2 * np.pi * 0.1 * t) + nz(.8) + 22 / (1 + np.exp(-(t - 7) * 2.5)),
        "SpO2": 97 + nz(.25) - 2.5 / (1 + np.exp(-(t - 7.5) * 3)),
    })
    units = dict(EEG_Fp1="uv", EEG_Fp2="uv", EEG_C3="uv", EEG_O1="uv", HR_bpm="bpm", SpO2="pct")
    return df, dict(domain="BIOMED_EX", dt=1 / fs, units=units,
                    desc="EEG 4ch + 심박 + SpO2 · 50Hz · 12초 · 6–8초에 발작 유사 이벤트")


def demo_quant(seed: int = 11):
    """5개 자산 + 변동성지수.  250일째에 리스크오프 국면으로 상관구조 전환."""
    rng = np.random.default_rng(seed)
    n = 500
    reg = (np.arange(n) >= 250).astype(int)
    sig = np.where(reg == 0, 0.007, 0.018)
    m = rng.normal(0, 1, n) * sig - 0.0015 * reg
    e = lambda s: rng.normal(0, s, n)
    beta = {"Gold": (0.1, -0.5), "USDKRW": (-0.3, -0.8), "Oil": (0.5, 0.9), "Bond": (-0.1, -0.6)}
    b = lambda k: np.where(reg == 0, beta[k][0], beta[k][1])
    ret = pd.DataFrame({
        "Equity": m + e(.004),
        "Gold": b("Gold") * m + e(.008),
        "USDKRW": b("USDKRW") * m + e(.005),
        "Oil": b("Oil") * m + e(.015),
        "Bond": b("Bond") * m + e(.003),
    })
    price = 100 * (1 + ret).cumprod()
    price["VIX"] = 14 + 900 * ret["Equity"].rolling(10, min_periods=1).std().fillna(0.005)
    units = {c: "usd" for c in price.columns}
    units["VIX"] = "pt"
    return price.round(3), dict(domain="QUANT_EX", dt=None, units=units,
                                desc="5자산 + VIX · 500일 · 250일째 리스크오프 국면 전환(상관구조 변화)")


def demo_robotics(seed: int = 3):
    """4관절 각도 + 토크 + 힘.  280스텝에 충돌: 힘·토크 급등, 어깨 궤적 이탈."""
    rng = np.random.default_rng(seed)
    n = 400
    t = np.arange(n) * 0.02
    col = ((np.arange(n) >= 280) & (np.arange(n) < 295)).astype(float)
    j2 = 40 * np.sin(0.8 * t) - 12 * col
    acc = np.gradient(np.gradient(j2))
    df = pd.DataFrame({
        "J1_base": 30 * np.sin(0.5 * t) + rng.normal(0, .3, n),
        "J2_shoulder": j2 + rng.normal(0, .3, n),
        "J3_elbow": 55 + 25 * np.sin(0.8 * t + 1.0) + rng.normal(0, .3, n),
        "J4_wrist": 10 * np.sin(1.6 * t) + rng.normal(0, .3, n),
        "Torque_Nm": 5 + 400 * np.abs(acc) + 28 * col + rng.normal(0, .4, n),
        "Force_N": 2 + rng.normal(0, .5, n) + 45 * col,
    })
    units = dict(J1_base="deg", J2_shoulder="deg", J3_elbow="deg", J4_wrist="deg", Torque_Nm="nm", Force_N="n")
    return df.round(3), dict(domain="ROBOTICS", dt=0.02, units=units,
                             desc="4관절 + 토크 + 힘 · 400스텝 · 280스텝에 충돌 이벤트")


DEMOS = {
    "🧠 생체신호 (EEG 4ch + 심박 + SpO2)": demo_biomed,
    "📈 퀀트 (5자산 + VIX, 국면 전환)": demo_quant,
    "🤖 로보틱스 (4관절 + 토크 + 힘, 충돌)": demo_robotics,
}
