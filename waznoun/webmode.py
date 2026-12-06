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

    Set WAZNOUN_MODE=web as an environment variable, or add WAZNOUN_MODE = "web" to the deployment's
    secrets. The old RASDIX_MODE is still read, so a deployment that set it before the rename keeps working.
    """
    for var in ("WAZNOUN_MODE", "RASDIX_MODE"):     # a deployment that set the old name keeps working
        if _flag(os.environ.get(var)):
            return True
    try:
        import streamlit as st

        try:
            for key in ("WAZNOUN_MODE", "RASDIX_MODE"):
                if _flag(st.secrets.get(key, "")):
                    return True
            return False
        except Exception:                    # no secrets file at all on the offline app
            return False
    except Exception:
        return False
