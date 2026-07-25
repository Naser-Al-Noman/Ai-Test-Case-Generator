import streamlit as st

from gemini_client import (
    DEFAULT_MODEL,
    GeminiAPIError,
    GeminiConfigError,
    test_connection,
)

st.set_page_config(
    page_title="AI Test Case Generator",
    page_icon="🧪",
    layout="wide",
)

with st.sidebar:
    st.header("Settings")
    st.caption(f"Model: `{DEFAULT_MODEL}`")
    st.markdown("#### Gemini connection")
    st.caption("Checks that your API key works. Does not run on startup.")

    if st.button("Test Gemini Connection", use_container_width=True):
        with st.spinner("Contacting Gemini…"):
            try:
                reply = test_connection()
                st.success(f"✅ Connected — model replied: {reply}")
            except (GeminiConfigError, GeminiAPIError) as exc:
                st.error(f"❌ {exc}")
            except Exception as exc:  # noqa: BLE001
                st.error(f"❌ Unexpected error: {exc}")

st.title("AI Test Case Generator")
st.caption(
    "Paste a software requirement and generate structured test cases "
    "(Positive, Negative, and Edge) ready for export."
)

st.divider()

with st.container():
    st.subheader("Requirement")
    requirement = st.text_area(
        label="Software requirement",
        placeholder=(
            "Example: As a registered user, I want to reset my password "
            "via email so that I can regain access to my account when locked out."
        ),
        height=180,
        label_visibility="collapsed",
        help="Describe the feature, user story, or acceptance criteria to test.",
    )

    col_left, col_right = st.columns([1, 4])
    with col_left:
        generate_clicked = st.button(
            "Generate Test Cases",
            type="primary",
            use_container_width=True,
        )

if generate_clicked:
    if not requirement.strip():
        st.warning("Please enter a software requirement before generating test cases.")
    else:
        st.info("Test case generation coming in the next step.")

st.divider()

with st.container():
    st.subheader("Generated Test Cases")
    st.caption("Results will appear here after generation is connected in a later phase.")
