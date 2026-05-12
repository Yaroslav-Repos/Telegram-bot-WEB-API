
import asyncio
import json
import secrets
from datetime import datetime, timedelta
from aiogram import Bot, Dispatcher, types, F
from aiogram.fsm.context import FSMContext
from aiogram.fsm.storage.memory import MemoryStorage
from crud import create_event, get_events_near, delete_old_events
from states import AddEvent, FindEvent
from keyboards import location_method_keyboard, location_keyboard, radius_keyboard, webapp_keyboard, view_events_keyboard, generate_webapp_url, pagination_keyboard, weather_options_keyboard
from google_maps import geocode_address, reverse_geocode
from models import Event
from db import init_db
import logging
from aiogram.types import BotCommand
from aiogram.filters import Command
from aiogram.types import ReplyKeyboardRemove, InlineKeyboardMarkup, InlineKeyboardButton
import os
from dotenv import load_dotenv

load_dotenv()

TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
bot = Bot(token=TOKEN)
dp = Dispatcher(storage=MemoryStorage())

@dp.message(Command("start"))
async def cmd_start(message: types.Message, state: FSMContext):
    await clear_previous_kb(state, message.chat.id, message.bot)
    await state.clear()
    await message.answer("🏠 Головне меню. Оберіть команду в меню або введіть /add чи /find.\n Для очищення введіть: /clear", 
                         reply_markup=ReplyKeyboardRemove())


@dp.message(Command("clear"))
async def cmd_clear(message: types.Message, state: FSMContext):
    await clear_previous_kb(state, message.chat.id, message.bot)
    await state.clear() 
    await message.answer("🧹 Діалог очищено, введення скинуті, кнопки прибрані.", 
                         reply_markup=ReplyKeyboardRemove())


@dp.message(Command("add"))
async def add_start(message: types.Message, state: FSMContext):
    await clear_previous_kb(state, message.chat.id, message.bot)
    await state.clear()
    await state.set_state(AddEvent.choosing_location_method)
    await message.answer("Оберіть спосіб вибору локації", reply_markup=location_method_keyboard())


@dp.message(Command("find"))
async def find_start(message: types.Message, state: FSMContext):
    await clear_previous_kb(state, message.chat.id, message.bot)
    await state.clear()
    await state.set_state(FindEvent.choosing_location_method)
    await message.answer("Оберіть спосіб вибору локації", reply_markup=location_method_keyboard())


"_________________ADD______________________________"


@dp.message(AddEvent.choosing_location_method)
async def add_location_method(message: types.Message, state: FSMContext):

    await clear_previous_kb(state, message.chat.id, message.bot)

    if not message.text:
        await message.answer("⚠️ Будь ласка, використовуйте кнопки для вводу.", reply_markup=location_method_keyboard())
        return

    if message.text == "📍 Надіслати локацію":
        await state.set_state(AddEvent.waiting_for_location)
        await message.answer("Надішліть вашу локацію", reply_markup=location_keyboard())

    elif message.text == "✍️ Ввести адресу":
        await state.set_state(AddEvent.waiting_for_address)
        await message.answer("Введіть адресу вручну", reply_markup=types.ReplyKeyboardRemove())

    elif message.text == "🗺 Відкрити карту":

        csrf_token = secrets.token_urlsafe(16)
        await state.update_data(csrf_token=csrf_token)

        url = generate_webapp_url(csrf_token)
        await state.set_state(AddEvent.waiting_for_address)
        await message.answer("Відкрийте карту для вибору локації", reply_markup=webapp_keyboard(url))

    else:

        await message.answer("⚠️ Будь ласка, виберіть один з варіантів на клавіатурі.", reply_markup=location_method_keyboard())



@dp.message(AddEvent.waiting_for_location, F.location)
async def add_location(message: types.Message, state: FSMContext):

    await clear_previous_kb(state, message.chat.id, message.bot)

    lat = message.location.latitude
    lng = message.location.longitude
    try:
        address = await reverse_geocode(lat, lng) or f"Координати: {lat}, {lng}"
    except Exception as e:
        address = f"Координати: {lat}, {lng}"

    await state.update_data(lat=lat, lng=lng, address=address)
    await state.set_state(AddEvent.waiting_for_title)

    await message.answer(
        f"📍 <b>Локацію підтверджено:</b>\n{address}\n\n"
        f"Тепер оберіть варіант погоди",
        reply_markup=weather_options_keyboard(),
        parse_mode="HTML"
    )


@dp.message(AddEvent.waiting_for_address, F.web_app_data)
async def add_address_webapp(message: types.Message, state: FSMContext):

    await clear_previous_kb(state, message.chat.id, message.bot)

    state_data = await state.get_data()
    
    try:
        data = json.loads(message.web_app_data.data)
    except (ValueError, TypeError):
        await message.answer("❌ Помилка обробки даних з карти.")
        return

    if data.get("csrf") != state_data.get("csrf_token"):
        await message.answer("❌ Сесія застаріла або невірна. Спробуйте ще раз через /add", reply_markup=types.ReplyKeyboardRemove())
        return

    lat, lng, address = None, None, None

    if "lat" in data and "lng" in data:
        lat, lng = data["lat"], data["lng"]
        address = data.get("address") or await reverse_geocode(lat, lng)

    elif "address" in data and data["address"]:
        result = await geocode_address(data["address"])
        if not result:
            await message.answer("❌ Адресу не знайдено. Спробуйте вказати точніше або тицьнути на карту.")
            return
        lat, lng = result["lat"], result["lng"]
        address = result["address"]

    if lat is None or lng is None:
        await message.answer("❌ Не вдалося визначити координати. Оберіть точку на карті.")
        return

    await state.update_data(lat=lat, lng=lng, address=address)
    await state.set_state(AddEvent.waiting_for_title)
    
    await message.answer(
        f"📍 <b>Локацію підтверджено:</b>\n{address}\n\n"
        f"Тепер оберіть варіант погоди",
        reply_markup=weather_options_keyboard(),
        parse_mode="HTML"
    )


@dp.message(AddEvent.waiting_for_address, F.text)
async def add_address_text(message: types.Message, state: FSMContext):

    await clear_previous_kb(state, message.chat.id, message.bot)

    if not message.text or len(message.text) < 3:
        await message.answer("⚠️ Будь ласка, введіть коректну назву міста або адресу.")
        return

    result = await geocode_address(message.text)
    
    if not result or not result.get("lat") or not result.get("lng"):
        await message.answer(
            "❌ <b>Адресу не знайдено.</b>\n"
            "Спробуйте вказати місто та вулицю або скористайтеся картою 🗺",
            parse_mode="HTML"
        )
        return

    lat = result["lat"]
    lng = result["lng"]
    address = result.get("address", message.text)

    await state.update_data(lat=lat, lng=lng, address=address)
    await state.set_state(AddEvent.waiting_for_title)

    await message.answer(
        f"✅ <b>Знайдено:</b>\n{address}\n\n"
        f"Тепер оберіть варіант погоди",
        reply_markup=weather_options_keyboard(),
        parse_mode="HTML"
    )


@dp.message(AddEvent.waiting_for_title)
async def add_title(message: types.Message, state: FSMContext):

    await clear_previous_kb(state, message.chat.id, message.bot)

    valid_options = ["☀️ Сонячно", "☁️ Хмарно"]
    
    incoming_text = message.text.strip() if message.text else ""
    
    if incoming_text not in valid_options:
        await message.answer(
            "⚠️ Будь ласка, оберіть один з варіантів на клавіатурі:",
            reply_markup=weather_options_keyboard()
        )
        return

    await state.update_data(title=incoming_text)
    await state.set_state(AddEvent.waiting_for_description)
    
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="Пропустити опис ⏩", callback_data="skip_description")]
    ])
    
    sent_msg = await message.answer(
        f"Обрано: <b>{incoming_text}</b>\n\nТепер введіть короткий опис (до 10 слів):",
        reply_markup=kb,
        parse_mode="HTML"
    )
    await state.update_data(msg_to_edit=sent_msg.message_id)


@dp.callback_query(F.data == "skip_description", AddEvent.waiting_for_description)
async def skip_description(callback: types.CallbackQuery, state: FSMContext):

    await state.update_data(description="-")
    
    await state.set_state(AddEvent.waiting_for_time)
    
    await callback.message.edit_text(
        "Опис пропущено. Тепер введіть час у форматі <code>ГГ:ХХ</code> "
        "(на сьогодні) або <code>РРРР-ММ-ДД ГГ:ХХ</code>", 
        parse_mode="HTML"
    )
    
    await callback.answer()


@dp.callback_query(F.data == "skip_description")
async def skip_description_invalid_state(callback: types.CallbackQuery):
    await callback.answer("⚠️ Ця кнопка вже неактивна.", show_alert=True)


@dp.message(AddEvent.waiting_for_description, F.text)
async def add_description(message: types.Message, state: FSMContext):

    await clear_previous_kb(state, message.chat.id, message.bot)

    words = message.text.split()
    short_desc = " ".join(words[:10])
    
    if len(words) > 10:
        short_desc += "..."

    await state.update_data(description=short_desc)
    await state.set_state(AddEvent.waiting_for_time)
    
    await message.answer(
        f"Опис збережено: <i>{short_desc}</i>\n\nТепер введіть час у форматі <code>ГГ:ХХ</code> (на сьогодні) або <code>РРРР-ММ-ДД ГГ:ХХ</code>",
        parse_mode="HTML"
    )

@dp.message(AddEvent.waiting_for_description)
async def add_description_invalid(message: types.Message, state: FSMContext):
    await clear_previous_kb(state, message.chat.id, message.bot)
    
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="Пропустити опис ⏩", callback_data="skip_description")]
    ])
    
    sent_msg = await message.answer(
        "⚠️ Будь ласка, надішліть саме <b>текстовий опис</b> або натисніть кнопку нижче:",
        reply_markup=kb,
        parse_mode="HTML"
    )

    await state.update_data(msg_to_edit=sent_msg.message_id)

@dp.message(AddEvent.waiting_for_time)
async def add_time(message: types.Message, state: FSMContext):

    await clear_previous_kb(state, message.chat.id, message.bot)

    if not message.text:
        await message.answer("⚠️ Будь ласка, введіть час текстом (наприклад, <code>18:30</code>)", parse_mode="HTML")
        return

    input_time = message.text.strip()
    now = datetime.now()
    event_time = None

    try:
        if len(input_time) == 5 and ":" in input_time:
            event_time = datetime.strptime(f"{now.date()} {input_time}", "%Y-%m-%d %H:%M")        
        else:
            event_time = datetime.strptime(input_time, "%Y-%m-%d %H:%M")
            
    except ValueError:
        await message.answer(
            "❌ <b>Невірний формат!</b>\n\n"
            "Приклади:\n"
            "• <code>14:00</code> (на сьогодні)\n"
            "• <code>2024-06-15 12:30</code> (на конкретну дату)", 
            parse_mode="HTML"
        )
        return


    if event_time < (now - timedelta(minutes=240)):
        await message.answer("❌ Не можна додавати неактуальну інформацію (більше 4 годин).")
        return
    
    if event_time > (now + timedelta(days=3)):
        await message.answer("❌ Дата занадто далека. Максимум — 3 дні наперед.")
        return

    data = await state.get_data()
    
    if "lat" not in data or "lng" not in data:
        await message.answer("❌ Сталася помилка: дані локації втрачено. Почніть спочатку через /add.")
        await state.clear()
        return

    try:
        event = Event(
            user_id=message.from_user.id,
            lat=data["lat"],
            lng=data["lng"],
            address=data.get("address", "Адреса не вказана"),
            title=data.get("title", "Подія без назви"),
            description=data.get("description", "-"),
            event_time=event_time
        )
        
        await create_event(event)
        
        await message.answer(
            f"✅ <b>Погоду успішно додано!</b>\n"
            f"⎯⎯⎯⎯⎯⎯⎯⎯⎯⎯⎯⎯⎯⎯⎯⎯⎯⎯\n"
            f"🏷 <b>{event.title}</b>\n"
            f"📍 {event.address}\n"
            f"📅 {event_time.strftime('%d.%m.%Y %H:%M')}\n"
            f"📝 {event.description}",
            reply_markup=ReplyKeyboardRemove(),
            parse_mode="HTML"
        )
        await state.clear()

    except Exception as e:
        await message.answer("❌ Помилка при збереженні в базу даних.")


"____________________________FIND______________________________"


@dp.message(FindEvent.choosing_location_method)
async def find_location_method(message: types.Message, state: FSMContext):

    await clear_previous_kb(state, message.chat.id, message.bot)

    if not message.text:
        await message.answer("⚠️ Будь ласка, використовуйте кнопки для вводу.", reply_markup=location_method_keyboard())
        return

    if message.text == "📍 Надіслати локацію":
        await state.set_state(FindEvent.waiting_for_location)
        await message.answer("Надішліть вашу локацію", reply_markup=location_keyboard())

    elif message.text == "✍️ Ввести адресу":
        await state.set_state(FindEvent.waiting_for_address)
        await message.answer("Введіть адресу вручну", reply_markup=types.ReplyKeyboardRemove())

    elif message.text == "🗺 Відкрити карту":

        csrf_token = secrets.token_urlsafe(16)
        await state.update_data(csrf_token=csrf_token)
        url = generate_webapp_url(csrf_token)
        await state.set_state(FindEvent.waiting_for_address)
        await message.answer("Відкрийте карту для вибору локації", reply_markup=webapp_keyboard(url))

    else:

        await message.answer("⚠️ Будь ласка, виберіть один з варіантів на клавіатурі.", reply_markup=location_method_keyboard())


@dp.message(FindEvent.waiting_for_location, F.location)
async def find_location(message: types.Message, state: FSMContext):

    await clear_previous_kb(state, message.chat.id, message.bot)

    lat = message.location.latitude
    lng = message.location.longitude

    try:
        address = await reverse_geocode(lat, lng) or f"Координати: {lat}, {lng}"
    except Exception as e:
        address = f"Координати: {lat}, {lng}"

    await state.update_data(lat=lat, lng=lng)
    await state.set_state(FindEvent.waiting_for_radius)
    await message.answer(
        f"📍 <b>Локацію підтверджено:</b>\n{address}\n\n"
        f"Введіть радіус (км) у якому хочете дізнатися погоду",
        reply_markup=radius_keyboard(),
        parse_mode="HTML"
    )


@dp.message(FindEvent.waiting_for_address, F.web_app_data)
async def find_address_webapp(message: types.Message, state: FSMContext):

    await clear_previous_kb(state, message.chat.id, message.bot)

    state_data = await state.get_data()

    try:
        data = json.loads(message.web_app_data.data)
    except (ValueError, TypeError):
        await message.answer("❌ Помилка обробки даних з карти.")
        return

    if data.get("csrf") != state_data.get("csrf_token"):
        await message.answer("❌ Невірний токен", reply_markup=types.ReplyKeyboardRemove())
        return
    
    lat, lng, address = None, None, None
    
    if "lat" in data and "lng" in data:
        lat, lng = data["lat"], data["lng"]
        address = data.get("address") or await reverse_geocode(lat, lng)

    elif "address" in data and data["address"]:
        result = await geocode_address(data["address"])
        if not result:
            await message.answer("❌ Адресу не знайдено. Спробуйте вказати точніше або тицьнути на карту.")
            return
        lat, lng = result["lat"], result["lng"]
        address = result["address"]

    if lat is None or lng is None:
        await message.answer("❌ Не вдалося визначити координати. Оберіть точку на карті.")
        return
        
    await state.update_data(lat=lat, lng=lng)
    await state.set_state(FindEvent.waiting_for_radius)
    
    await message.answer(
        f"📍 <b>Локацію підтверджено:</b>\n{address}\n\n"
        f"Введіть радіус (км) у якому хочете дізнатися погоду",
        reply_markup=radius_keyboard(),
        parse_mode="HTML"
    )



@dp.message(FindEvent.waiting_for_address, F.text)
async def find_address_text(message: types.Message, state: FSMContext):

    await clear_previous_kb(state, message.chat.id, message.bot)

    if not message.text or len(message.text) < 3:
        await message.answer("⚠️ Будь ласка, введіть коректну назву міста або адресу.")
        return

    result = await geocode_address(message.text)

    if not result or not result.get("lat") or not result.get("lng"):
        await message.answer(
            "❌ <b>Адресу не знайдено.</b>\n"
            "Спробуйте вказати місто та вулицю або скористайтеся картою 🗺",
            parse_mode="HTML"
        )
        return

    lat = result["lat"]
    lng = result["lng"]
    address = result.get("address", message.text)

    await state.update_data(lat=lat, lng=lng)
    await state.set_state(FindEvent.waiting_for_radius)
    await message.answer(
        f"📍 <b>Локацію підтверджено:</b>\n{address}\n\n"
        f"Введіть радіус (км) у якому хочете дізнатися погоду",
        reply_markup=radius_keyboard(),
        parse_mode="HTML"
    )


@dp.message(FindEvent.waiting_for_radius)
async def handle_radius_input(message: types.Message, state: FSMContext):

    await clear_previous_kb(state, message.chat.id, message.bot)

    try:

        raw_text = message.text.strip().replace(",", ".")
        radius = float(raw_text)

        if not (0.5 <= radius <= 5):
            await message.answer(
                "⚠️ Будь ласка, введіть число від <b>0.5</b> до <b>5</b> км:",
                reply_markup=radius_keyboard(),
                parse_mode="HTML"
            )
            return

        await state.update_data(radius=radius)
        await show_events_page(message, state, page=1)

    except ValueError:
        await message.answer(
            "❌ Невірний формат. Будь ласка, введіть число (наприклад: 0.5 або 3):",
            reply_markup=radius_keyboard()
        )


async def show_events_page(message_or_query, state: FSMContext, page: int):

    data = await state.get_data()
    limit = 10
    offset = (page - 1) * limit
    
    radius = data.get("radius", 5) 
    
    events, has_more = await get_events_near(
        data["lat"], 
        data["lng"], 
        radius, 
        limit, 
        offset
    )

    if not events and page == 1:
        text = "❌ Подій не знайдено у вказаному радіусі."
        if isinstance(message_or_query, types.Message):
            await message_or_query.answer(text, reply_markup=ReplyKeyboardRemove())
        else:
            await message_or_query.message.edit_text(text)
        return

    text = f"📍 Знайдені події (Сторінка {page}):\n" + "-"*20 + "\n\n"
    events_payload = []
    
    for i, e in enumerate(events, 1 + offset):
        text += f"{i}. <b>{e.title}</b>\n🕒 {e.event_time.strftime('%H:%M')}\n{e.address}\n{e.description}\n\n"
        events_payload.append({
            "lat": e.lat, "lng": e.lng, "title": e.title, 
            "description": e.description, "time": e.event_time.strftime("%H:%M")
        })

    url = generate_webapp_url(csrf_token=f"view_{page}_{secrets.token_hex(4)}", events=events_payload)
    kb = pagination_keyboard(url, page, has_more)

    if isinstance(message_or_query, types.Message):
        sent_msg = await message_or_query.answer(text, reply_markup=kb, parse_mode="HTML")
        await state.update_data(msg_to_edit=sent_msg.message_id)
    else:
        await message_or_query.message.edit_text(text, reply_markup=kb, parse_mode="HTML")


@dp.callback_query(F.data.startswith("page_"), FindEvent.waiting_for_radius)
async def handle_pagination(callback: types.CallbackQuery, state: FSMContext):

    try:
        page = int(callback.data.split("_")[1])

        data = await state.get_data()
        if "lat" not in data or "radius" not in data:
            await callback.answer("⏳ Сесія застаріла. Почніть пошук знову через /find", show_alert=True)
            return
            
        await show_events_page(callback, state, page)
        await callback.answer()

    except Exception as e:
        await callback.answer("❌ Сталася помилка при зміні сторінки.")


@dp.callback_query(F.data.startswith("page_"))
async def handle_pagination_invalid(callback: types.CallbackQuery):
    await callback.answer("⚠️ Цей пошук уже неактивний. Виконайте /find знову.", show_alert=True)


"________________________________________________________________________"


async def clear_previous_kb(state: FSMContext, chat_id: int, bot):
    data = await state.get_data()
    msg_id = data.get("msg_to_edit")
    if msg_id:
        try:
            await bot.edit_message_reply_markup(
                chat_id=chat_id,
                message_id=msg_id,
                reply_markup=None
            )
        except Exception:
            pass


async def cleanup_task():
    while True:
        try:
            await delete_old_events(days=2)
        except Exception as e:
            print(f"Error: {e}")
        
        time = datetime.now()

        logging.info(f"Очистка БД: {time}")
        await asyncio.sleep(3600) 

background_tasks = set()

async def on_startup(bot: Bot):

    task = asyncio.create_task(cleanup_task())

    background_tasks.add(task)

    task.add_done_callback(background_tasks.discard)
    
    logging.info("Фонова очистка запущена")


async def set_main_menu(bot: Bot):
    main_menu_commands = [
        BotCommand(command="/start", description="🏠 Головне меню / Перезапуск"),
        BotCommand(command="/add", description="➕ Додати інформацію про погоду"),
        BotCommand(command="/find", description="🔍 Знайти інформацію про погоду поруч"),
        BotCommand(command="/clear", description="🧹 Очистити введення / пошук")
    ]
    await bot.set_my_commands(main_menu_commands)


async def main():

    await init_db()

    dp.startup.register(on_startup)

    await set_main_menu(bot)
    await dp.start_polling(bot)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    asyncio.run(main())
