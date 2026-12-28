import os
import re
from datetime import datetime, timezone

import streamlit as st
from dotenv import load_dotenv
from supabase import create_client

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
load_dotenv(os.path.join(PROJECT_ROOT, ".env"))


def _setting(name, default=None):
    try:
        value = st.secrets.get(name)
    except Exception:
        value = None
    return value or os.getenv(name) or default


def _get_client():
    url = _setting("SUPABASE_URL")
    key = _setting("SUPABASE_KEY")
    if not url or not key:
        raise RuntimeError("請設定 SUPABASE_URL 與 SUPABASE_KEY。")
    return create_client(url, key)


def _number(value):
    if isinstance(value, dict):
        value = value.get("amount", value.get("value"))
    if value is None or value == "":
        return None
    if isinstance(value, (int, float)):
        return float(value)
    match = re.search(r"-?\d[\d,]*(?:\.\d+)?", str(value))
    return float(match.group().replace(",", "")) if match else None


def _integer(value):
    return int(round(float(value))) if value is not None else None


def _first(data, *keys, default=None):
    for key in keys:
        if data.get(key) is not None:
            return data[key]
    return default


def init_db():
    """Supabase 資料表由專案管理者預先建立。"""


def save_hotels(hotel_list, city="台北"):
    city = city.strip() or "台北"
    exchange_rate = float(_setting("USD_TO_TWD", "32"))
    scraped_at = datetime.now(timezone.utc).isoformat()
    records = []

    for hotel in hotel_list:
        name = _first(hotel, "name", "title")
        if not name:
            continue

        currency = str(_first(hotel, "currency", default="TWD")).upper()
        price = _number(_first(hotel, "price", "totalPrice", "total_price"))
        total_price = _number(_first(hotel, "totalPrice", "total_price"))
        if currency == "USD":
            price = price * exchange_rate if price is not None else None
            total_price = total_price * exchange_rate if total_price is not None else None
            currency = "TWD"

        records.append({
            "hotel_id": _first(hotel, "hotelId", "hotel_id", default=str(name)),
            "name": str(name),
            "city": _first(hotel, "city", default=city),
            "price": _integer(price),
            "total_price": _integer(total_price if total_price is not None else price),
            "currency": currency,
            "rating": _number(_first(hotel, "rating")),
            "rating_text": _first(hotel, "ratingText", "rating_text"),
            "review_count": _integer(_number(_first(hotel, "reviewCount", "review_count"))),
            "star": _integer(_number(_first(hotel, "star"))),
            "room_name": _first(hotel, "roomName", "room_name"),
            "location": _first(hotel, "location"),
            "check_in": _first(hotel, "checkIn", "check_in"),
            "check_out": _first(hotel, "checkOut", "check_out"),
            "url": _first(hotel, "url"),
            "scraped_at": _first(hotel, "scraped_at", default=scraped_at),
        })

    if not records:
        return 0
    response = _get_client().table("hotel_prices").insert(records).execute()
    return len(response.data or records)


def fetch_hotels_from_db(max_price=None, min_rating=None, city="台北"):
    response = (
        _get_client()
        .table("hotel_prices")
        .select(
            "hotel_id,name,city,price,total_price,currency,rating,rating_text,"
            "review_count,star,room_name,location,check_in,check_out,url,scraped_at"
        )
        .eq("city", city)
        .order("scraped_at", desc=True)
        .execute()
    )

    hotels = []
    seen = set()
    for row in response.data or []:
        hotel_id = row.get("hotel_id") or row.get("name")
        if hotel_id in seen:
            continue
        seen.add(hotel_id)
        price = _number(row.get("price"))
        rating = _number(row.get("rating"))
        if max_price is not None and (price is None or price > max_price):
            continue
        if min_rating is not None and (rating is None or rating < min_rating):
            continue
        hotels.append({
            "title": row.get("name"),
            "price": price,
            "rating": rating,
            "room_name": row.get("room_name"),
            "location": row.get("location"),
            "url": row.get("url"),
            "scraped_at": row.get("scraped_at"),
            "currency": row.get("currency"),
        })
    return hotels


def fetch_price_history(city="台北", hotel_name=None):
    query = (
        _get_client()
        .table("hotel_prices")
        .select("name,price,currency,scraped_at")
        .eq("city", city)
        .order("scraped_at")
    )
    if hotel_name:
        query = query.eq("name", hotel_name)
    response = query.execute()
    return [
        {
            "name": row.get("name"),
            "price": _number(row.get("price")),
            "currency": row.get("currency"),
            "scraped_at": row.get("scraped_at"),
        }
        for row in response.data or []
    ]


def get_watchlist(city: str | None = None) -> list[dict]:
    query = _get_client().table("watchlist").select("id,city,hotel_name,target_price,created_at")
    if city:
        query = query.eq("city", city.strip())
    response = query.order("created_at").execute()
    return response.data or []


def add_to_watchlist(
    city: str,
    hotel_name: str,
    target_price: int | None = None,
) -> tuple[bool, str]:
    city = city.strip()
    hotel_name = hotel_name.strip()
    if not city or not hotel_name:
        return False, "城市與飯店名稱不可空白。"

    client = _get_client()
    existing = (
        client.table("watchlist")
        .select("hotel_name")
        .eq("city", city)
        .execute()
        .data
        or []
    )
    normalized_name = hotel_name.casefold()
    if any((item.get("hotel_name") or "").strip().casefold() == normalized_name for item in existing):
        return False, "這間飯店已在目前城市的追蹤清單中。"
    if len(existing) >= 3:
        return False, "每個城市最多追蹤 3 家飯店。"

    client.table("watchlist").insert({
        "city": city,
        "hotel_name": hotel_name,
        "target_price": _integer(target_price),
    }).execute()
    return True, "已加入追蹤"


def remove_from_watchlist(item_id: int) -> None:
    _get_client().table("watchlist").delete().eq("id", item_id).execute()


def get_hotels_price_history(
    hotel_names: list[str],
    city: str | None = None,
) -> list[dict]:
    names = list(dict.fromkeys(name.strip() for name in hotel_names if name.strip()))
    if not names:
        return []

    query = (
        _get_client()
        .table("hotel_prices")
        .select("name,city,price,currency,scraped_at")
        .in_("name", names)
    )
    if city:
        query = query.eq("city", city.strip())
    response = query.order("scraped_at").execute()
    return [
        {
            "name": row.get("name"),
            "city": row.get("city"),
            "price": _number(row.get("price")),
            "currency": row.get("currency"),
            "scraped_at": row.get("scraped_at"),
        }
        for row in response.data or []
    ]