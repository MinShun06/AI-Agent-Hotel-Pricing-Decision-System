import os

import streamlit as st
from apify_client import ApifyClient
from dotenv import load_dotenv

from .db import save_hotels

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
load_dotenv(os.path.join(PROJECT_ROOT, ".env"))

CITY_OPTIONS = {
    "台北": {"cityId": 617, "cityName": "Taipei"},
    "高雄": {"cityId": 720, "cityName": "Kaohsiung"},
    "台中": {"cityId": 1369, "cityName": "Taichung"},
    "台南": {"cityId": 1370, "cityName": "Tainan"},
    "沖繩": {"cityId": 543, "cityName": "Okinawa"},
    "東京": {"cityId": 228, "cityName": "Tokyo"},
    "大阪": {"cityId": 219, "cityName": "Osaka"},
    "首爾": {"cityId": 274, "cityName": "Seoul"},
    "曼谷": {"cityId": 359, "cityName": "Bangkok"},
    "峇里島": {"cityId": 723, "cityName": "Bali"},
    "Bali": {"cityId": 723, "cityName": "Bali"},
}
ACTOR_ID = "lergassy/tripcom-scraper"


def _setting(name):
    try:
        value = st.secrets.get(name)
    except Exception:
        value = None
    return value or os.getenv(name)


def scrape_booking(city="台北", checkin="2027-01-20", checkout="2027-01-21"):
    city = city.strip() or "台北"
    token = _setting("APIFY_API_TOKEN")
    if not token:
        return 0, "請設定 APIFY_API_TOKEN 才能啟動 Trip.com 即時爬蟲。"

    city_options = CITY_OPTIONS.get(
        city,
        {"cityId": 723, "cityName": city},
    )
    run_input = {
        **city_options,
        "checkIn": checkin,
        "checkOut": checkout,
        "maxHotels": 5,
    }

    try:
        client = ApifyClient(token)
        run = client.actor(ACTOR_ID).call(run_input=run_input)
        dataset_id = getattr(run, "default_dataset_id", None) or (
            run.get("defaultDatasetId") if isinstance(run, dict) else None
        )
        if not dataset_id:
            raise RuntimeError("Apify Actor 未回傳 defaultDatasetId。")

        hotel_list = []
        for item in client.dataset(dataset_id).iterate_items():
            if item.get("type") != "hotel":
                continue
            hotel_list.append({
                "hotelId": item.get("hotelId"),
                "name": item.get("name"),
                "city": city,
                "price": item.get("price"),
                "totalPrice": item.get("totalPrice"),
                "currency": item.get("currency"),
                "rating": item.get("rating"),
                "ratingText": item.get("ratingText"),
                "reviewCount": item.get("reviewCount"),
                "star": item.get("star"),
                "roomName": item.get("roomName"),
                "location": item.get("location"),
                "checkIn": item.get("checkIn", checkin),
                "checkOut": item.get("checkOut", checkout),
                "url": item.get("url"),
            })

        if not hotel_list:
            return 0, f"Apify 沒有回傳 {city} 的飯店資料。"

        count = save_hotels(hotel_list, city=city)
        return count, f"Apify 已取得並寫入 {city} 的 {count} 筆飯店資料。"
    except Exception as error:
        return 0, f"Trip.com 即時資料取得失敗：{error}"
