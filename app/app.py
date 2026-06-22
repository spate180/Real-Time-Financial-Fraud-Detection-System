import os
import sys
import streamlit as st
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
from datetime import datetime
import logging
from typing import Optional, List, Dict, Any
from colorama import Fore, Style, init
import clickhouse_connect

_APP_DIR = os.path.dirname(os.path.abspath(__file__))
_DEFAULT_LOG_FILE = os.path.join(_APP_DIR, "logs", "app.log")
os.makedirs(os.path.join(_APP_DIR, "logs"), exist_ok=True)

LOG_FILE = os.environ.get("LOG_FILE", _DEFAULT_LOG_FILE)
CLICKHOUSE_HOST = os.environ.get("CLICKHOUSE_HOST", "localhost")
CLICKHOUSE_PORT = int(os.environ.get("CLICKHOUSE_PORT", "8123"))
CLICKHOUSE_USER = os.environ.get("CLICKHOUSE_USER", "default")
CLICKHOUSE_PASSWORD = os.environ.get("CLICKHOUSE_PASSWORD", "123456")
CLICKHOUSE_DATABASE = os.environ.get("CLICKHOUSE_DATABASE", "paysim_db")
VERBOSE = True


class Background_colors:
    RED = "\033[41m"
    GREEN = "\033[42m"
    YELLOW = "\033[43m"
    BLUE = "\033[44m"
    MAGENTA = "\033[45m"
    CYAN = "\033[46m"
    END = "\033[0m"


logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    filename=LOG_FILE, filemode="a"
)
logger = logging.getLogger("paysim_app")


def verbose_output(message: str) -> None:
    if VERBOSE:
        print(f"{message}{Background_colors.END}")


st.set_page_config(page_title="PaySim Fraud Dashboard", layout="wide")

client = clickhouse_connect.get_client(
    host=CLICKHOUSE_HOST, port=CLICKHOUSE_PORT,
    user=CLICKHOUSE_USER, password=CLICKHOUSE_PASSWORD,
    database=CLICKHOUSE_DATABASE
)

st.sidebar.title("PaySim Fraud Dashboard")
menu = st.sidebar.selectbox(
    "Menu",
    ["Overall", "Fraud by time", "Fraud by type", "Top fraudsters"]
)


if menu == "Overall":
    try:
        st.title("Overall")
        df = client.query_df("SELECT * FROM mart_fraud_summary")
        col1, col2, col3, col4 = st.columns(4)
        col1.metric("Total transactions", f"{int(df['total_transactions'][0]):,}")
        col2.metric("Fraud transactions", f"{int(df['total_fraud'][0]):,}")
        col3.metric("Fraud rate", f"{df['fraud_rate_pct'][0]}%")
        col4.metric("Total fraud amount ($)", f"{df['total_fraud_amount'][0]:,.0f}")
        verbose_output(f"{Background_colors.GREEN}Successfully retrieved overview data")
    except Exception as e:
        st.error(f"Error: {e}")
        logger.error(f"Error: {e}")
        verbose_output(f"{Background_colors.RED}Error: {e}")
        st.stop()


elif menu == "Fraud by time":
    st.title("Fraud by time")
    try:
        df = client.query_df("SELECT * FROM mart_fraud_by_step ORDER BY step")
        verbose_output(f"{Background_colors.GREEN}Successfully retrieved fraud by step data")
    except Exception as e:
        st.error(f"Error: {e}")
        logger.error(f"Error: {e}")
        verbose_output(f"{Background_colors.RED}Error: {e}")
        st.stop()

    try:
        st.write("### Table data")
        st.dataframe(df, use_container_width=True)

        st.write("### Fraud trend chart")
        fig, ax = plt.subplots(figsize=(14, 5))
        ax.plot(df['step'], df['fraud_count'], color='crimson', marker='o', markersize=2, label='Fraud transactions')
        ax.fill_between(df['step'], df['fraud_count'], alpha=0.2, color='crimson')
        ax.set_xlabel("Step")
        ax.set_ylabel("Number of fraud transactions")
        ax.set_title("Fraud trend")
        ax.legend()
        st.pyplot(fig)
        verbose_output(f"{Background_colors.GREEN}Successfully displayed fraud by step chart")
    except Exception as e:
        st.error(f"Error: {e}")
        logger.error(f"Error: {e}")
        verbose_output(f"{Background_colors.RED}Error: {e}")
        st.stop()


elif menu == "Fraud by type":
    st.title("Fraud by type")
    try:
        df = client.query_df("SELECT * FROM mart_fraud_by_type")
        verbose_output(f"{Background_colors.GREEN}Successfully retrieved fraud by type data")
    except Exception as e:
        st.error(f"Error: {e}")
        logger.error(f"Error: {e}")
        verbose_output(f"{Background_colors.RED}Error: {e}")
        st.stop()

    try:
        st.write("### Table data")
        st.dataframe(df, use_container_width=True)

        st.write("### Chart")
        col1, col2 = st.columns(2)
        with col1:
            fig, ax = plt.subplots()
            ax.pie(df['fraud_count'], labels=df['transaction_type'],
                   autopct='%1.1f%%', colors=sns.color_palette('Set2'))
            ax.set_title("Fraud rate by type")
            st.pyplot(fig)
        with col2:
            fig, ax = plt.subplots()
            sns.barplot(data=df, x='transaction_type', y='fraud_rate_pct', ax=ax, palette='flare')
            ax.set_title("Fraud rate by type")
            ax.set_ylabel("Fraud rate (%)")
            st.pyplot(fig)
        verbose_output(f"{Background_colors.GREEN}Successfully displayed fraud by type charts")
    except Exception as e:
        st.error(f"Error: {e}")
        logger.error(f"Error: {e}")
        verbose_output(f"{Background_colors.RED}Error: {e}")
        st.stop()


elif menu == "Top fraudsters":
    st.title("The most fraudulent accounts")
    try:
        df = client.query_df("SELECT * FROM mart_top_fraudsters")
        verbose_output(f"{Background_colors.GREEN}Successfully retrieved top fraudsters data")
    except Exception as e:
        st.error(f"Error: {e}")
        logger.error(f"Error: {e}")
        verbose_output(f"{Background_colors.RED}Error: {e}")
        st.stop()

    try:
        st.write("### Table data")
        st.dataframe(df, use_container_width=True)

        st.write("### Chart")
        fig, ax = plt.subplots(figsize=(14, 6))
        sns.barplot(data=df, x='sender_account', y='total_fraud_amount', ax=ax, palette='rocket')
        ax.set_title("Top 20 most fraudulent accounts by total fraud amount")
        ax.set_xticklabels(ax.get_xticklabels(), rotation=45, ha='right')
        for container in ax.containers:
            ax.bar_label(container, fmt='%.0f', padding=3)
        st.pyplot(fig)
        verbose_output(f"{Background_colors.GREEN}Successfully displayed top fraudsters chart")
    except Exception as e:
        st.error(f"Error: {e}")
        logger.error(f"Error: {e}")
        verbose_output(f"{Background_colors.RED}Error: {e}")
        st.stop()
