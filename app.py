"""PolicyPilot web app entrypoint: page config, secrets and navigation.

streamlit run app.py
"""

import os

import streamlit as st

st.set_page_config(page_title="PolicyPilot", page_icon="🩺", layout="wide")

# On Streamlit Community Cloud the key comes from st.secrets; locally from .env.
try:
    if "GEMINI_API_KEY" in st.secrets:
        os.environ.setdefault("GEMINI_API_KEY", st.secrets["GEMINI_API_KEY"])
except FileNotFoundError:
    pass

st.navigation(
    [
        st.Page("ui/assess.py", title="Assess a claim", icon="🩺", default=True),
        st.Page("ui/monitoring.py", title="Monitoring", icon="📊"),
    ]
).run()
