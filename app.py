import os
import sys
from datetime import date

import pandas as pd
import streamlit as st

PROJECT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "專案")
sys.path.append(PROJECT_DIR)

from 專案.agent import analyze_watchlist, run_hotel_agent
from 專案.db import (
    add_to_watchlist,
    fetch_hotels_from_db,
    fetch_price_history,
    get_hotels_price_history,
    get_watchlist,
    init_db,
    remove_from_watchlist,
    save_hotels,
)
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

hotel_tab, trend_tab, agent_tab, watchlist_tab = st.tabs([
    "🏨 飯店推薦清單",
    "📈 價格趨勢圖表",
    "🤖 AI 決策分析",
    "🎯 追蹤比價",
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

with watchlist_tab:
    st.subheader(f"{city} 追蹤比價")
    try:
        watchlist_items = get_watchlist(city=city)
        watchlist_error = None
    except Exception as error:
        watchlist_items = []
        watchlist_error = error
        st.error(f"無法讀取追蹤清單：{error}")

    try:
        city_hotels = fetch_hotels_from_db(city=city)
        available_names = sorted({
            hotel["title"] for hotel in city_hotels if hotel.get("title")
        })
    except Exception as error:
        available_names = []
        st.warning(f"無法載入城市飯店選項：{error}")

    st.markdown("#### 新增追蹤")
    st.progress(min(len(watchlist_items) / 3, 1.0))
    st.caption(f"目前進度：{len(watchlist_items)} / 3 家")
    manual_option = "手動輸入飯店名稱"
    hotel_selection = st.selectbox(
        "從資料庫選擇飯店，或手動輸入",
        [manual_option, *available_names],
        key="watchlist_hotel_selection",
    )
    if hotel_selection == manual_option:
        hotel_keyword = st.text_input(
            "飯店名稱關鍵字",
            placeholder="輸入資料庫中的飯店名稱",
            key="watchlist_manual_hotel_name",
        ).strip()
        matching_names = [
            name for name in available_names
            if hotel_keyword.casefold() in name.casefold()
        ] if hotel_keyword else []
        if len(matching_names) == 1:
            watchlist_hotel_name = matching_names[0]
        elif len(matching_names) > 1:
            watchlist_hotel_name = st.selectbox(
                "符合的飯店",
                matching_names,
                key="watchlist_matching_hotel",
            )
        else:
            watchlist_hotel_name = hotel_keyword
    else:
        watchlist_hotel_name = hotel_selection

    set_target_price = st.checkbox("設定目標預算價格")
    target_price = None
    if set_target_price:
        target_price = st.number_input(
            "目標預算價格（TWD）",
            min_value=1,
            value=3000,
            step=100,
            format="%d",
        )

    if st.button("加入追蹤", type="primary", disabled=watchlist_error is not None):
        if not watchlist_hotel_name:
            st.warning("請選擇或輸入飯店名稱。")
        else:
            try:
                added, message = add_to_watchlist(
                    city,
                    watchlist_hotel_name,
                    int(target_price) if target_price is not None else None,
                )
            except Exception as error:
                st.error(f"加入追蹤失敗：{error}")
            else:
                if added:
                    st.success(message)
                    watchlist_items = get_watchlist(city=city)
                    st.session_state.pop("watchlist_ai_analysis", None)
                else:
                    st.warning(message)

    st.markdown("#### 目前追蹤名單")
    st.progress(min(len(watchlist_items) / 3, 1.0))
    st.caption(f"目前進度：{len(watchlist_items)} / 3 家")
    if watchlist_items:
        for item in watchlist_items:
            name_column, target_column, remove_column = st.columns([5, 2, 1])
            name_column.write(f"**{item.get('hotel_name') or '未命名飯店'}**")
            item_target = item.get("target_price")
            target_label = f"NT$ {item_target:,.0f}" if item_target is not None else "未設定"
            target_column.write(f"目標價：{target_label}")
            if remove_column.button("移除", key=f"remove_watchlist_{item['id']}"):
                try:
                    remove_from_watchlist(item["id"])
                except Exception as error:
                    st.error(f"移除追蹤失敗：{error}")
                else:
                    st.session_state.pop("watchlist_ai_analysis", None)
                    st.rerun()
    else:
        st.info("目前沒有追蹤飯店。")

    st.markdown("#### 多飯店價格走勢")
    watchlist_names = [item.get("hotel_name") for item in watchlist_items if item.get("hotel_name")]
    try:
        history_records = get_hotels_price_history(watchlist_names, city=city)
    except Exception as error:
        history_records = []
        st.error(f"無法讀取追蹤飯店價格歷史：{error}")

    if history_records:
        watch_history_df = pd.DataFrame(history_records)
        watch_history_df["scraped_at"] = pd.to_datetime(
            watch_history_df["scraped_at"], errors="coerce", utc=True
        )
        watch_history_df["price"] = pd.to_numeric(watch_history_df["price"], errors="coerce")
        watch_history_df = watch_history_df.dropna(subset=["scraped_at", "price"])
        chart_df = watch_history_df.pivot_table(
            index="scraped_at",
            columns="name",
            values="price",
            aggfunc="last",
        ).sort_index()
        if len(watch_history_df) > 1 and not chart_df.empty:
            st.line_chart(chart_df, y_label="價格 (TWD)")
        else:
            st.info("目前只有一筆價格紀錄，累積更多資料後即可比較走勢。")

        statistics = []
        for item in watchlist_items:
            name = item.get("hotel_name")
            prices = watch_history_df.loc[watch_history_df["name"] == name].sort_values("scraped_at")["price"]
            if prices.empty:
                latest_price = lowest_price = highest_price = None
            else:
                latest_price = prices.iloc[-1]
                lowest_price = prices.min()
                highest_price = prices.max()
            statistics.append({
                "飯店": name,
                "最新價 (TWD)": latest_price,
                "最低價 (TWD)": lowest_price,
                "最高價 (TWD)": highest_price,
            })
        st.dataframe(pd.DataFrame(statistics), use_container_width=True, hide_index=True)
    else:
        st.info("追蹤飯店目前沒有價格歷史紀錄。")

    st.markdown("#### 追蹤名單 AI 比價")
    watchlist_goal = st.text_area(
        "補充你的訂房目標",
        placeholder="例如：預計下個月入住，希望價格低於近期平均即可下單。",
        key="watchlist_user_goal",
        height=100,
    )
    if st.button(
        "啟動追蹤飯店 AI 決策分析",
        disabled=not watchlist_items,
        use_container_width=True,
    ):
        try:
            with st.spinner("高科 iAI 正在比較追蹤飯店價格..."):
                st.session_state["watchlist_ai_analysis"] = analyze_watchlist(
                    watchlist_goal,
                    watchlist_items,
                    history_records,
                )
                st.session_state["watchlist_ai_city"] = city
        except Exception as error:
            st.error(f"追蹤飯店 AI 分析失敗：{error}")

    if (
        st.session_state.get("watchlist_ai_analysis")
        and st.session_state.get("watchlist_ai_city") == city
    ):
        st.markdown(st.session_state["watchlist_ai_analysis"])
