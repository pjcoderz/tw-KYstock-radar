import pandas as pd
import requests
import urllib3
import os
import yfinance as yf
from datetime import datetime, timedelta

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
}

def run_all():
    today_str = datetime.now().strftime("%Y-%m-%d")
    print("開始抓取證交所每日收盤行情...")
    
    # 1. 抓取證交所當日全市場收盤行情
    twse_url = "https://twse.com.tw"
    res_twse = requests.get(twse_url, headers=HEADERS, verify=False, timeout=30)
    twse_df = pd.DataFrame(res_twse.json())
    twse_df["Code"] = twse_df["Code"].astype(str).str.strip()
    twse_df["收盤價"] = pd.to_numeric(twse_df["ClosingPrice"], errors="coerce")
    twse_df["成交張數"] = (pd.to_numeric(twse_df["TradeVolume"], errors="coerce") / 1000).round(0)
    latest_price_map = dict(zip(twse_df["Code"], twse_df["收盤價"]))
    
    # 2. 抓取證交所董監事持股與質押比例（加入防呆避免欄位名稱變動）
    print("開始抓取董監質押比例...")
    pledge_url = "https://twse.com.tw"
    try:
        res_pledge = requests.get(pledge_url, headers=HEADERS, verify=False, timeout=30)
        pledge_df = pd.DataFrame(res_pledge.json())
        code_col = [c for c in pledge_df.columns if "代號" in c][0]
        ratio_col = [c for c in pledge_df.columns if "設質" in c and "比率" in c][0]
        pledge_df["Code"] = pledge_df[code_col].astype(str).str.strip()
        pledge_df["董監質押比(%)"] = pd.to_numeric(pledge_df[ratio_col], errors="coerce").fillna(0)
        pledge_sub = pledge_df[["Code", "董監質押比(%)"]].drop_duplicates(subset=["Code"])
    except Exception as e:
        print(f"質押資料略過: {e}")
        pledge_sub = pd.DataFrame(columns=["Code", "董監質押比(%)"])
        
    # 3. 抓取集保中心最新千張大戶持股比
    print("開始抓取集保大戶股權分散表...")
    try:
        tdcc_url = "https://tdcc.com.tw"
        tdcc_df = pd.read_csv(tdcc_url)
        level_col = [c for c in tdcc_df.columns if "分級" in c][0]
        id_col = [c for c in tdcc_df.columns if "代號" in c][0]
        pct_col = [c for c in tdcc_df.columns if "比例" in c][0]
        
        big_holders = tdcc_df[tdcc_df[level_col] == 15][[id_col, pct_col]].copy()
        big_holders.columns = ["Code", "千張大戶持股比(%)"]
        big_holders["Code"] = big_holders["Code"].astype(str).str.strip()
        big_holders["千張大戶持股比(%)"] = pd.to_numeric(big_holders["千張大戶持股比(%)"], errors="coerce")
    except Exception as e:
        print(f"集保資料略過: {e}")
        big_holders = pd.DataFrame(columns=["Code", "千張大戶持股比(%)"])

    # 4. 整併全市場資料並計算三道紅燈
    df = pd.merge(twse_df, big_holders, on="Code", how="left")
    df = pd.merge(df, pledge_sub, on="Code", how="left")
    df["董監質押比(%)"] = df["董監質押比(%)"].fillna(0)
    
    df["紅燈1_KY股"] = df["Name"].str.contains("-KY", na=False)
    df["紅燈2_大戶持股偏低(<25%)"] = df["千張大戶持股比(%)"] < 25.0
    df["紅燈3_高質押(>50%)"] = df["董監質押比(%)"] > 50.0
    df["紅燈警示數"] = (
        df["紅燈1_KY股"].astype(int) + 
        df["紅燈2_大戶持股偏低(<25%)"].astype(int) + 
        df["紅燈3_高質押(>50%)"].astype(int)
    )
    df["更新時間"] = datetime.now().strftime("%Y-%m-%d %H:%M")
    
    output_cols = [
        "Code", "Name", "收盤價", "成交張數", "千張大戶持股比(%)", 
        "董監質押比(%)", "紅燈1_KY股", "紅燈2_大戶持股偏低(<25%)", 
        "紅燈3_高質押(>50%)", "紅燈警示數", "更新時間"
    ]
    result_df = df[output_cols].sort_values(by=["紅燈警示數", "成交張數"], ascending=[False, False])
    result_df.to_csv("screening_result.csv", index=False, encoding="utf-8-sig")
    print("今日篩選清單儲存成功！")
    
    # 5. 自動回溯評估模組
    history_file = "alert_history.csv"
    high_risk_df = result_df[result_df["紅燈警示數"] >= 2].copy()
    
    if not os.path.exists(history_file):
        print("首次啟動，正在回抓過去一年歷史股價進行回測...")
        records = []
        one_year_ago = (datetime.now() - timedelta(days=365)).strftime("%Y-%m-%d")
        
        for _, row in high_risk_df.head(30).iterrows():
            code = str(row["Code"])
            ticker = f"{code}.TW"
            try:
                hist = yf.download(ticker, start=one_year_ago, progress=False)
                if len(hist) > 20:
                    close_series = hist["Close"].squeeze()
                    high_series = hist["High"].squeeze()
                    low_series = hist["Low"].squeeze()
                    
                    entry_price = round(float(close_series.iloc[0]), 2)
                    curr_price = round(float(close_series.iloc[-1]), 2)
                    high_p = round(float(high_series.max()), 2)
                    low_p = round(float(low_series.min()), 2)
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
                print(f"{code} 回測略過: {e}")
                continue
        hist_df = pd.DataFrame(records)
    else:
        hist_df = pd.read_csv(history_file, dtype={"Code": str})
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
    print("所有篩選與回溯計算完成！")

if __name__ == "__main__":
    run_all()
