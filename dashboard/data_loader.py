from pathlib import Path

import pandas as pd
import streamlit as st


base_dir = Path(__file__).resolve().parent.parent

dashboard_dir = base_dir / "dashboard_data"
reports_dir = base_dir / "reports"


@st.cache_data(show_spinner=False)
def load_dashboard_data():

    metrics = pd.read_parquet(
        dashboard_dir / "dashboard_metrics.parquet"
    )

    customers = pd.read_parquet(
        dashboard_dir / "dashboard_customers.parquet"
    )

    calendar = pd.read_parquet(
        dashboard_dir / "dashboard_store_nights.parquet"
    )

    return metrics, customers, calendar


@st.cache_data(show_spinner=False)
def load_report(filename):

    file_path = reports_dir / filename

    if not file_path.exists():
        raise FileNotFoundError(
            f"Report not found: {filename}"
        )

    return pd.read_csv(file_path)