"""Which edition is running: the offline Windows app, or the online trial on a server.

The offline app is the default and the only one that keeps data on the user's machine. The online trial is a
separate deployment (Streamlit Community Cloud or Hugging Face Spaces) that must say, in the page itself, that
the file is uploaded to a server, and must not pretend to store anything for the visitor.
"""
from __future__ import annotations

import os

_TRUE = ("web", "online", "1", "true", "yes", "on")


def _flag(value) -> bool:
    return str(value or "").strip().lower() in _TRUE


def is_web() -> bool:
    """True when this process is the online trial.

    Set WAZNOUN_MODE=web as an environment variable, or add WAZNOUN_MODE = "web" to the deployment's secrets.
    """
    if _flag(os.environ.get("WAZNOUN_MODE")):
        return True
    try:
        import streamlit as st

        try:
            return _flag(st.secrets.get("WAZNOUN_MODE", ""))
        except Exception:                    # no secrets file at all on the offline app
            return False
    except Exception:
        return False
