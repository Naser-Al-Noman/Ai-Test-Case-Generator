"""AI Test Case Generator — Streamlit UI."""

from __future__ import annotations

import traceback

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

MIN_REQUIREMENT_CHARS = 10
MAX_REQUIREMENT_CHARS = 5000

MSG_MISSING_KEY = (
    "⚠️ Gemini API key is missing or invalid. Please check your .env file."
)
MSG_PARSE_ERROR = (
    "⚠️ The AI response couldn't be parsed. Please try again — "
    "sometimes the model returns an unexpected format."
)
MSG_NETWORK_ERROR = (
    "⚠️ Couldn't reach Gemini right now. Please check your connection and try again."
)
MSG_UNEXPECTED = (
    "⚠️ Something went wrong while generating test cases. Please try again."
)


def _init_session_state() -> None:
    defaults = {
        "test_cases_df": None,
        "requirement_text": "",
        "generating": False,
        "pending_requirement": "",
        "just_generated": False,
        "parse_error": False,
        "last_requirement": "",
        "last_error": "",
    }
    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value


def _clear_workspace() -> None:
    st.session_state["requirement_text"] = ""
    st.session_state["test_cases_df"] = None
    st.session_state["generating"] = False
    st.session_state["pending_requirement"] = ""
    st.session_state["just_generated"] = False
    st.session_state["parse_error"] = False
    st.session_state["last_requirement"] = ""
    st.session_state["last_error"] = ""


def _queue_generation(requirement: str) -> None:
    st.session_state["pending_requirement"] = requirement
    st.session_state["last_requirement"] = requirement
    st.session_state["generating"] = True
    st.session_state["parse_error"] = False
    st.session_state["just_generated"] = False
    st.session_state["last_error"] = ""


def _run_generation(requirement: str) -> None:
    """Call Gemini and update session state. Always clears the generating flag."""
    try:
        test_cases = generate_test_cases(requirement)
        st.session_state["test_cases_df"] = test_cases_to_dataframe(test_cases)
        st.session_state["just_generated"] = True
        st.session_state["parse_error"] = False
        st.session_state["last_error"] = ""
    except GeminiConfigError:
        st.session_state["parse_error"] = False
        st.session_state["last_error"] = MSG_MISSING_KEY
    except GeminiParseError:
        st.session_state["parse_error"] = True
        st.session_state["last_requirement"] = requirement
        st.session_state["last_error"] = MSG_PARSE_ERROR
    except GeminiAPIError:
        st.session_state["parse_error"] = False
        st.session_state["last_error"] = MSG_NETWORK_ERROR
    except Exception:  # noqa: BLE001 — keep UI friendly; log full details
        st.session_state["parse_error"] = False
        traceback.print_exc()
        st.session_state["last_error"] = MSG_UNEXPECTED
    finally:
        st.session_state["generating"] = False
        st.session_state["pending_requirement"] = ""


def _validation_soft_warnings(requirement: str) -> None:
    length = len(requirement.strip())
    if 0 < length < MIN_REQUIREMENT_CHARS:
        st.warning(
            "Your requirement seems very short. "
            "Consider adding more detail for better test cases."
        )
    elif length > MAX_REQUIREMENT_CHARS:
        st.warning(
            "Your requirement is very long and may produce less focused results "
            "or be truncated by the model. Consider shortening it if possible."
        )


st.set_page_config(
    page_title="AI Test Case Generator",
    page_icon="🧪",
    layout="wide",
)

_init_session_state()

with st.sidebar:
    st.header("Settings")
    st.caption(f"Model: `{DEFAULT_MODEL}`")
    st.markdown("#### Gemini connection")
    st.caption("Checks that your API key works. Does not run on startup.")

    if st.button(
        "Test Gemini Connection",
        use_container_width=True,
        disabled=st.session_state["generating"],
    ):
        with st.spinner("Contacting Gemini…"):
            try:
                reply = test_connection()
                st.success(f"✅ Connected — model replied: {reply}")
            except GeminiConfigError:
                st.error(MSG_MISSING_KEY)
            except GeminiAPIError:
                st.error(MSG_NETWORK_ERROR)
            except Exception:  # noqa: BLE001
                traceback.print_exc()
                st.error(MSG_UNEXPECTED)

st.title("AI Test Case Generator")
st.markdown(
    "Paste a software requirement or user story below, then generate structured "
    "test cases (Positive, Negative, and Edge). Review the table and export to "
    "CSV or Excel when you're ready."
)

st.divider()

with st.container():
    st.subheader("Requirement")
    st.text_area(
        label="Software requirement",
        placeholder=(
            "Example: As a registered user, I want to reset my password "
            "via email so that I can regain access to my account when locked out."
        ),
        height=180,
        label_visibility="collapsed",
        help="Describe the feature, user story, or acceptance criteria to test.",
        key="requirement_text",
        disabled=st.session_state["generating"],
    )

    requirement = st.session_state.get("requirement_text", "")
    _validation_soft_warnings(requirement)

    gen_col, clear_col, _ = st.columns([1, 1, 3])
    with gen_col:
        generate_clicked = st.button(
            "Generate Test Cases",
            type="primary",
            use_container_width=True,
            disabled=st.session_state["generating"],
        )
    with clear_col:
        clear_clicked = st.button(
            "Clear",
            use_container_width=True,
            disabled=st.session_state["generating"],
        )

if clear_clicked:
    _clear_workspace()
    st.rerun()

if generate_clicked and not st.session_state["generating"]:
    if not requirement.strip():
        st.warning("Please enter a requirement first.")
    else:
        _queue_generation(requirement)
        st.rerun()

if st.session_state["generating"] and st.session_state.get("pending_requirement"):
    with st.spinner("🤖 Analyzing requirement and generating test cases..."):
        _run_generation(st.session_state["pending_requirement"])
    st.rerun()

if st.session_state.get("last_error"):
    st.error(st.session_state["last_error"])
    if st.session_state.get("parse_error") and st.session_state.get("last_requirement"):
        if st.button(
            "Retry",
            type="secondary",
            disabled=st.session_state["generating"],
        ):
            _queue_generation(st.session_state["last_requirement"])
            st.rerun()

st.divider()

with st.container():
    st.subheader("Generated Test Cases")

    df = st.session_state.get("test_cases_df")
    if df is not None and not df.empty:
        if st.session_state.pop("just_generated", False):
            st.success("Test cases generated successfully!")

        st.info(f"✅ Generated {type_summary(df)}")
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
                disabled=st.session_state["generating"],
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
                disabled=st.session_state["generating"],
            )
    else:
        st.caption("Generated test cases will appear here as a table.")
