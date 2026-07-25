import streamlit as st

from gemini_client import (
    DEFAULT_MODEL,
    GeminiAPIError,
    GeminiConfigError,
    GeminiParseError,
    generate_test_cases,
    test_connection,
)
from utils import (
    dataframe_to_csv_bytes,
    dataframe_to_excel_bytes,
    test_cases_to_dataframe,
    type_summary,
)

st.set_page_config(
    page_title="AI Test Case Generator",
    page_icon="🧪",
    layout="wide",
)

if "test_cases_df" not in st.session_state:
    st.session_state["test_cases_df"] = None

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
        st.warning("Please enter a requirement first.")
    else:
        with st.spinner("Generating test cases..."):
            try:
                test_cases = generate_test_cases(requirement)
                st.session_state["test_cases_df"] = test_cases_to_dataframe(test_cases)
            except (GeminiConfigError, GeminiAPIError, GeminiParseError) as exc:
                st.error(str(exc))
            except Exception as exc:  # noqa: BLE001 — lightweight for now
                st.error(f"Unexpected error: {exc}")

st.divider()

with st.container():
    st.subheader("Generated Test Cases")

    df = st.session_state.get("test_cases_df")
    if df is not None and not df.empty:
        st.success(f"✅ Generated {type_summary(df)}")
        st.dataframe(
            df,
            use_container_width=True,
            hide_index=True,
            column_config={
                "Test Case ID": st.column_config.TextColumn(
                    "Test Case ID",
                    width="small",
                ),
                "Title": st.column_config.TextColumn(
                    "Title",
                    width="medium",
                ),
                "Preconditions": st.column_config.TextColumn(
                    "Preconditions",
                    width="medium",
                ),
                "Test Steps": st.column_config.TextColumn(
                    "Test Steps",
                    width="large",
                ),
                "Expected Result": st.column_config.TextColumn(
                    "Expected Result",
                    width="large",
                ),
                "Priority": st.column_config.TextColumn(
                    "Priority",
                    width="small",
                ),
                "Type": st.column_config.TextColumn(
                    "Type",
                    width="small",
                ),
            },
        )

        st.markdown("#### Export")
        csv_col, xlsx_col, _ = st.columns([1, 1, 3])
        with csv_col:
            st.download_button(
                label="⬇️ Download as CSV",
                data=dataframe_to_csv_bytes(df),
                file_name="test_cases.csv",
                mime="text/csv",
                use_container_width=True,
            )
        with xlsx_col:
            st.download_button(
                label="⬇️ Download as Excel",
                data=dataframe_to_excel_bytes(df),
                file_name="test_cases.xlsx",
                mime=(
                    "application/vnd.openxmlformats-officedocument"
                    ".spreadsheetml.sheet"
                ),
                use_container_width=True,
            )
    else:
        st.caption("Generated test cases will appear here as a table.")
