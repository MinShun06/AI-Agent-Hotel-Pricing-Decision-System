import os

from openai import OpenAI
import streamlit as st
from dotenv import load_dotenv
from .db import fetch_hotels_from_db

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
load_dotenv(os.path.join(PROJECT_ROOT, ".env"))


def _setting(name, default=None):
    try:
        value = st.secrets.get(name)
    except Exception:
        value = None
    return value or os.getenv(name) or default

def run_hotel_agent(user_prompt, max_price=3000, min_rating=7.5, city="台北"):
    """使用高科 iAI 分析 Supabase 中符合條件的飯店。"""
    hotels = fetch_hotels_from_db(max_price, min_rating, city=city)
    
    if not hotels:
        return {
            "analysis": f"目前在「{city}」沒有符合預算與評分條件的飯店，請調整篩選條件或先載入該城市的飯店資料。",
            "hotels": [],
        }

    hotels_str = "\n".join(
        f"- {hotel['title']}: 價格 TWD {hotel['price']}, 評分 {hotel['rating']}, "
        f"房型 {hotel.get('room_name') or '未提供'}, 地點 {hotel.get('location') or '未提供'}"
        for hotel in hotels
    )

    system_instruction = (
        "你是一個專業且貼心的旅遊訂房 AI 顧問。請分析提供給你的飯店資料庫清單，"
        "並針對使用者的需求，推薦前 3 名 CP 值最高或最適合的飯店，說明推薦理由（價格優勢、評分高低等）。"
    )

    user_input = (
        f"【目標城市】: {city}\n"
        f"【使用者需求】: {user_prompt}\n\n"
        f"【候選飯店清單】:\n{hotels_str}"
    )

    api_key = _setting("NKUST_API_KEY")
    if not api_key:
        raise RuntimeError("請設定 NKUST_API_KEY 才能使用高科 iAI。")
    client = OpenAI(
        api_key=api_key,
        base_url=_setting(
            "NKUST_BASE_URL",
            "https://www.iai.nkust.edu.tw/aihub/v1",
        ),
    )

    response = client.chat.completions.create(
        model=_setting("NKUST_MODEL", "Furen-std"),
        messages=[
            {"role": "system", "content": system_instruction},
            {"role": "user", "content": user_input}
        ],
        temperature=0.7,
    )

    return {
        "analysis": response.choices[0].message.content or "",
        "hotels": hotels,
    }


def analyze_watchlist(
    user_goal: str,
    watchlist_items: list[dict],
    history_records: list[dict],
) -> str:
    if not watchlist_items:
        return "目前沒有追蹤中的飯店，請先加入 1～3 家飯店。"

    history_by_name = {}
    for record in history_records:
        name = record.get("name")
        try:
            price = float(record.get("price"))
        except (TypeError, ValueError):
            continue
        if name:
            history_by_name.setdefault(name, []).append(
                (str(record.get("scraped_at") or ""), price)
            )

    summaries = []
    for item in watchlist_items:
        name = item.get("hotel_name") or "未命名飯店"
        prices = history_by_name.get(name, [])
        target_price = item.get("target_price")
        if prices:
            latest = max(prices, key=lambda point: point[0])[1]
            values = [price for _, price in prices]
            price_summary = (
                f"最新價格 TWD {latest:,.0f}；歷史最低 TWD {min(values):,.0f}；"
                f"歷史最高 TWD {max(values):,.0f}；歷史平均 TWD {sum(values) / len(values):,.0f}"
            )
        else:
            latest = None
            values = []
            price_summary = "目前沒有歷史價格紀錄"

        target_summary = f"目標價 TWD {target_price:,.0f}" if target_price is not None else "未設定目標價"
        summaries.append(
            f"- {name}：{price_summary}；{target_summary}；共 {len(values)} 筆歷史紀錄"
        )

    api_key = _setting("NKUST_API_KEY")
    if not api_key:
        raise RuntimeError("請設定 NKUST_API_KEY 才能使用高科 iAI。")
    client = OpenAI(
        api_key=api_key,
        base_url=_setting(
            "NKUST_BASE_URL",
            "https://www.iai.nkust.edu.tw/aihub/v1",
        ),
    )
    response = client.chat.completions.create(
        model=_setting("NKUST_MODEL", "Furen-std"),
        messages=[
            {
                "role": "system",
                "content": (
                    "你是專業訂房價格分析顧問。全程使用台灣繁體中文回答。"
                    "比較清單中的 1～3 家飯店，明確指出目前最值得下單的一家；"
                    "逐家說明目前價格是否低於使用者目標價或歷史均價，並根據價格趨勢"
                    "給出直接訂房或繼續觀望的建議與理由。不得捏造缺少的價格資料。"
                ),
            },
            {
                "role": "user",
                "content": (
                    f"【使用者目標】\n{user_goal or '未提供額外目標，請以價格與歷史趨勢比較。'}\n\n"
                    f"【追蹤飯店價格摘要】\n{chr(10).join(summaries)}"
                ),
            },
        ],
        temperature=0.4,
    )
    return response.choices[0].message.content or "AI 暫時沒有產生分析結果。"


if __name__ == "__main__":
    user_query = "我想找平價且評價不錯的飯店，預算要在 3000 元以下，請幫我分析哪幾間最划算？"
    result = run_hotel_agent(user_query, max_price=3000, min_rating=8.0)
    print(result["analysis"])