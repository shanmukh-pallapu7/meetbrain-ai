import os

import streamlit as st

_SECRET_NAMES = (
    "MEETBRAIN_DB_BACKEND",
    "MEETBRAIN_DB_PATH",
    "MEETBRAIN_LLM_API_KEY",
    "MEETBRAIN_LLM_MODEL",
    "MEETBRAIN_LLM_BASE_URL",
    "MEETBRAIN_LLM_MAX_COMPLETION_TOKENS",
    "MEETBRAIN_MAX_TRANSCRIPT_CHARS",
    "MEETBRAIN_MAX_QUERY_CHARS",
    "MEETBRAIN_MAX_DAILY_MEETING_ANALYSES",
    "MEETBRAIN_MAX_DAILY_RAG_QUESTIONS",
    "MEETBRAIN_MAX_DAILY_LLM_CALLS",
    "MEETBRAIN_MAX_DAILY_DEMO_SESSIONS",
)

try:
    for _secret_name in _SECRET_NAMES:
        if _secret_name in st.secrets and _secret_name not in os.environ:
            os.environ[_secret_name] = str(st.secrets[_secret_name])
except st.errors.StreamlitSecretNotFoundError:
    pass

from app.ui.app import run_app

run_app()
