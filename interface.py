import json
from functools import lru_cache
from pathlib import Path

import streamlit as st


CATALOG_PATH = Path(__file__).with_name("interface.zh.json")


@lru_cache(maxsize=4)
def load_catalog(path, revision):
    return json.loads(path.read_text(encoding="utf-8"))


def catalog():
    return load_catalog(CATALOG_PATH, CATALOG_PATH.stat().st_mtime_ns)


def translate(message, **values):
    if st.session_state.get("interface-language", "zh") == "zh":
        message = catalog().get(message, message)
    return message.format(**values) if values else message


def columns(*names):
    return {name: translate(name) for name in names}


def initial_language():
    return "en" if st.query_params.get("lang") == "en" else "zh"


def language_name(code):
    return catalog()["Chinese"] if code == "zh" else "English"


def remember_language():
    selected = st.session_state.get("interface-language") or initial_language()
    st.session_state["interface-language"] = selected
    if selected == "en":
        st.query_params["lang"] = "en"
    elif "lang" in st.query_params:
        del st.query_params["lang"]
