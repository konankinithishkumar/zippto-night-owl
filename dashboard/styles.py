import streamlit as st


def apply_styles():

    st.markdown(
        """
        <style>

        .stApp {
            background-color: #F5F7FB;
        }

        .block-container {
            padding-top: 2.5rem;
            padding-bottom: 2rem;
            max-width: 1600px;
        }

        [data-testid="stSidebar"] {
            background-color: #FFFFFF;
            border-right: 1px solid #E5E7EB;
        }

        [data-testid="stMetric"] {
            background-color: #FFFFFF;
            border: 1px solid #E5E7EB;
            border-radius: 14px;
            padding: 18px 20px;
            box-shadow: 0 2px 5px rgba(15, 23, 42, 0.035);
        }

        [data-testid="stMetricLabel"] {
            color: #64748B;
            font-size: 14px;
            font-weight: 500;
        }

        [data-testid="stMetricValue"] {
            color: #172033;
            font-size: 30px;
            font-weight: 650;
        }

        h1 {
            color: #172033;
            letter-spacing: -0.8px;
        }

        h2, h3 {
            color: #1E293B;
        }

        .brand {
            color: #4F46E5;
            font-size: 30px;
            font-weight: 800;
            letter-spacing: -1px;
            line-height: 1.2;
        }

        .brand-caption {
            color: #64748B;
            font-size: 11px;
            font-weight: 600;
            letter-spacing: 2px;
            margin-top: 5px;
        }

        .section-label {
            color: #4F46E5;
            font-size: 12px;
            font-weight: 700;
            letter-spacing: 1.5px;
            margin-bottom: 4px;
        }

        .dashboard-title {
            color: #172033;
            font-size: 32px;
            font-weight: 700;
            letter-spacing: -0.8px;
            margin-bottom: 4px;
        }

        .dashboard-subtitle {
            color: #64748B;
            font-size: 14px;
            margin-bottom: 24px;
        }

        .insight-box {
            background-color: #EEF2FF;
            border-left: 4px solid #4F46E5;
            padding: 16px 20px;
            border-radius: 8px;
            color: #312E81;
            font-size: 15px;
            line-height: 1.6;
            margin-top: 12px;
            margin-bottom: 12px;
        }

        .footer-text {
            color: #64748B;
            font-size: 12px;
            margin-top: 24px;
        }

        </style>
        """,
        unsafe_allow_html=True
    )