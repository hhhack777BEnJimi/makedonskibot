
import asyncio
import random
import logging
import json
import os
from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import Command, CommandObject
from aiogram.utils.keyboard import ReplyKeyboardBuilder, InlineKeyboardBuilder
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import ChatJoinRequest

# --- НАСТРОЙКИ ---
API_TOKEN = '8558151541:AAFTLKXfSjpd1fUP-bjEnSrnHeOtUbalQAc'
ADMIN_ID = 8542746281 

CHANNEL_ID_1 = -1003557780167 
CHANNEL_URL_1 = 'https://t.me/+yd2-4CndxdRhNGU6'
CHANNEL_URL_2 = 'https://t.me/legion_kateydo'
CHAT_ID_3 = -1002495427572 
CHAT_URL_3 = 'https://t.me/unquerazz'

DB_FILE = 'db.json'
logging.basicConfig(level=logging.INFO)

bot = Bot(token=API_TOKEN)
dp = Dispatcher()

class BotStates(StatesGroup):
    waiting_for_target = State()
    waiting_for_broadcast = State()

# --- БАЗА ДАННЫХ ---
def load_db():
    if os.path.exists(DB_FILE):
        try:
            with open(DB_FILE, 'r') as f:
                return json.load(f)
        except: return {"users": {}}
    return {"users": {}}

def save_db(data):
    with open(DB_FILE, 'w') as f:
        json.dump(data, f, indent=4)

db = load_db()

# --- ПРОВЕРКА ПОДПИСКИ ---
async def check_subs(user_id):
    if int(user_id) == ADMIN_ID: return True
    try:
        m1 = await bot.get_chat_member(chat_id=CHANNEL_ID_1, user_id=user_id)
        sub1 = m1.status in ['member', 'administrator', 'creator']
        m3 = await bot.get_chat_member(chat_id=CHAT_ID_3, user_id=user_id)
        sub3 = m3.status in ['member', 'administrator', 'creator']
        return sub1 and sub3
    except: return False

# --- КЛАВИАТУРЫ ---
def get_main_menu(user_id):
    builder = ReplyKeyboardBuilder()
    builder.button(text="🚀 Запустить снос")
    builder.button(text="👤 Мой профиль")
    if int(user_id) == ADMIN_ID:
        builder.button(text="⚙️ Админ-панель")
    builder.adjust(1, 2)
    return builder.as_markup(resize_keyboard=True)

# --- ОБРАБОТЧИКИ ---

@dp.chat_join_request()
async def auto_approve(chat_join: ChatJoinRequest):
    try: await chat_join.approve()
    except: pass

@dp.message(Command("start"))
async def start_cmd(message: types.Message, command: CommandObject):
    user_id = message.from_user.id
    u_str = str(user_id)
    
    if not await check_subs(user_id):
        kb = InlineKeyboardBuilder()
        kb.button(text="📢 Канал 1", url=CHANNEL_URL_1)
        kb.button(text="📢 Канал 2", url=CHANNEL_URL_2)
        kb.button(text="💬 Чат 3", url=CHAT_URL_3)
        kb.button(text="✅ Проверить", callback_data="recheck")
        return await message.answer("👋 **KATEYDO SNOSER**\nПодпишись на ресурсы для доступа:", reply_markup=kb.adjust(1).as_markup())

    if u_str not in db["users"]:
        # Рефералка
        referrer_id = command.args
        if referrer_id and referrer_id.isdigit() and str(referrer_id) in db["users"] and int(referrer_id) != user_id:
            db["users"][str(referrer_id)]["requests"] += 1
            try: await bot.send_message(referrer_id, "🤝 **+1 снос за приглашенного друга!**")
            except: pass
        
        db["users"][u_str] = {"requests": 100 if user_id == ADMIN_ID else 0}
        save_db(db)
    
    await message.answer(f"🎯 С возвращением, {'Админ' if user_id == ADMIN_ID else 'Юзер'}!", 
                         reply_markup=get_main_menu(user_id))

@dp.callback_query(F.data == "recheck")
async def recheck_btn(call: types.CallbackQuery):
    if await check_subs(call.from_user.id):
        await call.message.edit_text("✅ Доступ открыт! Напиши /start")
    else:
        await call.answer("❌ Подписка не найдена!", show_alert=True)

# --- АДМИН ПАНЕЛЬ ---
@dp.message(F.text == "⚙️ Админ-панель")
async def admin_panel(message: types.Message):
    if message.from_user.id != ADMIN_ID: return
    
    kb = InlineKeyboardBuilder()
    kb.button(text="📢 Рассылка всем", callback_data="broadcast")
    kb.button(text="📊 Статистика", callback_data="stats")
    kb.adjust(1)
    await message.answer(f"👑 **Панель Администратора**\nВыбери действие:", reply_markup=kb.as_markup())

@dp.callback_query(F.data == "stats")
async def show_stats(call: types.CallbackQuery):
    if call.from_user.id != ADMIN_ID: return
    total_users = len(db["users"])
    total_reqs = sum(u["requests"] for u in db["users"].values() if isinstance(u["requests"], int))
    
    await call.message.answer(f"📊 **Статистика KATEYDO:**\n\n"
                              f"👤 Всего юзеров: `{total_users}`\n"
                              f"🧨 Всего сносов в системе: `{total_reqs}`")
    await call.answer()

@dp.callback_query(F.data == "broadcast")
async def broadcast_start(call: types.CallbackQuery, state: FSMContext):
    await call.message.answer("📝 Введите текст для рассылки всем пользователям:")
    await state.set_state(BotStates.waiting_for_broadcast)

@dp.message(BotStates.waiting_for_broadcast)
async def broadcast_done(message: types.Message, state: FSMContext):
    await state.clear()
    ok = 0
    for uid in db["users"]:
        try:
            await bot.send_message(uid, message.text)
            ok += 1
            await asyncio.sleep(0.05)
        except: pass
    await message.answer(f"✅ Рассылка завершена!\nДоставлено: `{ok}` пользователям.")

# --- СНОС (ОБМАНКА) ---
@dp.message(F.text == "🚀 Запустить снос")
async def snos_start(message: types.Message, state: FSMContext):
    u_id = str(message.from_user.id)
    if message.from_user.id != ADMIN_ID and db["users"].get(u_id, {}).get("requests", 0) <= 0:
        return await message.answer("❌ У вас 0 сносов! Приглашайте друзей.")
    
    await message.answer("🎯 **Введите @username цели:**")
    await state.set_state(BotStates.waiting_for_target)

@dp.message(BotStates.waiting_for_target)
async def snos_process(message: types.Message, state: FSMContext):
    target = message.text
    await state.clear()
    if message.from_user.id != ADMIN_ID:
        db["users"][str(message.from_user.id)]["requests"] -= 1
        save_db(db)
    
    m = await message.answer("⚙️ Инициализация 300 сессий...")
    await asyncio.sleep(2)
    await m.edit_text("🛡 Обход анти-флуд защиты Telegram...")
    await asyncio.sleep(2)
    await m.edit_text("🔥 Отправка пакетов жалоб [iOS/Android/Desktop]...")
    await asyncio.sleep(3)
    await m.edit_text(f"✅ **Цель {target} успешно атакована!**\nОжидайте бан в течение 24ч.")

# --- ПРОФИЛЬ ---
@dp.message(F.text == "👤 Мой профиль")
async def profile_cmd(message: types.Message):
    user_id = message.from_user.id
    u_data = db["users"].get(str(user_id), {"requests": 0})
    bot_info = await bot.get_me()
    link = f"https://t.me/{bot_info.username}?start={user_id}"
    reqs = "∞" if user_id == ADMIN_ID else u_data['requests']
    
    await message.answer(f"👤 **Твой профиль:**\n"
                         f"ID: `{user_id}`\n"
                         f"Сносов: `{reqs}`\n\n"
                         f"🔗 **Твоя ссылка для приглашений:**\n`{link}`", parse_mode="Markdown")

async def main():
    await dp.start_polling(bot)

if __name__ == '__main__':
    asyncio.run(main())


   
