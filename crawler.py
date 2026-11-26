import pandas as pd
import requests
import os
import yfinance as yf
from datetime import datetime, timedelta

API_URL = "https://api.finmindtrade.com/api/v4/data"

def fetch_finmind(params):
    """安全呼叫 FinMind API，避免網路或格式錯誤直接崩潰"""
    try:
        res = requests.get(API_URL, params=params, timeout=30)
        res.raise_for_status()
        data = res.json()
        return data.get("data", [])
    except Exception as e:
        print(f"FinMind 抓取異常 ({params.get('dataset')}): {e}")
        return []

def run_all():
    today_str = datetime.now().strftime("%Y-%m-%d")
    print("1. 透過 FinMind 全球節點抓取台股全市場基本資料...")
    
    # 1. 取得全市場股票清單（自動篩出上市櫃股票與 -KY 股）
    info_data = fetch_finmind({"dataset": "TaiwanStockInfo"})
    if not info_data:
        raise RuntimeError("無法取得 TaiwanStockInfo，請稍後再試。")
        
    info_df = pd.DataFrame(info_data)
    info_df = info_df[info_df["stock_id"].str.len() == 4].drop_duplicates(subset=["stock_id"])
    info_df = info_df[["stock_id", "stock_name", "industry_category", "type"]].copy()
    info_df.columns = ["Code", "Name", "產業別", "市場別"]
    
    # 2. 抓取最近一個交易日的全市場收盤價與成交量
    print("2. 抓取最新交易日全市場收盤行情...")
    price_df = pd.DataFrame()
    for i in range(0, 7):
        check_date = (datetime.now() - timedelta(days=i)).strftime("%Y-%m-%d")
        p_data = fetch_finmind({
            "dataset": "TaiwanStockPrice",
            "start_date": check_date,
            "end_date": check_date
        })
        if len(p_data) > 500:
            price_df = pd.DataFrame(p_data)
            print(f"成功取得 {check_date} 收盤行情，共 {len(price_df)} 檔")
            break
            
    if price_df.empty:
        raise RuntimeError("過去 7 天皆無法取得全市場收盤行情。")
        
    price_sub = price_df[["stock_id", "close", "Trading_Volume"]].copy()
    price_sub.columns = ["Code", "收盤價", "成交股數"]
    price_sub["成交張數"] = (pd.to_numeric(price_sub["成交股數"], errors="coerce") / 1000).round(0)
    latest_price_map = dict(zip(price_sub["Code"].astype(str), pd.to_numeric(price_sub["收盤價"], errors="coerce")))
    
    # 3. 抓取最新一週集保千張大戶持股比例
    print("3. 抓取集保大戶持股分級數據...")
    tdcc_df = pd.DataFrame()
    for i in range(0, 14):
        check_date = (datetime.now() - timedelta(days=i)).strftime("%Y-%m-%d")
        t_data = fetch_finmind({
            "dataset": "TaiwanStockHoldingSharesPer",
            "start_date": check_date,
            "end_date": check_date
        })
        if len(t_data) > 1000:
            raw_tdcc = pd.DataFrame(t_data)
            big_h = raw_tdcc[raw_tdcc["HoldingSharesLevel"].str.contains("1,000,001", na=False)].copy()
            if not big_h.empty:
                tdcc_df = big_h[["stock_id", "percent"]].copy()
                tdcc_df.columns = ["Code", "千張大戶持股比(%)"]
                print(f"成功取得 {check_date} 集保大戶資料")
                break

    # 4. 整併計算紅燈警示
    df = pd.merge(info_df, price_sub[["Code", "收盤價", "成交張數"]], on="Code", how="inner")
    if not tdcc_df.empty:
        df = pd.merge(df, tdcc_df, on="Code", how="left")
    else:
        print("提醒：本次未取得集保大戶資料，將暫以空值顯示。")
        df["千張大戶持股比(%)"] = None
        
    df["收盤價"] = pd.to_numeric(df["收盤價"], errors="coerce")
    df["千張大戶持股比(%)"] = pd.to_numeric(df["千張大戶持股比(%)"], errors="coerce")
    
    df["紅燈1_KY股"] = df["Name"].str.contains("-KY", na=False)
    df["紅燈2_大戶持股偏低(<25%)"] = df["千張大戶持股比(%)"] < 25.0
    df["紅燈3_股價低於50元弱勢區"] = df["收盤價"] < 50.0
    df["紅燈警示數"] = (
        df["紅燈1_KY股"].astype(int) + 
        df["紅燈2_大戶持股偏低(<25%)"].astype(int) + 
        df["紅燈3_股價低於50元弱勢區"].astype(int)
    )
    df["更新時間"] = datetime.now().strftime("%Y-%m-%d %H:%M")
    
    output_cols = [
        "Code", "Name", "市場別", "產業別", "收盤價", "成交張數", 
        "千張大戶持股比(%)", "紅燈1_KY股", "紅燈2_大戶持股偏低(<25%)", 
        "紅燈3_股價低於50元弱勢區", "紅燈警示數", "更新時間"
    ]
    result_df = df[output_cols].sort_values(by=["紅燈警示數", "成交張數"], ascending=[False, False])
    result_df.to_csv("screening_result.csv", index=False, encoding="utf-8-sig")
    print("今日全市場篩選清單儲存成功！")
    
    # ==========================================
    # 5. 自動回溯評估模組（含首次啟動一年期歷史回測）
    # ==========================================
    history_file = "alert_history.csv"
    high_risk_df = result_df[result_df["紅燈1_KY股"] == True].copy()
    
    if not os.path.exists(history_file):
        print("4. 首次啟動，正在回抓過去一年 KY 股歷史股價進行回測...")
        records = []
        one_year_ago = (datetime.now() - timedelta(days=365)).strftime("%Y-%m-%d")
        
        for _, row in high_risk_df.head(35).iterrows():
            code = str(row["Code"])
            suffix = ".TWO" if row["市場別"] == "tpex" else ".TW"
            ticker = f"{code}{suffix}"
            try:
                hist = yf.download(ticker, start=one_year_ago, progress=False)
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
