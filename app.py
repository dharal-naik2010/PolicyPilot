"""PolicyPilot web app entrypoint: page config, theme CSS, secrets and top navigation.

streamlit run app.py
"""

import os
from pathlib import Path

import streamlit as st

st.set_page_config(page_title="PolicyPilot", page_icon="🛡️", layout="centered")
st.markdown(
    f"<style>{(Path(__file__).parent / 'ui' / 'style.css').read_text()}</style>",
    unsafe_allow_html=True,
)

# On Streamlit Community Cloud the key comes from st.secrets; locally from .env.
try:
    if "GEMINI_API_KEY" in st.secrets:
        os.environ.setdefault("GEMINI_API_KEY", st.secrets["GEMINI_API_KEY"])
except FileNotFoundError:
    pass

st.navigation(
    [
        st.Page("ui/assess.py", title="Assess a claim", default=True),
        st.Page("ui/monitoring.py", title="Monitoring"),
        st.Page("ui/about.py", title="How it works"),
    ],
    position="top",
).run()
