import os
import sys
from datetime import date

import pandas as pd
import streamlit as st

PROJECT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "專案")
sys.path.append(PROJECT_DIR)

from 專案.agent import run_hotel_agent
from 專案.db import fetch_hotels_from_db, fetch_price_history, init_db, save_hotels
from 專案.FilenameConventions import scrape_booking


DEMO_HOTELS_BY_CITY = {
    "台北": [
        {"title": "citizenM Taipei North Gate", "price": "TWD 3,200", "rating": "8.8"},
        {"title": "Hotel Papa Whale", "price": "TWD 2,100", "rating": "8.2"},
        {"title": "CityInn Hotel Plus - Ximending Branch", "price": "TWD 2,600", "rating": "9.0"},
        {"title": "Green World Zhonghua", "price": "TWD 2,300", "rating": "8.1"},
        {"title": "amba Taipei Ximending", "price": "TWD 3,600", "rating": "8.9"},
        {"title": "Taipei Garden Hotel", "price": "TWD 4,200", "rating": "8.7"},
    ],
    "高雄": [
        {"title": "City Suites - Kaohsiung Chenai", "price": "TWD 2,400", "rating": "8.4"},
        {"title": "Hotel Dua", "price": "TWD 4,000", "rating": "9.1"},
        {"title": "Kindness Hotel - Kaohsiung Main Station", "price": "TWD 2,300", "rating": "8.8"},
        {"title": "Airline Inn - Kaohsiung Station", "price": "TWD 2,000", "rating": "8.7"},
        {"title": "Kung Shang Design Hotel", "price": "TWD 2,600", "rating": "8.5"},
    ],
    "沖繩": [
        {"title": "Hotel JAL City Naha", "price": "TWD 3,800", "rating": "8.7"},
        {"title": "Tokyu Stay Okinawa Naha", "price": "TWD 4,200", "rating": "9.0"},
        {"title": "Daiwa Roynet Hotel Naha Omoromachi", "price": "TWD 3,400", "rating": "8.6"},
        {"title": "Hotel Aqua Citta Naha", "price": "TWD 3,200", "rating": "8.4"},
        {"title": "JR Kyushu Hotel Blossom Naha", "price": "TWD 4,600", "rating": "9.0"},
    ],
    "東京": [
        {"title": "Hotel Gracery Shinjuku", "price": "TWD 5,200", "rating": "8.3"},
        {"title": "APA Hotel Asakusa Tawaramachi Ekimae", "price": "TWD 3,400", "rating": "8.4"},
        {"title": "Tokyu Stay Shinjuku Eastside", "price": "TWD 4,800", "rating": "8.8"},
        {"title": "Mitsui Garden Hotel Ueno", "price": "TWD 4,600", "rating": "8.5"},
        {"title": "Sotetsu Fresa Inn Higashi Shinjuku", "price": "TWD 3,900", "rating": "8.3"},
    ],
}


def load_demo_hotels(city):
    city = city.strip() or "台北"
    demo_hotels = DEMO_HOTELS_BY_CITY.get(city)
    if demo_hotels is None:
        hotel_templates = [
            ("皇家花園酒店", 3200, 8.6),
            ("市中心精品旅店", 4500, 9.0),
            ("車站商務飯店", 2800, 8.1),
            ("景觀度假村", 7800, 9.2),
            ("青年設計旅宿", 2200, 7.6),
        ]
        demo_hotels = [
            {
                "title": f"{city} {name}",
                "price": f"TWD {price:,}",
                "rating": f"{rating:.1f}",
            }
            for name, price, rating in hotel_templates
        ]
    return save_hotels(demo_hotels, city=city)


st.set_page_config(
    page_title="AI Agent 訂房價格決策系統",
    page_icon="🏨",
    layout="wide",
)

init_db()

st.title("🏨 AI Agent 訂房價格決策系統")
st.caption("整合 Trip.com 住宿資料、價格歷史與 AI 決策分析")

with st.sidebar:
    st.header("資料與篩選")
    city = st.text_input("目標城市", value="台北").strip() or "台北"
    checkin = st.date_input("入住日期", value=date(2027, 1, 20))
    checkout = st.date_input("退房日期", value=date(2027, 1, 21))

    if st.button("執行 Trip.com 即時爬蟲", use_container_width=True):
        if checkout <= checkin:
            st.error("退房日期必須晚於入住日期。")
        else:
            with st.spinner(f"正在搜尋 {city} 的住宿資料，請稍候..."):
                try:
                    scraped_count, scrape_status = scrape_booking(
                        city=city,
                        checkin=checkin.isoformat(),
                        checkout=checkout.isoformat(),
                    )
                except Exception as error:
                    scrape_status = f"Trip.com 爬蟲呼叫失敗，原因：{error}"
                    print(scrape_status, flush=True)
                    scraped_count = 0

                if scraped_count > 0:
                    st.success(f"已新增 {city} 的 {scraped_count} 筆飯店資料。")
                    st.caption(scrape_status)
                else:
                    st.warning(scrape_status)
                    try:
                        demo_count = load_demo_hotels(city)
                    except Exception as error:
                        print(f"寫入 {city} 展示備援資料失敗：{error}", flush=True)
                        demo_count = 0

                    if demo_count:
                        st.info("雲端即時連線受限，已自動載入該城市展示數據供決策分析")
                        st.caption(f"展示備援資料已寫入 {demo_count} 筆。")

    if st.button("載入展示備援數據 (Demo用)", use_container_width=True):
        try:
            inserted_count = load_demo_hotels(city)
        except Exception as error:
            print(f"寫入 {city} 展示資料失敗：{error}", flush=True)
            st.warning("展示資料載入失敗，請稍後再試。")
        else:
            if inserted_count:
                st.success(f"已新增 {city} 的 {inserted_count} 筆展示資料（價格為示範行情，非即時報價）。")

    max_price = st.slider(
        "最高預算上限（每晚 TWD）",
        min_value=500,
        max_value=20000,
        value=5000,
        step=500,
    )
    min_rating = st.slider(
        "最低旅客評分",
        min_value=0.0,
        max_value=10.0,
        value=7.5,
        step=0.1,
    )

st.caption(
    f"搜尋城市：{city}｜入住：{checkin.isoformat()}｜退房：{checkout.isoformat()}。"
    "展示資料僅供操作示範，並非即時報價。"
)

try:
    hotels = fetch_hotels_from_db(
        max_price=max_price,
        min_rating=min_rating,
        city=city,
    )
except Exception as error:
    hotels = []
    st.warning(f"無法讀取 Supabase 飯店資料：{error}")

hotel_tab, trend_tab, agent_tab = st.tabs([
    "🏨 飯店推薦清單",
    "📈 價格趨勢圖表",
    "🤖 AI 決策分析",
])

with hotel_tab:
    st.subheader("符合條件的飯店")
    if hotels:
        st.caption(f"共找到 {len(hotels)} 間符合條件的飯店")
        for start in range(0, len(hotels), 2):
            card_columns = st.columns(2, gap="medium")
            for column, hotel in zip(card_columns, hotels[start:start + 2]):
                with column:
                    with st.container(border=True):
                        st.subheader(hotel.get("title") or "未命名飯店")
                        metric_columns = st.columns(2)
                        with metric_columns[0]:
                            rating = hotel.get("rating")
                            st.metric("旅客評分", f"{rating:.1f}" if rating is not None else "未提供")
                        with metric_columns[1]:
                            price = hotel.get("price")
                            price_label = f"NT$ {price:,.0f}" if price is not None else "未提供"
                            st.metric("每晚價格", price_label)
                        st.write(f"**房型**：{hotel.get('room_name') or '未提供'}")
                        if hotel.get("location"):
                            st.write(f"**地點**：{hotel['location']}")
                        if hotel.get("url"):
                            st.markdown(f"[查看訂房資訊]({hotel['url']})")
    else:
        st.info("目前沒有符合條件的飯店。請調整篩選條件，或從左側載入飯店資料。")

with trend_tab:
    st.subheader(f"{city} 價格歷史")
    try:
        history = fetch_price_history(city=city)
    except Exception as error:
        history = []
        st.warning(f"無法讀取價格歷史：{error}")

    if history:
        history_df = pd.DataFrame(history)
        hotel_names = history_df["name"].dropna().unique().tolist()
        selected_hotel = st.selectbox("飯店", hotel_names)
        chart_df = history_df[history_df["name"] == selected_hotel].copy()
        chart_df["scraped_at"] = pd.to_datetime(chart_df["scraped_at"], errors="coerce")
        chart_df = chart_df.dropna(subset=["scraped_at", "price"]).sort_values("scraped_at")
        if chart_df.empty:
            st.info("目前沒有可繪製的價格紀錄。")
        else:
            st.line_chart(chart_df, x="scraped_at", y="price", y_label="價格 (TWD)")
            st.caption(f"累積 {len(chart_df)} 筆歷史價格紀錄")
    else:
        st.info("尚無價格歷史資料。執行即時爬蟲或載入展示資料後即可查看。")

with agent_tab:
    st.subheader("AI 訂房決策分析")
    user_prompt = st.text_area(
        "描述您的住宿需求",
        placeholder="例如：兩人入住，希望交通方便、預算每晚 3,000 元內，評價要高。",
        height=130,
        key="agent_user_prompt",
    )

    if st.button("啟動 AI Agent 進行決策分析", type="primary", use_container_width=True):
        if not user_prompt.strip():
            st.warning("請先輸入您的住宿需求。")
        else:
            try:
                with st.spinner("AI Agent 正在分析符合條件的飯店..."):
                    result = run_hotel_agent(
                        user_prompt.strip(),
                        max_price=max_price,
                        min_rating=min_rating,
                        city=city,
                    )
            except Exception as error:
                st.error(f"AI 分析失敗：{error}")
            else:
                st.markdown("#### 決策建議")
                st.markdown(result["analysis"])

                if result["hotels"]:
                    st.markdown("#### 本次分析的候選飯店")
                    result_df = pd.DataFrame(result["hotels"]).rename(
                        columns={
                            "title": "飯店名稱",
                            "price": "每晚價格 (TWD)",
                            "rating": "旅客評分",
                            "room_name": "房型",
                            "location": "地點",
                        }
                    )
                    st.dataframe(result_df, use_container_width=True, hide_index=True)
