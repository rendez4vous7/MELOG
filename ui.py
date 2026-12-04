# -*- coding: utf-8 -*-
"""Streamlit 버전 호환 UI 헬퍼"""
import pandas as pd
import streamlit as st


def show_df(df: pd.DataFrame, height=None):
    kw = {"hide_index": True}
    if height:
        kw["height"] = height
    try:
        st.dataframe(df, width="stretch", **kw)
    except Exception:
        st.dataframe(df, use_container_width=True, **kw)


def show_fig(fig, key: str):
    if fig is None:
        st.info("표시할 데이터가 없습니다.")
        return
    try:
        st.plotly_chart(fig, width="stretch", key=key)
    except Exception:
        st.plotly_chart(fig, use_container_width=True, key=key)


def download(label, data, file_name, mime, key):
    try:
        st.download_button(label, data, file_name=file_name, mime=mime, key=key, width="stretch")
    except Exception:
        st.download_button(label, data, file_name=file_name, mime=mime, key=key, use_container_width=True)
