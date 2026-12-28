import os

import streamlit as st
from apify_client import ApifyClient
from dotenv import load_dotenv

from .db import save_hotels

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
load_dotenv(os.path.join(PROJECT_ROOT, ".env"))

CITY_OPTIONS = {
    "台北": {"cityId": 617, "cityName": "Taipei"},
    "臺北": {"cityId": 617, "cityName": "Taipei"},
    "Taipei": {"cityId": 617, "cityName": "Taipei"},
    "新北": {"cityId": 617, "cityName": "Taipei"},
    "新北市": {"cityId": 617, "cityName": "Taipei"},
    "New Taipei": {"cityId": 617, "cityName": "Taipei"},
    "高雄": {"cityId": 720, "cityName": "Kaohsiung"},
    "Kaohsiung": {"cityId": 720, "cityName": "Kaohsiung"},
    "台中": {"cityId": 1369, "cityName": "Taichung"},
    "臺中": {"cityId": 1369, "cityName": "Taichung"},
    "Taichung": {"cityId": 1369, "cityName": "Taichung"},
    "台南": {"cityId": 1370, "cityName": "Tainan"},
    "臺南": {"cityId": 1370, "cityName": "Tainan"},
    "Tainan": {"cityId": 1370, "cityName": "Tainan"},
    "花蓮": {"cityId": 2046, "cityName": "Hualien"},
    "Hualien": {"cityId": 2046, "cityName": "Hualien"},
    "宜蘭": {"cityId": 2044, "cityName": "Yilan"},
    "Yilan": {"cityId": 2044, "cityName": "Yilan"},
    "台東": {"cityId": 2047, "cityName": "Taitung"},
    "臺東": {"cityId": 2047, "cityName": "Taitung"},
    "Taitung": {"cityId": 2047, "cityName": "Taitung"},
    "墾丁": {"cityId": 716, "cityName": "Kenting"},
    "Kenting": {"cityId": 716, "cityName": "Kenting"},
    "東京": {"cityId": 228, "cityName": "Tokyo"},
    "Tokyo": {"cityId": 228, "cityName": "Tokyo"},
    "大阪": {"cityId": 219, "cityName": "Osaka"},
    "Osaka": {"cityId": 219, "cityName": "Osaka"},
    "京都": {"cityId": 734, "cityName": "Kyoto"},
    "Kyoto": {"cityId": 734, "cityName": "Kyoto"},
    "福岡": {"cityId": 248, "cityName": "Fukuoka"},
    "Fukuoka": {"cityId": 248, "cityName": "Fukuoka"},
    "沖繩": {"cityId": 543, "cityName": "Okinawa"},
    "那霸": {"cityId": 543, "cityName": "Okinawa"},
    "Okinawa": {"cityId": 543, "cityName": "Okinawa"},
    "Naha": {"cityId": 543, "cityName": "Okinawa"},
    "札幌": {"cityId": 222, "cityName": "Sapporo"},
    "北海道": {"cityId": 222, "cityName": "Sapporo"},
    "Sapporo": {"cityId": 222, "cityName": "Sapporo"},
    "名古屋": {"cityId": 230, "cityName": "Nagoya"},
    "Nagoya": {"cityId": 230, "cityName": "Nagoya"},
    "橫濱": {"cityId": 229, "cityName": "Yokohama"},
    "Yokohama": {"cityId": 229, "cityName": "Yokohama"},
    "神戶": {"cityId": 221, "cityName": "Kobe"},
    "Kobe": {"cityId": 221, "cityName": "Kobe"},
    "奈良": {"cityId": 735, "cityName": "Nara"},
    "Nara": {"cityId": 735, "cityName": "Nara"},
    "廣島": {"cityId": 241, "cityName": "Hiroshima"},
    "Hiroshima": {"cityId": 241, "cityName": "Hiroshima"},
    "仙台": {"cityId": 243, "cityName": "Sendai"},
    "Sendai": {"cityId": 243, "cityName": "Sendai"},
    "金澤": {"cityId": 1323, "cityName": "Kanazawa"},
    "Kanazawa": {"cityId": 1323, "cityName": "Kanazawa"},
    "首爾": {"cityId": 274, "cityName": "Seoul"},
    "Seoul": {"cityId": 274, "cityName": "Seoul"},
    "釜山": {"cityId": 253, "cityName": "Busan"},
    "Busan": {"cityId": 253, "cityName": "Busan"},
    "濟州": {"cityId": 721, "cityName": "Jeju"},
    "濟州島": {"cityId": 721, "cityName": "Jeju"},
    "Jeju": {"cityId": 721, "cityName": "Jeju"},
    "大邱": {"cityId": 1528, "cityName": "Daegu"},
    "Daegu": {"cityId": 1528, "cityName": "Daegu"},
    "仁川": {"cityId": 254, "cityName": "Incheon"},
    "Incheon": {"cityId": 254, "cityName": "Incheon"},
    "慶州": {"cityId": 1534, "cityName": "Gyeongju"},
    "Gyeongju": {"cityId": 1534, "cityName": "Gyeongju"},
    "大田": {"cityId": 1529, "cityName": "Daejeon"},
    "Daejeon": {"cityId": 1529, "cityName": "Daejeon"},
    "光州": {"cityId": 1530, "cityName": "Gwangju"},
    "Gwangju": {"cityId": 1530, "cityName": "Gwangju"},
    "香港": {"cityId": 58, "cityName": "Hong Kong"},
    "Hong Kong": {"cityId": 58, "cityName": "Hong Kong"},
    "澳門": {"cityId": 59, "cityName": "Macau"},
    "Macau": {"cityId": 59, "cityName": "Macau"},
    "Macao": {"cityId": 59, "cityName": "Macau"},
    "曼谷": {"cityId": 359, "cityName": "Bangkok"},
    "Bangkok": {"cityId": 359, "cityName": "Bangkok"},
    "清邁": {"cityId": 623, "cityName": "Chiang Mai"},
    "Chiang Mai": {"cityId": 623, "cityName": "Chiang Mai"},
    "普吉島": {"cityId": 725, "cityName": "Phuket"},
    "Phuket": {"cityId": 725, "cityName": "Phuket"},
    "新加坡": {"cityId": 73, "cityName": "Singapore"},
    "Singapore": {"cityId": 73, "cityName": "Singapore"},
    "吉隆坡": {"cityId": 315, "cityName": "Kuala Lumpur"},
    "Kuala Lumpur": {"cityId": 315, "cityName": "Kuala Lumpur"},
    "峇里島": {"cityId": 723, "cityName": "Bali"},
    "巴厘島": {"cityId": 723, "cityName": "Bali"},
    "Bali": {"cityId": 723, "cityName": "Bali"},
    "胡志明市": {"cityId": 301, "cityName": "Ho Chi Minh City"},
    "Ho Chi Minh": {"cityId": 301, "cityName": "Ho Chi Minh City"},
    "河內": {"cityId": 300, "cityName": "Hanoi"},
    "Hanoi": {"cityId": 300, "cityName": "Hanoi"},
    "峴港": {"cityId": 1356, "cityName": "Da Nang"},
    "Da Nang": {"cityId": 1356, "cityName": "Da Nang"},
    "倫敦": {"cityId": 338, "cityName": "London"},
    "London": {"cityId": 338, "cityName": "London"},
    "巴黎": {"cityId": 192, "cityName": "Paris"},
    "Paris": {"cityId": 192, "cityName": "Paris"},
    "雪梨": {"cityId": 501, "cityName": "Sydney"},
    "Sydney": {"cityId": 501, "cityName": "Sydney"},
    "紐約": {"cityId": 633, "cityName": "New York"},
    "New York": {"cityId": 633, "cityName": "New York"},
}
NORMALIZED_CITY_OPTIONS = {
    "".join(alias.casefold().split()): options
    for alias, options in CITY_OPTIONS.items()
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
    normalized_city = "".join(city.casefold().split())
    city_options = NORMALIZED_CITY_OPTIONS.get(normalized_city)
    if not city_options:
        return 0, f"目前城市對照表尚未支援「{city}」，請輸入支援的城市名稱。"

    token = _setting("APIFY_API_TOKEN")
    if not token:
        return 0, "請設定 APIFY_API_TOKEN 才能啟動 Trip.com 即時爬蟲。"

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
