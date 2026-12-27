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

if __name__ == "__main__":
    user_query = "我想找平價且評價不錯的飯店，預算要在 3000 元以下，請幫我分析哪幾間最划算？"
    result = run_hotel_agent(user_query, max_price=3000, min_rating=8.0)
    print(result["analysis"])