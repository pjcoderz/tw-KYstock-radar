import streamlit as st
import pandas as pd
import os

st.set_page_config(
    page_title="台股防雷篩選與自動回溯雷達",
    page_icon="🚨",
    layout="wide",
    initial_sidebar_state="collapsed"
)

# --- 訪問計數器邏輯（1,000 起跳，千位數以下即為真實訪問次數） ---
BASE_VISITS = 1000
COUNTER_FILE = "visit_count.txt"
CONTACT_FORM_URL = "https://forms.gle/cPhF8jTsEaycnrGdA"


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

# --- 側邊欄：外觀與閱讀個人化設定 ---
with st.sidebar:
    st.markdown("## 🎨 外觀與閱讀設定")
    st.caption("可隨時調整配色與字級，手機瀏覽更順眼")

    theme_choice = st.selectbox(
        "選擇介面主題色系",
        ["🌌 霓虹暗夜 (Fintech Dark)", "☀️ 極簡白晝 (Clean Light)", "⚡ 賽博琥珀 (Cyber Amber)"],
        index=0
    )

    font_choice = st.radio(
        "字體大小",
        ["標準 (16px)", "舒適 (18px)", "大字 (20px)"],
        index=0,
        horizontal=True
    )

    view_mode = st.radio(
        "清單顯示模式",
        ["自動混合 (推薦)", "📱 精緻卡片 (適合手機)", "📊 完整數據表 (適合電腦)"],
        index=0
    )

    st.divider()
    st.caption(f"👁️ 累計瀏覽人次：**{total_visits:,}** 次")
    st.link_button("✉️ 聯絡作者 / 回報建議", CONTACT_FORM_URL, use_container_width=True)

# --- 主題色票與字級變數 ---
THEMES = {
    "🌌 霓虹暗夜 (Fintech Dark)": {
        "bg": "#0B0F19",
        "card_bg": "rgba(23, 31, 50, 0.78)",
        "border": "rgba(99, 102, 241, 0.28)",
        "text": "#F1F5F9",
        "subtext": "#94A3B8",
        "accent": "#6366F1",
        "accent_grad": "linear-gradient(135deg, #1E1B4B 0%, #312E81 45%, #0F172A 100%)",
        "badge_bg": "rgba(239, 68, 68, 0.16)",
        "badge_text": "#FCA5A5",
    },
    "☀️ 極簡白晝 (Clean Light)": {
        "bg": "#F8FAFC",
        "card_bg": "rgba(255, 255, 255, 0.92)",
        "border": "rgba(148, 163, 184, 0.35)",
        "text": "#0F172A",
        "subtext": "#475569",
        "accent": "#2563EB",
        "accent_grad": "linear-gradient(135deg, #EFF6FF 0%, #DBEAFE 50%, #F1F5F9 100%)",
        "badge_bg": "rgba(220, 38, 38, 0.10)",
        "badge_text": "#B91C1C",
    },
    "⚡ 賽博琥珀 (Cyber Amber)": {
        "bg": "#12100E",
        "card_bg": "rgba(32, 27, 22, 0.82)",
        "border": "rgba(245, 158, 11, 0.32)",
        "text": "#FEF3C7",
        "subtext": "#D6D3D1",
        "accent": "#F59E0B",
        "accent_grad": "linear-gradient(135deg, #291D0E 0%, #451A03 45%, #18181B 100%)",
        "badge_bg": "rgba(245, 158, 11, 0.18)",
        "badge_text": "#FCD34D",
    }
}

FONT_SIZES = {
    "標準 (16px)": "16px",
    "舒適 (18px)": "18px",
    "大字 (20px)": "20px",
}

t = THEMES[theme_choice]
base_font = FONT_SIZES[font_choice]

# --- 注入響應式 (RWD) 與潮流 UI 樣式 ---
st.markdown(
    f"""
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;600;700;800&family=Noto+Sans+TC:wght@400;500;700&display=swap');

    html, body, [class*="css"] {{
        font-family: 'Inter', 'Noto Sans TC', sans-serif;
        font-size: {base_font};
        color: {t["text"]};
    }}

    .stApp {{
        background-color: {t["bg"]};
        color: {t["text"]};
    }}

    /* 頂部漸層視覺主看板 */
    .hero-banner {{
        background: {t["accent_grad"]};
        border: 1px solid {t["border"]};
        border-radius: 18px;
        padding: 1.6rem 1.8rem;
        margin-bottom: 1.2rem;
        box-shadow: 0 10px 30px -10px rgba(0, 0, 0, 0.35);
    }}
    .hero-tag {{
        display: inline-block;
        background: {t["badge_bg"]};
        color: {t["badge_text"]};
        border: 1px solid {t["border"]};
        padding: 0.2rem 0.7rem;
        border-radius: 999px;
        font-size: 0.8em;
        font-weight: 700;
        letter-spacing: 0.04em;
        margin-bottom: 0.6rem;
    }}
    .hero-title {{
        font-size: 1.85em;
        font-weight: 800;
        margin: 0 0 0.4rem 0;
        line-height: 1.25;
        color: {t["text"]};
    }}
    .hero-sub {{
        font-size: 0.95em;
        color: {t["subtext"]};
        margin: 0;
        line-height: 1.55;
    }}

    /* 玻璃擬態數據摘要卡 */
    .kpi-grid {{
        display: grid;
        grid-template-columns: repeat(4, 1fr);
        gap: 0.85rem;
        margin-bottom: 1.1rem;
    }}
    .kpi-card {{
        background: {t["card_bg"]};
        border: 1px solid {t["border"]};
        border-radius: 14px;
        padding: 1rem 1.1rem;
        backdrop-filter: blur(10px);
    }}
    .kpi-label {{
        font-size: 0.82em;
        color: {t["subtext"]};
        margin-bottom: 0.25rem;
    }}
    .kpi-value {{
        font-size: 1.45em;
        font-weight: 800;
        color: {t["text"]};
    }}

    /* 條件開關說明卡 */
    .rule-panel {{
        background: {t["card_bg"]};
        border: 1px solid {t["border"]};
        border-radius: 16px;
        padding: 1rem 1.2rem;
        margin-bottom: 1rem;
        backdrop-filter: blur(10px);
    }}
    .rule-note {{
        font-size: 0.82em;
        color: {t["subtext"]};
        line-height: 1.45;
        margin-top: 0.2rem;
    }}

    /* 手機版高風險個股精緻卡片 */
    .stock-card {{
        background: {t["card_bg"]};
        border: 1px solid {t["border"]};
        border-radius: 16px;
        padding: 1.05rem 1.15rem;
        margin-bottom: 0.85rem;
        backdrop-filter: blur(10px);
        transition: transform 0.15s ease;
    }}
    .stock-card-header {{
        display: flex;
        justify-content: space-between;
        align-items: center;
        margin-bottom: 0.6rem;
    }}
    .stock-name {{
        font-size: 1.12em;
        font-weight: 700;
        color: {t["text"]};
    }}
    .stock-meta {{
        font-size: 0.82em;
        color: {t["subtext"]};
    }}
    .light-pill {{
        padding: 0.22rem 0.65rem;
        border-radius: 999px;
        font-size: 0.82em;
        font-weight: 700;
    }}
    .light-3 {{
        background: rgba(239, 68, 68, 0.2);
        color: #F87171;
        border: 1px solid rgba(239, 68, 68, 0.45);
    }}
    .light-2 {{
        background: rgba(245, 158, 11, 0.2);
        color: #FBBF24;
        border: 1px solid rgba(245, 158, 11, 0.45);
    }}
    .light-1 {{
        background: rgba(59, 130, 246, 0.18);
        color: #60A5FA;
        border: 1px solid rgba(59, 130, 246, 0.4);
    }}
    .stock-stats {{
        display: grid;
        grid-template-columns: repeat(3, 1fr);
        gap: 0.5rem;
        padding-top: 0.6rem;
        border-top: 1px solid {t["border"]};
        font-size: 0.88em;
    }}
    .stat-title {{
        color: {t["subtext"]};
        font-size: 0.82em;
    }}
    .stat-num {{
        font-weight: 700;
        color: {t["text"]};
    }}

    /* 手機與平板響應式斷點 (RWD) */
    @media (max-width: 900px) {{
        .kpi-grid {{
            grid-template-columns: repeat(2, 1fr);
        }}
    }}
    @media (max-width: 600px) {{
        .block-container {{
            padding-top: 1.2rem !important;
            padding-left: 0.85rem !important;
            padding-right: 0.85rem !important;
        }}
        .hero-banner {{
            padding: 1.15rem 1.1rem;
            border-radius: 14px;
        }}
        .hero-title {{
            font-size: 1.38em;
        }}
        .kpi-grid {{
            grid-template-columns: repeat(2, 1fr);
            gap: 0.6rem;
        }}
        .kpi-value {{
            font-size: 1.2em;
        }}
    }}
    </style>
    """,
    unsafe_allow_html=True
)

# --- 頂部 Hero Banner ---
st.markdown(
    """
    <div class="hero-banner">
        <div class="hero-tag">TWSE × TPEX × TDCC AUTO RADAR</div>
        <h1 class="hero-title">🚨 台股防雷篩選與自動回溯雷達</h1>
        <p class="hero-sub">
            每日盤後自動串接證交所、櫃買中心與集保大戶數據，即時掃描 <b>KY 架構、千張大戶偏低、低價弱勢區</b> 風險標的，並持續追蹤歷史回測勝率。<br>
            <small>💡 點擊左上角 <b>「&gt;」</b> 開啟側邊欄，可自由切換主題配色、字體大小與手機卡片模式。</small>
        </p>
    </div>
    """,
    unsafe_allow_html=True
)

tab1, tab2 = st.tabs(["🔍 今日高風險紅燈雷達", "📊 歷史預警勝率回溯成績單"])

with tab1:
    try:
        df = pd.read_csv("screening_result.csv", dtype={"Code": str})
        latest_time = df["更新時間"].to_numpy().item(0) if not df.empty else "未知"
        red3_count = int((df["紅燈警示數"] == 3).sum()) if not df.empty else 0
        red2_count = int((df["紅燈警示數"] == 2).sum()) if not df.empty else 0
        ky_total = int(df["紅燈1_KY股"].sum()) if not df.empty else 0

        st.markdown(
            f"""
            <div class="kpi-grid">
                <div class="kpi-card">
                    <div class="kpi-label">🔴 3 紅燈極高風險</div>
                    <div class="kpi-value" style="color:#F87171;">{red3_count} 檔</div>
                </div>
                <div class="kpi-card">
                    <div class="kpi-label">🟠 2 紅燈警戒區</div>
                    <div class="kpi-value" style="color:#FBBF24;">{red2_count} 檔</div>
                </div>
                <div class="kpi-card">
                    <div class="kpi-label">🌐 追蹤全市場 KY 股</div>
                    <div class="kpi-value">{ky_total} 檔</div>
                </div>
                <div class="kpi-card">
                    <div class="kpi-label">🕒 數據更新時間</div>
                    <div class="kpi-value" style="font-size:1.02em;padding-top:0.25rem;">{latest_time}</div>
                </div>
            </div>
            """,
            unsafe_allow_html=True
        )

        # --- 三顆紅燈條件開關面板 ---
        st.markdown('<div class="rule-panel">', unsafe_allow_html=True)
        st.markdown("#### 🎛️ 紅燈條件開關篩選（可依你重視的風險維度自由開啟）")

        sw_col1, sw_col2, sw_col3 = st.columns(3)
        with sw_col1:
            sw_ky = st.toggle("條件 1：KY 架構風險", value=False)
            st.markdown(
                '<div class="rule-note"><b>標準：</b>股票名稱含 <code>-KY</code><br>海外註冊架構，資訊揭露與跨境監理透明度需多留心。</div>',
                unsafe_allow_html=True
            )
        with sw_col2:
            sw_holder = st.toggle("條件 2：千張大戶持股偏低", value=False)
            st.markdown(
                '<div class="rule-note"><b>標準：</b>千張大戶持股比 <b>低於 25%</b><br>大型籌碼集中度較弱，遇逆風時下檔支撐較薄。</div>',
                unsafe_allow_html=True
            )
        with sw_col3:
            sw_low_price = st.toggle("條件 3：低價弱勢區", value=False)
            st.markdown(
                '<div class="rule-note"><b>標準：</b>最新收盤價 <b>低於 50 元</b><br>處於低單價區間，資金參與與流動性波動風險較高。</div>',
                unsafe_allow_html=True
            )

        opt_col1, opt_col2, opt_col3 = st.columns([1.4, 1.2, 1.4])
        with opt_col1:
            combine_mode = st.radio(
                "開啟多顆開關時的篩選邏輯",
                ["符合任一開啟條件 (OR)", "同時符合所有開啟條件 (AND)"],
                index=0,
                horizontal=True,
                disabled=not (sw_ky or sw_holder or sw_low_price)
            )
        with opt_col2:
            min_alerts = st.slider("最低紅燈警示數門檻", min_value=1, max_value=3, value=2)
        with opt_col3:
            search_code = st.text_input("搜尋代號或名稱", placeholder="例如：6591 或 動力")

        st.markdown("</div>", unsafe_allow_html=True)

        # 依開關狀態組合篩選條件
        active_masks = []
        if sw_ky:
            active_masks.append(df["紅燈1_KY股"] == True)
        if sw_holder:
            active_masks.append(df["紅燈2_大戶持股偏低(<25%)"] == True)
        if sw_low_price:
            active_masks.append(df["紅燈3_股價低於50元弱勢區"] == True)

        if active_masks:
            if combine_mode == "同時符合所有開啟條件 (AND)":
                cond_mask = active_masks[0]
                for m in active_masks[1:]:
                    cond_mask = cond_mask & m
            else:
                cond_mask = active_masks[0]
                for m in active_masks[1:]:
                    cond_mask = cond_mask | m
            filtered_df = df[cond_mask & (df["紅燈警示數"] >= min_alerts)].copy()
        else:
            # 未開啟任何特定條件開關時，依最低紅燈警示數門檻篩選
            filtered_df = df[df["紅燈警示數"] >= min_alerts].copy()

        if search_code:
            kw = search_code.strip()
            filtered_df = filtered_df[
                filtered_df["Code"].astype(str).str.contains(kw, case=False, na=False) |
                filtered_df["Name"].str.contains(kw, case=False, na=False)
            ]

        st.markdown(f"### 🚩 符合條件標的（共 {len(filtered_df)} 檔）")

        def render_stock_cards(sub_df, limit=30):
            for _, row in sub_df.head(limit).iterrows():
                alerts = int(row["紅燈警示數"])
                pill_cls = f"light-{alerts}" if alerts in [1, 2, 3] else "light-1"
                lights_icon = "🔴" * alerts
                holder_val = f"{row['千張大戶持股比(%)']:.2f}%" if pd.notna(row["千張大戶持股比(%)"]) else "無資料"
                market_tag = "上市" if row["市場別"] == "twse" else "上櫃"
                st.markdown(
                    f"""
                    <div class="stock-card">
                        <div class="stock-card-header">
                            <div>
                                <div class="stock-name">{row['Code']} {row['Name']}</div>
                                <div class="stock-meta">{market_tag} ・ {row['產業別']}</div>
                            </div>
                            <span class="light-pill {pill_cls}">{lights_icon} {alerts} 紅燈</span>
                        </div>
                        <div class="stock-stats">
                            <div>
                                <div class="stat-title">收盤價</div>
                                <div class="stat-num">{row['收盤價']} 元</div>
                            </div>
                            <div>
                                <div class="stat-title">千張大戶持股</div>
                                <div class="stat-num">{holder_val}</div>
                            </div>
                            <div>
                                <div class="stat-title">成交張數</div>
                                <div class="stat-num">{int(row['成交張數']):,} 張</div>
                            </div>
                        </div>
                    </div>
                    """,
                    unsafe_allow_html=True
                )
            if len(sub_df) > limit:
                st.caption(f"卡片模式僅預覽前 {limit} 檔，完整 {len(sub_df)} 檔清單請切換至數據表或下載 CSV。")

        display_df = filtered_df.copy()
        display_df["警示燈號"] = display_df["紅燈警示數"].apply(lambda x: "🔴" * int(x))
        table_cols = [
            "警示燈號", "Code", "Name", "市場別", "產業別",
            "收盤價", "成交張數", "千張大戶持股比(%)", "紅燈警示數"
        ]

        if view_mode == "📱 精緻卡片 (適合手機)":
            render_stock_cards(filtered_df, limit=50)
        elif view_mode == "📊 完整數據表 (適合電腦)":
            st.dataframe(
                display_df[table_cols],
                use_container_width=True,
                height=540,
                hide_index=True,
                column_config={
                    "收盤價": st.column_config.NumberColumn("收盤價 (元)", format="%.2f"),
                    "成交張數": st.column_config.NumberColumn("成交張數", format="%d 張"),
                    "千張大戶持股比(%)": st.column_config.ProgressColumn(
                        "千張大戶持股比",
                        format="%.2f%%",
                        min_value=0,
                        max_value=100,
                    ),
                }
            )
        else:
            top_red3 = filtered_df[filtered_df["紅燈警示數"] == 3]
            if not top_red3.empty:
                st.caption("⚡ 重點警戒速覽（3 紅燈全中標的）")
                render_stock_cards(top_red3, limit=10)

            st.dataframe(
                display_df[table_cols],
                use_container_width=True,
                height=500,
                hide_index=True,
                column_config={
                    "收盤價": st.column_config.NumberColumn("收盤價 (元)", format="%.2f"),
                    "成交張數": st.column_config.NumberColumn("成交張數", format="%d 張"),
                    "千張大戶持股比(%)": st.column_config.ProgressColumn(
                        "千張大戶持股比",
                        format="%.2f%%",
                        min_value=0,
                        max_value=100,
                    ),
                }
            )

        csv_data = filtered_df.to_csv(index=False).encode("utf-8-sig")
        st.download_button(
            "📥 下載完整篩選清單 (CSV)",
            data=csv_data,
            file_name="tw_stock_alerts.csv",
            mime="text/csv"
        )
    except Exception as e:
        st.warning(f"資料尚未生成或讀取異常，請先完成 GitHub Actions 首次排程執行。（錯誤細節：{e}）")

with tab2:
    st.subheader("📈 篩選模型科學驗證：歷史亮紅燈標的後續表現")
    st.caption("系統首次啟動時自動回測過去 1 年高風險標的表現，並於每個交易日收盤後持續追蹤累計漲跌幅與波段最大跌幅。")

    try:
        raw_hist_df = pd.read_csv("alert_history.csv", dtype={"Code": str})
        if len(raw_hist_df) > 0:
            raw_hist_df["紅燈警示數"] = pd.to_numeric(raw_hist_df["紅燈警示數"], errors="coerce").fillna(0).astype(int)

            f_col_a, f_col_b = st.columns([2.5, 1.2])
            with f_col_a:
                light_filter = st.radio(
                    "選擇納入勝率統計的警示燈號範圍（預設排除 0 紅燈）",
                    ["至少 1 紅燈 (排除 0 燈)", "僅看 3 紅燈", "僅看 2 紅燈", "僅看 1 紅燈"],
                    index=0,
                    horizontal=True
                )
            with f_col_b:
                st.write("")
                only_ky_win = st.checkbox("僅統計 -KY 股", value=True)

            if light_filter == "僅看 3 紅燈":
                scoped_df = raw_hist_df[raw_hist_df["紅燈警示數"] == 3].copy()
                light_desc = "「3 紅燈」"
            elif light_filter == "僅看 2 紅燈":
                scoped_df = raw_hist_df[raw_hist_df["紅燈警示數"] == 2].copy()
                light_desc = "「2 紅燈」"
            elif light_filter == "僅看 1 紅燈":
                scoped_df = raw_hist_df[raw_hist_df["紅燈警示數"] == 1].copy()
                light_desc = "「1 紅燈」"
            else:
                scoped_df = raw_hist_df[raw_hist_df["紅燈警示數"] >= 1].copy()
                light_desc = "「至少 1 紅燈（排除 0 燈）」"

            if only_ky_win and "Name" in scoped_df.columns:
                scoped_df = scoped_df[scoped_df["Name"].astype(str).str.contains("-KY", na=False)].copy()
                ky_desc = "且僅限 -KY 股"
            else:
                ky_desc = "（包含非 KY 標的，若帳本有收錄）"

            scope_desc = f"{light_desc}{ky_desc}"

            if len(scoped_df) > 0:
                total_tracked = len(scoped_df)
                down_count = len(scoped_df[scoped_df["累計漲跌幅(%)"] < 0])
                win_rate = round((down_count / total_tracked) * 100, 1)
                avg_return = round(scoped_df["累計漲跌幅(%)"].mean(), 2)
                worst_squeeze = round(scoped_df["累計漲跌幅(%)"].max(), 2)

                st.markdown(
                    f"""
                    <div class="kpi-grid">
                        <div class="kpi-card">
                            <div class="kpi-label">🎯 納入統計家數</div>
                            <div class="kpi-value">{total_tracked} 檔</div>
                        </div>
                        <div class="kpi-card">
                            <div class="kpi-label">✅ 後續下跌勝率 (看空準確率)</div>
                            <div class="kpi-value" style="color:#34D399;">{win_rate} %</div>
                        </div>
                        <div class="kpi-card">
                            <div class="kpi-label">📉 被點名後平均漲跌幅</div>
                            <div class="kpi-value">{avg_return} %</div>
                        </div>
                        <div class="kpi-card">
                            <div class="kpi-label">🔥 最大逆勢上漲 (軋空風險)</div>
                            <div class="kpi-value" style="color:#F87171;">+{worst_squeeze} %</div>
                        </div>
                    </div>
                    """,
                    unsafe_allow_html=True
                )

                st.caption(
                    f"📌 **勝率計算說明**：目前口徑為**「{scope_desc}」**，以**「最新收盤價相較於觸發日股價的累計漲跌幅 < 0%」**作為看空下跌成立條件（首次建立帳本時以一年前為起算日，後續每日新增標的以列入當日收盤價為起算點）。個股過程中的波段回檔幅度，請另行對照下方表格的「最大潛在跌幅(%)」。"
                )

                st.divider()
                st.dataframe(
                    scoped_df.sort_values(by="累計漲跌幅(%)", ascending=True),
                    use_container_width=True,
                    height=520,
                    hide_index=True,
                    column_config={
                        "觸發時股價": st.column_config.NumberColumn(format="%.2f"),
                        "最新股價": st.column_config.NumberColumn(format="%.2f"),
                        "累計漲跌幅(%)": st.column_config.NumberColumn(format="%.2f%%"),
                        "最大潛在跌幅(%)": st.column_config.NumberColumn(format="%.2f%%"),
                    }
                )
            else:
                st.info(f"目前歷史追蹤帳本中尚無符合「{scope_desc}」的標的。")
        else:
            st.info("歷史追蹤帳本初始化中，將於下一交易日更新數據。")
    except Exception:
        st.warning("尚未產生 `alert_history.csv` 歷史回溯檔案，請先執行一次 GitHub Actions。")

st.divider()

# --- 頁尾：訪問計數器 + 訪客聯絡按鈕 + 免責聲明 ---
f_col1, f_col2 = st.columns([3, 1])
with f_col1:
    st.caption(f"👁️ 累計瀏覽人次：**{total_visits:,}** 次 ｜ 每個交易日 16:30 自動更新")
with f_col2:
    st.link_button("✉️ 聯絡作者 / 回報建議", CONTACT_FORM_URL, use_container_width=True)

st.caption("⚠️ 免責聲明：本網站所有數據皆引自官方公開資訊並由程式自動演算回溯，僅供公司治理與財務風險研究參考，不構成任何個別有價證券之買進、賣出或放空推介。")
