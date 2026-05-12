import base64
import json
import re
import urllib.parse
import os
from dotenv import load_dotenv
from aiogram.types import ReplyKeyboardMarkup, KeyboardButton, InlineKeyboardMarkup, InlineKeyboardButton, WebAppInfo

load_dotenv()

HTML_TEMPLATE = None

def load_html_template():
    global HTML_TEMPLATE
    try:
        with open("webapp_map.html", "r", encoding="utf-8") as f:
            HTML_TEMPLATE = f.read()
    except FileNotFoundError:
        print("Error: webapp_map.html not found!")
        HTML_TEMPLATE = ""


def minify_html(html: str) -> str:
    if not html: return ""
    html = re.sub(r'>\s+<', '><', html)
    html = re.sub(r'\s+', ' ', html)
    return html.strip()


load_html_template()


def generate_webapp_url(csrf_token: str, events: list = None) -> str:
    if not HTML_TEMPLATE:
        load_html_template()
        if not HTML_TEMPLATE:
            return ""

    html = HTML_TEMPLATE

    html = html.replace("{{CSRF_TOKEN}}", csrf_token)
    events_json = json.dumps(events if events else [], ensure_ascii=False)
    html = html.replace("{{EVENTS_DATA}}", events_json)

    html = minify_html(html)

    try:

        encoded_html = base64.b64encode(html.encode("utf-8")).decode("utf-8")
        base64_url = f"data:text/html;base64,{encoded_html}"

        if len(base64_url) <= 2048:
            return base64_url

        else:
            worker_url = os.getenv("WORKER_URL", "https://tiny-cake-fd70.yaroslav-shavilov.workers.dev/")
            return f"{worker_url}?d={urllib.parse.quote(encoded_html)}"
        
    except Exception as e:
        print(f"Error encoding: {e}")
        return ""


def location_method_keyboard():
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="📍 Надіслати локацію")],
            [KeyboardButton(text="✍️ Ввести адресу")],
            [KeyboardButton(text="🗺 Відкрити карту")]
        ],
        resize_keyboard=True,
        one_time_keyboard=True
    )


def location_keyboard():
    return ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text="📍 Надіслати локацію", request_location=True)]],
        resize_keyboard=True,
        # one_time_keyboard=True
    )


def weather_options_keyboard():
    return ReplyKeyboardMarkup(
        keyboard=[
            [
                KeyboardButton(text="☀️ Сонячно"),
                KeyboardButton(text="☁️ Хмарно")
            ]
        ],
        resize_keyboard=True,
        one_time_keyboard=True
    )


def radius_keyboard():
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="0.5"), KeyboardButton(text="1")],
            [KeyboardButton(text="3"), KeyboardButton(text="5")]
        ],
        resize_keyboard=True,
        one_time_keyboard=True
    )


def webapp_keyboard(url: str):
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="🗺 Відкрити карту", web_app=WebAppInfo(url=url))]
        ],
        resize_keyboard=True,
        one_time_keyboard=True
    )


def view_events_keyboard(url: str):
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="🗺 Показати на карті", web_app=WebAppInfo(url=url))]
        ]
    )


def pagination_keyboard(url: str, page: int, has_more: bool):
    buttons = []

    buttons.append([InlineKeyboardButton(text="🗺 Карта результатів", web_app=WebAppInfo(url=url))])
    
    nav_row = []
    if page > 1:
        nav_row.append(InlineKeyboardButton(text="⬅️ Назад", callback_data=f"page_{page-1}"))
    if has_more:
        nav_row.append(InlineKeyboardButton(text="Далі ➡️", callback_data=f"page_{page+1}"))
    
    if nav_row:
        buttons.append(nav_row)
        
    return InlineKeyboardMarkup(inline_keyboard=buttons)