from pathlib import Path

import streamlit as st


_REPOSITORY_ROOT = Path(__file__).resolve().parents[2]


def apply_styles(theme: str) -> None:
    css = (_REPOSITORY_ROOT / "streamlit_styles.css").read_text(
        encoding="utf-8"
    )
    if theme == "light":
        css += "\n" + (
            _REPOSITORY_ROOT / "streamlit_light_styles.css"
        ).read_text(encoding="utf-8")
    st.markdown(f"<style>{css}</style>", unsafe_allow_html=True)
