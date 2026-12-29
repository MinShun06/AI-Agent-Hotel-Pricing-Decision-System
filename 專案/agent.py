import os
import socket
from urllib.parse import urlparse

import requests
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
    if isinstance(value, str):
        value = value.strip()
    if not value:
        value = os.getenv(name)
        if isinstance(value, str):
            value = value.strip()
    if not value:
        value = default
        if isinstance(value, str):
            value = value.strip()
    return value


def _create_client(api_key, base_url):
    return {
        "url": f"{base_url.rstrip('/')}/chat/completions",
        "headers": {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
    }


def _request_ai(messages, temperature):
    api_key = _setting("NKUST_API_KEY")
    try:
        if not api_key:
            raise RuntimeError("請設定 NKUST_API_KEY 才能使用高科 iAI。")
        base_url = _setting(
            "NKUST_BASE_URL",
            "https://www.iai.nkust.edu.tw/aihub/v1",
        )
        model = _setting("NKUST_MODEL", "Furen-std")
        print("[AI URL]", repr(base_url), flush=True)
        print("[AI Model]", repr(model), flush=True)
        try:
            host = urlparse(base_url).hostname
            print("[AI DNS]", socket.getaddrinfo(host, 443), flush=True)
        except Exception as dns_error:
            print(
                f"[AI DNS] {type(dns_error).__name__}: {dns_error}",
                flush=True,
            )

        request = _create_client(api_key, base_url)
        resp = requests.post(
            request["url"],
            headers=request["headers"],
            json={
                "model": model,
                "messages": messages,
                "temperature": temperature,
                "max_tokens": 2048,
            },
            timeout=(10, 60),
        )
        resp.raise_for_status()
        result = resp.json()["choices"][0]["message"]["content"].strip()
        if not result:
            raise RuntimeError("高科 iAI 回傳空白內容。")
        return result
    except Exception as e:
        safe_error = str(e)
        cause = e.__cause__
        safe_cause = str(cause) if cause is not None else "None"
        if api_key:
            safe_error = safe_error.replace(api_key, "[REDACTED]")
            safe_cause = safe_cause.replace(api_key, "[REDACTED]")
        print(f"[AI Error] {type(e).__name__}: {safe_error}", flush=True)
        print(f"[AI Cause] {type(e.__cause__).__name__}: {safe_cause}", flush=True)
        return None


def _number(value):
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _latest_candidates(hotels):
    latest_by_name = {}
    for hotel in hotels:
        name = (hotel.get("title") or hotel.get("hotel_name") or "").strip()
        if not name:
            continue
        key = name.casefold()
        timestamp = str(hotel.get("scraped_at") or "")
        current = latest_by_name.get(key)
        if current is None or timestamp > str(current.get("scraped_at") or ""):
            normalized = dict(hotel)
            normalized["title"] = name
            latest_by_name[key] = normalized

    return sorted(
        latest_by_name.values(),
        key=lambda hotel: (
            -(_number(hotel.get("rating")) or 0),
            _number(hotel.get("price")) if _number(hotel.get("price")) is not None else float("inf"),
        ),
    )


def _price_label(value):
    number = _number(value)
    return f"TWD {number:,.0f}" if number is not None else "未提供"


def _rule_based_hotel_analysis(hotels):
    intro = "*(目前 AI 服務逾時，以下為系統自動運算之即時推薦結果)*"
    rows = [
        "| 飯店 | 價格 (TWD) | 評分 | 房型 | 地點 |",
        "| --- | ---: | ---: | --- | --- |",
    ]
    for hotel in hotels:
        rows.append(
            f"| {hotel.get('title') or '未命名飯店'} | "
            f"{_price_label(hotel.get('price')).replace('TWD ', '')} | "
            f"{hotel.get('rating') if hotel.get('rating') is not None else '未提供'} | "
            f"{hotel.get('room_name') or '未提供'} | {hotel.get('location') or '未提供'} |"
        )

    ranked = []
    for hotel in hotels:
        price = _number(hotel.get("price"))
        rating = _number(hotel.get("rating"))
        score = price / rating if price is not None and rating is not None and rating > 0 else float("inf")
        ranked.append((score, hotel))
    ranked.sort(key=lambda result: result[0])

    reasons = ["", "### 前 3 名 CP 值推薦", "CP 指標以價格除以評分估算，數值越低代表每分評價的花費越低。"]
    for index, (score, hotel) in enumerate(ranked[:3], start=1):
        price = _number(hotel.get("price"))
        rating = _number(hotel.get("rating"))
        if score == float("inf"):
            reason = "價格或評分資料不足，列為參考候選。"
        else:
            reason = (
                f"價格 {_price_label(price)}、評分 {rating:g}，"
                f"價格/評分約 {score:,.1f}，在候選中相對划算。"
            )
        reasons.append(f"{index}. **{hotel.get('title') or '未命名飯店'}**：{reason}")
    return f"{intro}\n\n" + "\n".join(rows + reasons)


def _rule_based_watchlist_analysis(stats):
    intro = "*(目前 AI 服務逾時，以下為系統自動運算之即時推薦結果)*"
    rows = [
        "| 飯店 | 最新價 | 歷史最低 | 歷史最高 | 歷史平均 | 目標價 |",
        "| --- | ---: | ---: | ---: | ---: | ---: |",
    ]
    for item in stats:
        rows.append(
            f"| {item['name']} | {_price_label(item['latest'])} | {_price_label(item['lowest'])} | "
            f"{_price_label(item['highest'])} | {_price_label(item['average'])} | "
            f"{_price_label(item['target'])} |"
        )

    def rank_key(item):
        current = item["latest"]
        average = item["average"]
        target = item["target"]
        target_met = target is not None and current is not None and current <= target
        relative_price = current / average if current is not None and average else float("inf")
        return (not target_met, relative_price, current if current is not None else float("inf"))

    ranked = sorted(stats, key=rank_key)
    reasons = ["", "### 系統價格建議"]
    for index, item in enumerate(ranked[:3], start=1):
        current = item["latest"]
        target = item["target"]
        average = item["average"]
        if current is None:
            reason = "缺少最新價格，建議先觀望並更新價格資料。"
        elif target is not None and current <= target:
            reason = f"目前價已達目標價（{_price_label(target)}），可優先考慮下單。"
        elif average is not None and current < average:
            reason = "目前價低於歷史平均，可考慮下單。"
        else:
            reason = "目前價未低於目標價或歷史平均，建議觀望。"
        reasons.append(f"{index}. **{item['name']}**：{reason}")
    return f"{intro}\n\n" + "\n".join(rows + reasons)


def run_hotel_agent(user_prompt, max_price=3000, min_rating=7.5, city="台北"):
    """使用高科 iAI 分析 Supabase 中符合條件的飯店。"""
    hotels = fetch_hotels_from_db(max_price, min_rating, city=city)
    if not hotels:
        return {
            "analysis": f"目前在「{city}」沒有符合預算與評分條件的飯店，請調整篩選條件或先載入該城市的飯店資料。",
            "hotels": [],
        }

    hotels = _latest_candidates(hotels)
    if not hotels:
        return {
            "analysis": f"目前在「{city}」沒有可用的飯店資料，請先載入該城市的飯店資料。",
            "hotels": [],
        }
    prompt_hotels = hotels[:10]
    hotels_str = "\n".join(
        f"{hotel['title']} | {_price_label(hotel.get('price'))} | 評分 {hotel.get('rating', '未知')} | "
        f"房型 {hotel.get('room_name') or '未提供'} | 地點 {hotel.get('location') or '未提供'}"
        for hotel in prompt_hotels
    )
    user_input = (
        f"城市：{city}\n需求：{user_prompt}\n候選飯店：\n{hotels_str}"
    )
    messages = [
        {
            "role": "system",
            "content": (
                "全程使用台灣繁體中文，扮演專業的訂房價格分析顧問。請依以下順序輸出："
                "1. 先用簡潔的 Markdown 表格列出所有候選飯店（欄位：飯店名稱、價格 TWD、評分、"
                "房型、地點、重要限制如無窗/無浴缸/晚入住）。"
                "2. 列出前三名推薦，明確結合使用者需求說明推薦理由、價差與 CP 值優勢"
                "（可計算每分評價花費），並提醒可能的缺點或注意事項。"
                "3. 最後用一句話給出「直接下單首選」結論。"
                "嚴格限制：只能使用提供的候選資料，未提供的欄位填「未提供」，"
                "不要自行編造設施、距離或優惠資訊。"
            ),
        },
        {"role": "user", "content": user_input},
    ]
    analysis = _request_ai(messages, temperature=0.3)
    if analysis is None:
        analysis = _rule_based_hotel_analysis(hotels)

    return {
        "analysis": analysis,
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
    stats = []
    for item in watchlist_items:
        name = item.get("hotel_name") or "未命名飯店"
        prices = history_by_name.get(name, [])
        target_price = item.get("target_price")
        if prices:
            latest = max(prices, key=lambda point: point[0])[1]
            values = [price for _, price in prices]
            lowest = min(values)
            highest = max(values)
            average = sum(values) / len(values)
        else:
            latest = lowest = highest = average = None

        stats.append({
            "name": name,
            "latest": latest,
            "lowest": lowest,
            "highest": highest,
            "average": average,
            "target": _number(target_price),
        })
        target_summary = f"{_price_label(target_price)}" if target_price is not None else "未設定"
        summaries.append(
            f"{name} | 最新 {_price_label(latest)} | 最低 {_price_label(lowest)} | "
            f"最高 {_price_label(highest)} | 平均 {_price_label(average)} | 目標 {target_summary}"
        )

    messages = [
        {
            "role": "system",
            "content": (
                "全程使用台灣繁體中文。直接輸出簡潔 Markdown 表格與前三名推薦；"
                "指出最新價是否低於目標價或歷史均價，並簡述下單或觀望理由。"
            ),
        },
        {
            "role": "user",
            "content": f"目標：{user_goal or '依價格與歷史均價比較'}\n飯店：\n{chr(10).join(summaries)}",
        },
    ]
    analysis = _request_ai(messages, temperature=0.2)
    if analysis is None:
        return _rule_based_watchlist_analysis(stats)
    return analysis


if __name__ == "__main__":
    user_query = "我想找平價且評價不錯的飯店，預算要在 3000 元以下，請幫我分析哪幾間最划算？"
    result = run_hotel_agent(user_query, max_price=3000, min_rating=8.0)
    print(result["analysis"])