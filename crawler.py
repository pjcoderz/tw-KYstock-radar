import pandas as pd
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
import urllib3
import os
import io
import time
import yfinance as yf
from datetime import datetime, timedelta, timezone

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

TW_TZ = timezone(timedelta(hours=8))
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
}
HISTORY_COLS = [
    "觸發日期", "Code", "Name", "觸發時股價", "紅燈警示數",
    "追蹤天數", "最新股價", "累計漲跌幅(%)", "波段最高價",
    "波段最低價", "最大潛在跌幅(%)", "預測狀態"
]

def create_session():
    session = requests.Session()
    retry = Retry(
        total=3,
        backoff_factor=2,
        status_forcelist=[429, 500, 502, 503, 504],
        allowed_methods=["GET"]
    )
    adapter = HTTPAdapter(max_retries=retry)
    session.mount("http://", adapter)
    session.mount("https://", adapter)
    session.headers.update(HEADERS)
    return session

SESSION = create_session()

def clean_num(series):
    return pd.to_numeric(series.astype(str).str.replace(",", "", regex=False).str.strip(), errors="coerce")

def load_previous_csv(filepath):
    if os.path.exists(filepath) and os.path.getsize(filepath) > 10:
        try:
            return pd.read_csv(filepath, dtype={"Code": str})
        except Exception:
            pass
    return pd.DataFrame()

def extract_ticker_df(data, ticker):
    """安全拆解 yfinance 單檔或多檔 MultiIndex 回傳格式"""
    if data is None or data.empty:
        return pd.DataFrame()
    if isinstance(data.columns, pd.MultiIndex):
        if ticker in data.columns.get_level_values(0):
            return data[ticker]
        if ticker in data.columns.get_level_values(1):
            return data.xs(ticker, axis=1, level=1)
        return pd.DataFrame()
    return data

def fetch_stock_info(prev_df):
    try:
        res = SESSION.get(
            "https://api.finmindtrade.com/api/v4/data",
            params={"dataset": "TaiwanStockInfo"},
            timeout=30
        )
        res.raise_for_status()
        data = res.json().get("data", [])
        if data:
            info_df = pd.DataFrame(data)
       info_df = info_df[info_df["stock_id"].str.len() == 4].drop_duplicates(subset=["stock_id"])
