import streamlit as st
import pandas as pd
import os

st.set_page_config(page_title="台股防雷篩選與自動回溯雷達", layout="wide")
st.title("🚨 台股防雷篩選與自動回溯驗證系統")
st.markdown("自動串接 **臺灣證券交易所** 與 **集保結算所** 公開數據，即時過濾 **KY架構、大戶持股偏低、股價弱勢區** 標的，並每日自動回溯驗證歷史勝率。")

# --- 訪問計數器邏輯（1,000 起跳，千位數以下即為真實訪問次數） ---
BASE_VISITS = 1000
COUNTER_FILE = "visit_count.txt"


def get_and_increment_visits():
    if "counted_this_session" not in st.session_state:
        st.session_state["counted_this_session"] = True
        real_count = 0
        if os.path.exists(COUNTER_FILE):
            try:
                with open(COUNTER_FILE, "r", encoding="utf-8") as f:
                    real_count = int(f.read().strip() or "0")
            except Exception:
                real_count = 0
        real_count += 1
        try:
            with open(COUNTER_FILE, "w", encoding="utf-8") as f:
                f.write(str(real_count))
        except Exception:
            pass
        return BASE_VISITS + real_count

    real_count = 0
    if os.path.exists(COUNTER_FILE):
        try:
            with open(COUNTER_FILE, "r", encoding="utf-8") as f:
                real_count = int(f.read().strip() or "0")
        except Exception:
            real_count = 0
    return BASE_VISITS + real_count


total_visits = get_and_increment_visits()

tab1, tab2 = st.tabs(["🔍 今日高風險紅燈雷達", "📊 歷史預警勝率回溯成績單"])

with tab1:
    try:
        df = pd.read_csv("screening_result.csv")
        latest_time = df["更新時間"].to_numpy().item(0) if not df.empty else "未知"
        st.info(f"📅 最新資料更新時間：{latest_time}（每個交易日 16:30 自動更新）")

        col1, col2, col3 = st.columns(3)
        with col1:
            min_alerts = st.slider("選擇最低紅燈警示數", min_value=1, max_value=3, value=2)
        with col2:
            only_ky = st.checkbox("僅顯示 -KY 股", value=False)
        with col3:
            search_code = st.text_input("搜尋股票代號或名稱（例如：6415）")

        filtered_df = df[df["紅燈警示數"] >= min_alerts]
        if only_ky:
            filtered_df = filtered_df[filtered_df["紅燈1_KY股"] == True]
        if search_code:
            filtered_df = filtered_df[
                filtered_df["Code"].astype(str).str.contains(search_code) |
                filtered_df["Name"].str.contains(search_code)
            ]

        st.subheader(f"🚩 符合條件標的（共 {len(filtered_df)} 檔）")
        st.dataframe(filtered_df, use_container_width=True, height=550)

        csv_data = filtered_df.to_csv(index=False).encode("utf-8-sig")
        st.download_button("📥 下載篩選清單 (CSV)", data=csv_data, file_name="tw_stock_alerts.csv", mime="text/csv")
    except Exception as e:
        st.warning(f"資料尚未生成或讀取異常，請先完成 GitHub Actions 首次排程執行。（錯誤細節：{e}）")

with tab2:
    st.subheader("📈 篩選模型科學驗證：歷史亮紅燈標的後續表現")
    st.caption("系統首次啟動時自動回測過去 1 年高風險標的表現，並於每個交易日收盤後持續追蹤累計漲跌幅與波段最大跌幅。")

    try:
        hist_df = pd.read_csv("alert_history.csv")
        if len(hist_df) > 0:
            total_tracked = len(hist_df)
            down_count = len(hist_df[hist_df["累計漲跌幅(%)"] < 0])
            win_rate = round((down_count / total_tracked) * 100, 1)
            avg_return = round(hist_df["累計漲跌幅(%)"].mean(), 2)
            worst_squeeze = round(hist_df["累計漲跌幅(%)"].max(), 2)

            m1, m2, m3, m4 = st.columns(4)
            m1.metric("累計追蹤高風險家數", f"{total_tracked} 檔")
            m2.metric("後續下跌勝率 (看空準確率)", f"{win_rate} %")
            m3.metric("被點名後平均漲跌幅", f"{avg_return} %")
            m4.metric("最大逆勢上漲 (極端軋空風險)", f"+{worst_squeeze} %")

            st.divider()
            st.dataframe(hist_df.sort_values(by="累計漲跌幅(%)", ascending=True), use_container_width=True, height=520)
        else:
            st.info("歷史追蹤帳本初始化中，將於下一交易日更新數據。")
    except Exception:
        st.warning("尚未產生 `alert_history.csv` 歷史回溯檔案，請先執行一次 GitHub Actions。")

st.divider()

# --- 頁尾：訪問計數器 + 訪客聯絡按鈕 ---
# 建立純文字 Google 表單後，把下方引號內的網址換成你的表單連結即可
CONTACT_FORM_URL = "https://docs.google.com/forms/"

f_col1, f_col2 = st.columns([3, 1])
with f_col1:
    st.caption(f"👁️ 累計瀏覽人次：**{total_visits:,}** 次")
with f_col2:
    st.link_button("✉️ 聯絡作者 / 回報建議", CONTACT_FORM_URL, use_container_width=True)

st.caption("⚠️ 免責聲明：本網站所有數據皆引自官方公開資訊並由程式自動演算回溯，僅供公司治理與財務風險研究參考，不構成任何個別有價證券之買進、賣出或放空推薦。")
