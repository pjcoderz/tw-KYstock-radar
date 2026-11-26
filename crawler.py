import pandas as pd
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
import urllib3
import os
import io
import time
import smtplib
from email.mime.text import MIMEText
from email.header import Header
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
    return pd.to_numeric(
        series.astype(str).str.replace(",", "", regex=False).str.strip(),
        errors="coerce"
    )


def load_previous_csv(filepath):
    if os.path.exists(filepath) and os.path.getsize(filepath) > 10:
        try:
            return pd.read_csv(filepath, dtype={"Code": str})
        except Exception:
            pass
    return pd.DataFrame()


def extract_ticker_df(data, ticker):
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
            info_df["stock_id"] = info_df["stock_id"].astype(str).str.strip()
            info_df = info_df[info_df["stock_id"].str.len() == 4]
            info_df = info_df.drop_duplicates(subset=["stock_id"])
            info_df = info_df[["stock_id", "stock_name", "industry_category", "type"]].copy()
            info_df.columns = ["Code", "Name", "產業別", "市場別"]
            print(f"[清單] FinMind 成功取得 {len(info_df)} 檔股票基本資料")
            return info_df
    except Exception as e:
        print(f"[清單] FinMind 異常: {e}")

    if not prev_df.empty and all(c in prev_df.columns for c in ["Code", "Name", "產業別", "市場別"]):
        print("[清單] 啟動備援：沿用前次儲存的股票清單")
        return prev_df[["Code", "Name", "產業別", "市場別"]].drop_duplicates(subset=["Code"]).copy()

    raise RuntimeError("無法取得股票基本清單（主力與備援皆失敗）")


def fetch_yfinance_prices_batch(info_subset, chunk_size=100):
    print(f"[備援] 啟動 Yahoo Finance 分批抓取 {len(info_subset)} 檔行情...")
    ticker_to_code = {}
    tickers = []
    for _, row in info_subset.iterrows():
        code = str(row["Code"])
        suffix = ".TWO" if row["市場別"] == "tpex" else ".TW"
        t = f"{code}{suffix}"
        tickers.append(t)
        ticker_to_code[t] = code

    records = []
    for i in range(0, len(tickers), chunk_size):
        chunk = tickers[i:i + chunk_size]
        try:
            data = yf.download(chunk, period="5d", group_by="ticker", progress=False, threads=True)
            for t in chunk:
                try:
                    sub = extract_ticker_df(data, t)
                    if not sub.empty and "Close" in sub.columns:
                        sub = sub.dropna(subset=["Close"])
                        if not sub.empty:
                            close_p = float(sub["Close"].iloc[-1])
                            vol = float(sub["Volume"].iloc[-1]) if "Volume" in sub.columns else 0.0
                            records.append({
                                "Code": ticker_to_code[t],
                                "收盤價": round(close_p, 2),
                                "成交張數": round(vol / 1000, 0)
                            })
                except Exception:
                    continue
        except Exception as e:
            print(f"[備援] 批次 {i}~{i + chunk_size} 異常: {e}")
        time.sleep(1.5)

    return pd.DataFrame(records)


def fetch_all_market_prices(info_df):
    frames = []
    twse_ok = False
    tpex_ok = False

    try:
        res = SESSION.get(
            "https://openapi.twse.com.tw/v1/exchangeReport/STOCK_DAY_ALL",
            verify=False,
            timeout=30
        )
        if res.status_code == 200:
            twse_df = pd.DataFrame(res.json())
            if not twse_df.empty and "Code" in twse_df.columns:
                sub = twse_df[["Code", "ClosingPrice", "TradeVolume"]].copy()
                sub.columns = ["Code", "收盤價", "成交股數"]
                sub["Code"] = sub["Code"].astype(str).str.strip()
                sub["收盤價"] = clean_num(sub["收盤價"])
                sub["成交張數"] = (clean_num(sub["成交股數"]) / 1000).round(0)
                frames.append(sub[["Code", "收盤價", "成交張數"]])
                twse_ok = True
                print(f"[股價] 上市 OpenAPI 成功：{len(sub)} 檔")
    except Exception as e:
        print(f"[股價] 上市 OpenAPI 異常: {e}")

    try:
        res = SESSION.get(
            "https://www.tpex.org.tw/openapi/v1/tpex_mainboard_quotes",
            verify=False,
            timeout=30
        )
        if res.status_code == 200:
            tpex_df = pd.DataFrame(res.json())
            if not tpex_df.empty and "SecuritiesCompanyCode" in tpex_df.columns:
                sub = tpex_df[["SecuritiesCompanyCode", "Close", "TradingShares"]].copy()
                sub.columns = ["Code", "收盤價", "成交股數"]
                sub["Code"] = sub["Code"].astype(str).str.strip()
                sub["收盤價"] = clean_num(sub["收盤價"])
                sub["成交張數"] = (clean_num(sub["成交股數"]) / 1000).round(0)
                frames.append(sub[["Code", "收盤價", "成交張數"]])
                tpex_ok = True
                print(f"[股價] 上櫃 OpenAPI 成功：{len(sub)} 檔")
    except Exception as e:
        print(f"[股價] 上櫃 OpenAPI 異常: {e}")

    if not twse_ok:
        twse_info = info_df[info_df["市場別"] == "twse"]
        if not twse_info.empty:
            frames.append(fetch_yfinance_prices_batch(twse_info))
    if not tpex_ok:
        tpex_info = info_df[info_df["市場別"] == "tpex"]
        if not tpex_info.empty:
            frames.append(fetch_yfinance_prices_batch(tpex_info))

    valid_frames = [f for f in frames if not f.empty]
    if not valid_frames:
        raise RuntimeError("所有股價資料來源皆失敗")

    price_sub = pd.concat(valid_frames, ignore_index=True)
    return price_sub.dropna(subset=["收盤價"]).drop_duplicates(subset=["Code"])


def fetch_tdcc_big_holders(info_df, prev_df, now_tw):
    try:
        res = SESSION.get(
            "https://opendata.tdcc.com.tw/getOD.ashx?id=1-5",
            verify=False,
            timeout=30
        )
        if res.status_code == 200 and len(res.content) > 1000:
            raw = pd.read_csv(io.BytesIO(res.content), encoding="utf-8-sig", dtype=str)
            raw.columns = [c.strip() for c in raw.columns]
            code_col, level_col, pct_col = raw.columns[1], raw.columns[2], raw.columns[5]
            big_h = raw[raw[level_col].str.strip() == "15"].copy()
            if not big_h.empty:
                tdcc_df = big_h[[code_col, pct_col]].copy()
                tdcc_df.columns = ["Code", "千張大戶持股比(%)"]
                tdcc_df["Code"] = tdcc_df["Code"].str.strip()
                tdcc_df["千張大戶持股比(%)"] = clean_num(tdcc_df["千張大戶持股比(%)"])
                print(f"[集保] OpenData 成功取得千張大戶資料：{len(tdcc_df)} 檔")
                return tdcc_df.drop_duplicates(subset=["Code"])
    except Exception as e:
        print(f"[集保] OpenData 連線異常: {e}")

    print("[集保] 啟動 FinMind 備援，補抓所有 -KY 股千張大戶資料...")
    ky_codes = info_df[info_df["Name"].str.contains("-KY", na=False)]["Code"].tolist()
    start_date = (now_tw - timedelta(days=21)).strftime("%Y-%m-%d")
    records = []
    for code in ky_codes:
        try:
            r = SESSION.get(
                "https://api.finmindtrade.com/api/v4/data",
                params={
                    "dataset": "TaiwanStockHoldingSharesPer",
                    "data_id": code,
                    "start_date": start_date
                },
                timeout=15
            )
            if r.status_code == 200:
                rows = r.json().get("data", [])
                big_rows = [
                    x for x in rows
                    if "1,000,001" in str(x.get("HoldingSharesLevel", ""))
                ]
                if big_rows:
                    latest = sorted(big_rows, key=lambda x: x.get("date", ""))[-1]
                    records.append({
                        "Code": str(code),
                        "千張大戶持股比(%)": float(latest["percent"])
                    })
        except Exception:
            continue
        time.sleep(0.2)

    if records:
        print(f"[集保] FinMind 備援成功取得 {len(records)} 檔 KY 股大戶資料")
        return pd.DataFrame(records).drop_duplicates(subset=["Code"])

    if not prev_df.empty and "千張大戶持股比(%)" in prev_df.columns:
        valid_prev = prev_df.dropna(subset=["千張大戶持股比(%)"])
        if not valid_prev.empty:
            print("[集保] 啟動防洗白機制：保留前次儲存的集保大戶數據")
            backup = valid_prev[["Code", "千張大戶持股比(%)"]].copy()
            backup["千張大戶持股比(%)"] = clean_num(backup["千張大戶持股比(%)"])
            return backup.drop_duplicates(subset=["Code"])

    print("[集保] 暫無可用資料，本次以空值顯示")
    return pd.DataFrame()


def send_alert_email(result_df, prev_df, today_str):
    sender = os.environ.get("ALERT_EMAIL_SENDER", "").strip()
    password = os.environ.get("ALERT_EMAIL_PASSWORD", "").strip()
    receiver = os.environ.get("ALERT_EMAIL_RECEIVER", "").strip()

    if not sender or not password or not receiver:
        print("[通知] 尚未設定 Email Secrets，略過自動寄信。")
        return

    red3_df = result_df[result_df["紅燈警示數"] == 3].copy()
    if red3_df.empty:
        print("[通知] 今日無 3 紅燈標的，不需寄信。")
        return

    prev_red3_codes = set()
    if not prev_df.empty and "紅燈警示數" in prev_df.columns:
        prev_red3_codes = set(prev_df[prev_df["紅燈警示數"] == 3]["Code"].astype(str))

    new_codes = set(red3_df["Code"].astype(str)) - prev_red3_codes
    new_tag = f"（含 {len(new_codes)} 檔今日新進榜！）" if new_codes else "（名單無新增）"

    lines = [
        f"【台股 KY 防雷雷達】{today_str} 達標示警通知",
        f"今日符合 3 項紅燈警示條件共 {len(red3_df)} 檔 {new_tag}：",
        "-" * 45
    ]
    for _, r in red3_df.iterrows():
        code = str(r["Code"])
        is_new = "🆕 " if code in new_codes else "・ "
        holder_pct = f"{r['千張大戶持股比(%)']}%" if pd.notna(r["千張大戶持股比(%)"]) else "N/A"
        lines.append(
            f"{is_new}{code} {r['Name']} | 收盤: {r['收盤價']} 元 | 千張大戶: {holder_pct} | 成交: {int(r['成交張數'])} 張"
        )
    lines.append("-" * 45)
    lines.append("本通知由 GitHub Actions 自動排程發送，僅供數據篩選參考。")

    subject = f"[台股防雷示警] {today_str} 共 {len(red3_df)} 檔達 3 紅燈標準 {new_tag}"
    msg = MIMEText("\n".join(lines), "plain", "utf-8")
    msg["Subject"] = Header(subject, "utf-8")
    msg["From"] = sender
    msg["To"] = receiver

    try:
        with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=30) as server:
            server.login(sender, password)
            server.sendmail(sender, [receiver], msg.as_string())
        print(f"[通知] 示警信件已成功寄出至 {receiver}")
    except Exception as e:
        print(f"[通知] 寄信失敗（不影響資料存檔）: {e}")


def run_all():
    now_tw = datetime.now(TW_TZ)
    today_str = now_tw.strftime("%Y-%m-%d")
    prev_screening = load_previous_csv("screening_result.csv")

    info_df = fetch_stock_info(prev_screening)
    price_sub = fetch_all_market_prices(info_df)
    tdcc_df = fetch_tdcc_big_holders(info_df, prev_screening, now_tw)

    latest_price_map = dict(zip(price_sub["Code"], price_sub["收盤價"]))

    df = pd.merge(info_df, price_sub[["Code", "收盤價", "成交張數"]], on="Code", how="inner")
    if not tdcc_df.empty:
        df = pd.merge(df, tdcc_df, on="Code", how="left")
    else:
        df["千張大戶持股比(%)"] = None

    df["紅燈1_KY股"] = df["Name"].str.contains("-KY", na=False)
    df["紅燈2_大戶持股偏低(<25%)"] = df["千張大戶持股比(%)"] < 25.0
    df["紅燈3_股價低於50元弱勢區"] = df["收盤價"] < 50.0
    df["紅燈警示數"] = (
        df["紅燈1_KY股"].astype(int) +
        df["紅燈2_大戶持股偏低(<25%)"].astype(int) +
        df["紅燈3_股價低於50元弱勢區"].astype(int)
    )
    df["更新時間"] = now_tw.strftime("%Y-%m-%d %H:%M")

    output_cols = [
        "Code", "Name", "市場別", "產業別", "收盤價", "成交張數",
        "千張大戶持股比(%)", "紅燈1_KY股", "紅燈2_大戶持股偏低(<25%)",
        "紅燈3_股價低於50元弱勢區", "紅燈警示數", "更新時間"
    ]
    result_df = df[output_cols].sort_values(by=["紅燈警示數", "成交張數"], ascending=[False, False])
    result_df.to_csv("screening_result.csv", index=False, encoding="utf-8-sig")
    print(f"[完成] 今日全市場篩選清單儲存成功！共 {len(result_df)} 檔")

    history_file = "alert_history.csv"
    high_risk_df = result_df[result_df["紅燈1_KY股"] == True].copy()
    hist_df = load_previous_csv(history_file)

    if hist_df.empty:
        print("[回測] 首次啟動，正在分批抓取過去一年 KY 股歷史股價...")
        records = []
        one_year_ago = (now_tw - timedelta(days=365)).strftime("%Y-%m-%d")
        target_df = high_risk_df.head(35).copy()

        ticker_map = {}
        tickers = []
        for _, row in target_df.iterrows():
            code = str(row["Code"])
            suffix = ".TWO" if row["市場別"] == "tpex" else ".TW"
            t = f"{code}{suffix}"
            tickers.append(t)
            ticker_map[t] = row

        for i in range(0, len(tickers), 20):
            chunk = tickers[i:i + 20]
            try:
                hist_all = yf.download(chunk, start=one_year_ago, group_by="ticker", progress=False, threads=True)
                for t in chunk:
                    row = ticker_map[t]
                    code = str(row["Code"])
                    try:
                        hist = extract_ticker_df(hist_all, t)
                        if not hist.empty and "Close" in hist.columns:
                            hist = hist.dropna(subset=["Close"])
                            if len(hist) > 20:
                                close_vals = hist["Close"].to_numpy().flatten()
                                high_vals = hist["High"].to_numpy().flatten()
                                low_vals = hist["Low"].to_numpy().flatten()

                                entry_price = round(float(close_vals.item(0)), 2)
                                curr_price = round(float(close_vals.item(-1)), 2)
                                high_p = round(float(high_vals.max()), 2)
                                low_p = round(float(low_vals.min()), 2)
                                pct_change = round(((curr_price - entry_price) / entry_price) * 100, 2)
                                max_drop = round(((low_p - entry_price) / entry_price) * 100, 2)

                                status = (
                                    "✅ 預警成功 (跌幅逾10%)" if pct_change <= -10 else
                                    ("❌ 預警失準 (逆勢大漲)" if pct_change >= 15 else
                                    ("📉 偏弱下跌中" if pct_change < 0 else "⏳ 盤整觀察中"))
                                )
                                records.append({
                                    "觸發日期": one_year_ago, "Code": code, "Name": row["Name"],
                                    "觸發時股價": entry_price, "紅燈警示數": row["紅燈警示數"],
                                    "追蹤天數": 365, "最新股價": curr_price, "累計漲跌幅(%)": pct_change,
                                    "波段最高價": high_p, "波段最低價": low_p, "最大潛在跌幅(%)": max_drop, "預測狀態": status
                                })
                    except Exception as e:
                        print(f"[回測] {code} 略過: {e}")
            except Exception as e:
                print(f"[回測] 批次下載異常: {e}")
            time.sleep(2)
        hist_df = pd.DataFrame(records, columns=HISTORY_COLS)
    else:
        for _, row in high_risk_df.iterrows():
            code = str(row["Code"])
            price = row["收盤價"]
            if pd.isna(price) or price <= 0:
                continue
            if code not in hist_df["Code"].values:
                new_row = {
                    "觸發日期": today_str, "Code": code, "Name": row["Name"],
                    "觸發時股價": price, "紅燈警示數": row["紅燈警示數"],
                    "追蹤天數": 0, "最新股價": price, "累計漲跌幅(%)": 0.0,
                    "波段最高價": price, "波段最低價": price, "最大潛在跌幅(%)": 0.0, "預測狀態": "⏳ 觀察中"
                }
                hist_df = pd.concat([hist_df, pd.DataFrame([new_row])], ignore_index=True)

        for idx, row in hist_df.iterrows():
            code = str(row["Code"])
            if code in latest_price_map and not pd.isna(latest_price_map[code]):
                curr_price = latest_price_map[code]
                entry_price = float(row["觸發時股價"])
                days_passed = (datetime.strptime(today_str, "%Y-%m-%d") - datetime.strptime(str(row["觸發日期"]), "%Y-%m-%d")).days
                pct_change = round(((curr_price - entry_price) / entry_price) * 100, 2)
                high_p = max(float(row["波段最高價"]), curr_price)
                low_p = min(float(row["波段最低價"]), curr_price)
                max_drop = round(((low_p - entry_price) / entry_price) * 100, 2)
                status = (
                    "✅ 預警成功 (跌幅逾10%)" if pct_change <= -10 else
                    ("❌ 預警失準 (逆勢大漲)" if pct_change >= 15 else
                    ("📉 偏弱下跌中" if pct_change < 0 else "⏳ 盤整觀察中"))
                )

                hist_df.at[idx, "追蹤天數"] = days_passed
                hist_df.at[idx, "最新股價"] = curr_price
                hist_df.at[idx, "累計漲跌幅(%)"] = pct_change
                hist_df.at[idx, "波段最高價"] = high_p
                hist_df.at[idx, "波段最低價"] = low_p
                hist_df.at[idx, "最大潛在跌幅(%)"] = max_drop
                hist_df.at[idx, "預測狀態"] = status

    hist_df.to_csv(history_file, index=False, encoding="utf-8-sig")
    print("[完成] 所有篩選與回溯計算完成！")

    send_alert_email(result_df, prev_screening, today_str)


if __name__ == "__main__":
    run_all()
