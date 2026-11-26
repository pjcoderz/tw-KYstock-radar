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
