import logging

import pandas as pd
import streamlit as st

from dashboard.data_loader import load_report
from dashboard.question_engine import (
    QuestionEngine,
    SUGGESTED_QUESTIONS,
    unsupported_question,
)


logger = logging.getLogger(__name__)

HISTORY_KEY = "ask_data_history"

MAX_HISTORY = 20


def load_question_reports():

    report_names = [
        "experiment_summary",
        "margin_decomposition",
        "novelty_effect",
        "forecast_city",
        "forecast_break_even",
    ]

    reports = {
        name: load_report(f"{name}.csv")
        for name in report_names
    }

    return reports


def initialize_conversation():

    if HISTORY_KEY not in st.session_state:

        st.session_state[HISTORY_KEY] = []


def clear_conversation():

    st.session_state[HISTORY_KEY] = []


def render_page_header():

    st.markdown(
        """
        <div style="
            color: #4F46E5;
            font-size: 13px;
            font-weight: 700;
            letter-spacing: 2px;
            margin-bottom: 8px;
        ">
            CONVERSATIONAL ANALYTICS
        </div>
        """,
        unsafe_allow_html=True,
    )

    st.title("Ask the Data")

    st.caption(
        "Explore Zippto's order performance, "
        "customer behaviour, experiment results "
        "and demand forecasts using plain English."
    )

    st.markdown(
        """
        <div style="
            background-color: #EEF2FF;
            border-left: 5px solid #4F46E5;
            padding: 20px 24px;
            border-radius: 10px;
            margin-top: 16px;
            margin-bottom: 20px;
            color: #1E1B4B;
            line-height: 1.7;
        ">
            <strong>Explore the business data</strong>
            <br>
            Ask a question about night delivery
            performance, profitability or customer
            behaviour. Each supported answer includes
            its underlying data source and supporting
            evidence.
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_capabilities():

    with st.expander(
        "What can I ask?",
        expanded=False,
    ):

        left, right = st.columns(2)

        with left:

            st.markdown(
                "**Order performance**"
            )

            st.markdown(
                """
                - Delivered order volume
                - Gross and net GMV
                - Average order value
                - Night order share
                - On-time delivery
                - Refund rate
                """
            )

            st.markdown(
                "**Unit economics**"
            )

            st.markdown(
                """
                - Total contribution margin
                - Contribution per order
                - City profitability rankings
                - Forecast break-even requirements
                """
            )

        with right:

            st.markdown(
                "**Experiment analysis**"
            )

            st.markdown(
                """
                - Free delivery frequency lift
                - Conversion impact
                - Average order value impact
                - Variable contribution impact
                - Delivery fee recovery
                - Persistence of treatment effects
                """
            )

            st.markdown(
                "**Demand and customers**"
            )

            st.markdown(
                """
                - Repeat customer rate
                - Four-week demand forecast
                - City-level demand projections
                - Additional orders required
                """
            )

        st.divider()

        st.markdown("**Available cities**")

        st.write(
            "Bengaluru, Mumbai, Gurugram "
            "and Hyderabad"
        )

        st.markdown("**Analysis periods**")

        st.write(
            "Historical performance — "
            "28 September to 22 November 2026"
        )

        st.write(
            "Demand forecast — "
            "23 November to 20 December 2026"
        )

        st.info(
            "This assistant uses rule-based question "
            "matching and predefined calculations. "
            "It supports a defined set of business "
            "questions. Ask one complete question "
            "at a time. Previous messages are displayed "
            "for reference and are not used to infer "
            "missing filters."
        )


def render_suggested_questions():

    st.subheader("Suggested questions")

    st.caption(
        "Choose a question to explore "
        "the underlying business results."
    )

    categories = {
        "Business performance": [
            0,
            1,
            2,
            3,
            4,
            11,
        ],
        "Free delivery experiment": [
            5,
            6,
            7,
        ],
        "Demand forecast": [
            8,
            9,
            10,
        ],
    }

    tabs = st.tabs(list(categories.keys()))

    selected_question = None

    for tab, indices in zip(
        tabs,
        categories.values(),
    ):

        with tab:

            columns = st.columns(3)

            for position, index in enumerate(
                indices
            ):

                question = (
                    SUGGESTED_QUESTIONS[index]
                )

                with columns[position % 3]:

                    clicked = st.button(
                        question,
                        key=f"suggested_question_{index}",
                        width="stretch",
                    )

                    if clicked:

                        selected_question = question

    return selected_question


def submit_question(engine, question):

    question = question.strip()

    if not question:
        return

    try:

        result = engine.answer_question(
            question
        )

    except (
        ValueError,
        KeyError,
        ZeroDivisionError,
        FileNotFoundError,
        IndexError,
        TypeError,
    ):

        logger.exception(
            "Question calculation failed"
        )

        result = unsupported_question(
            "The requested calculation could not "
            "be completed. Please check the available "
            "reports or try another supported question."
        )

    history = st.session_state[HISTORY_KEY]

    history.append(
        {
            "question": question,
            "title": result.title,
            "answer": result.answer,
            "source": result.source,
            "evidence": result.evidence,
            "supported": result.supported,
        }
    )

    st.session_state[HISTORY_KEY] = (
        history[-MAX_HISTORY:]
    )


def prepare_evidence(evidence):

    display_data = evidence.copy()

    display_data.columns = [
        column.replace("_", " ").title()
        for column in display_data.columns
    ]

    return display_data


def render_evidence(message, index):

    evidence = message["evidence"]

    if (
        evidence is None
        or not isinstance(evidence, pd.DataFrame)
        or evidence.empty
    ):
        return

    with st.expander(
        "View supporting evidence",
        expanded=False,
    ):

        display_data = prepare_evidence(
            evidence
        )

        st.dataframe(
            display_data,
            hide_index=True,
            width="stretch",
        )

        st.caption(
            f"Source — {message['source']}"
        )

        csv_data = evidence.to_csv(
            index=False
        ).encode("utf-8-sig")

        st.download_button(
            label="Download supporting data",
            data=csv_data,
            file_name=(
                f"zippto_evidence_{index + 1}.csv"
            ),
            mime="text/csv",
            key=f"evidence_download_{index}",
        )


def render_message(message, index):

    with st.chat_message("user"):

        st.text(message["question"])

    with st.chat_message("assistant"):

        if message["supported"]:

            st.markdown(
                f"**{message['title']}**"
            )

            st.write(
                message["answer"]
            )

            render_evidence(
                message,
                index,
            )

            st.caption(
                "Calculated from the project's "
                "validated analytical datasets."
            )

        else:

            st.warning(
                message["answer"]
            )

            st.caption(
                "Try one of the suggested questions "
                "or specify a supported business metric."
            )


def render_conversation():

    history = st.session_state[HISTORY_KEY]

    if not history:

        st.info(
            "Your conversation will appear here. "
            "Select a suggested question above or "
            "type your own question below."
        )

        return

    for index, message in enumerate(history):

        render_message(
            message,
            index,
        )


def render_conversation_header():

    left, right = st.columns([4, 1])

    with left:

        st.subheader("Conversation")

    with right:

        st.button(
            "Clear conversation",
            key="clear_ask_data_history",
            on_click=clear_conversation,
            width="stretch",
        )


def render_ask_page(
    metrics,
    customers,
    calendar,
):

    initialize_conversation()

    render_page_header()

    render_capabilities()

    try:

        reports = load_question_reports()

    except (
        FileNotFoundError,
        pd.errors.EmptyDataError,
        pd.errors.ParserError,
    ):

        logger.exception(
            "Unable to load question reports"
        )

        st.error(
            "Some analytical reports are unavailable. "
            "Please check the reports directory."
        )

        return

    engine = QuestionEngine(
        metrics=metrics,
        customers=customers,
        calendar=calendar,
        reports=reports,
    )

    selected_question = (
        render_suggested_questions()
    )

    st.divider()

    render_conversation_header()

    typed_question = st.chat_input(
        placeholder=(
            "Ask a question about Zippto's "
            "business performance..."
        ),
        max_chars=300,
        key="ask_data_input",
    )

    question = (
        typed_question or selected_question
    )

    if question:

        submit_question(
            engine,
            question,
        )

    render_conversation()

    st.divider()

    st.caption(
        "Answers are generated using predefined "
        "business calculations and rule-based "
        "question matching. Historical results "
        "cover eight post-launch weeks. "
        "Forecasts cover the following four weeks."
    )