import os
import asyncio
import sqlite3
from datetime import datetime, timedelta, timezone
from aiogram import Bot, Dispatcher, Router, F
from aiogram.filters import CommandStart
from aiogram.types import Message, ReplyKeyboardMarkup, KeyboardButton

TOKEN = os.getenv("BOT_TOKEN")
ADMIN_ID = int(os.getenv("ADMIN_ID", "0"))
if not TOKEN:
    raise RuntimeError("Set BOT_TOKEN in Railway Variables")

router = Router()
db = sqlite3.connect("users.db")
db.execute("""CREATE TABLE IF NOT EXISTS users (
    user_id INTEGER PRIMARY KEY, username TEXT, trial_until TEXT, sub_until TEXT, vpn_link TEXT
)""")
db.commit()

menu = ReplyKeyboardMarkup(keyboard=[
    [KeyboardButton(text="🚀 Подключить VPN"), KeyboardButton(text="👤 Мой аккаунт")],
    [KeyboardButton(text="💳 Тарифы"), KeyboardButton(text="🎁 Бесплатный пробный период")],
    [KeyboardButton(text="🆘 Поддержка")]
], resize_keyboard=True)

def get_user(uid):
    return db.execute("SELECT user_id, username, trial_until, sub_until, vpn_link FROM users WHERE user_id=?", (uid,)).fetchone()

@router.message(CommandStart())
async def start(message: Message):
    db.execute("INSERT OR IGNORE INTO users(user_id, username) VALUES(?,?)",
               (message.from_user.id, message.from_user.username or ""))
    db.commit()
    await message.answer(
        "✨ Добро пожаловать в SwarovskiVPN!\n\nУправляй доступом к VPN прямо в Telegram.",
        reply_markup=menu
    )

@router.message(F.text == "🎁 Бесплатный пробный период")
async def trial(message: Message):
    uid = message.from_user.id
    row = get_user(uid)
    if row and row[2]:
        await message.answer("Пробный период уже активирован.")
        return
    until = (datetime.now(timezone.utc) + timedelta(days=3)).isoformat()
    db.execute("INSERT OR IGNORE INTO users(user_id, username) VALUES(?,?)", (uid, message.from_user.username or ""))
    db.execute("UPDATE users SET trial_until=? WHERE user_id=?", (until, uid))
    db.commit()
    await message.answer("🎁 Пробный период на 3 дня активирован!\n\n⚠️ Выдача VPN-ссылки подключится после настройки VPN-сервера.")

@router.message(F.text == "👤 Мой аккаунт")
async def account(message: Message):
    row = get_user(message.from_user.id)
    if not row:
        await message.answer("Нажми /start для регистрации.")
        return
    await message.answer(f"👤 Аккаунт: {message.from_user.id}\n🎁 Триал: {row[2] or 'не активирован'}\n💎 Подписка: {row[3] or 'нет активной'}\n🔑 VPN: сервер ещё не подключён.")

@router.message(F.text == "💳 Тарифы")
async def tariffs(message: Message):
    await message.answer("💎 SwarovskiVPN — тарифы\n\n30 дней — 199 ₽\n90 дней — 499 ₽\n365 дней — 1499 ₽\n\nОплата будет подключена отдельным этапом.")

@router.message(F.text == "🚀 Подключить VPN")
async def connect(message: Message):
    await message.answer("🔧 VPN-сервер пока не подключён. После его настройки бот сможет выдавать личный ключ.")

@router.message(F.text == "🆘 Поддержка")
async def support(message: Message):
    await message.answer("Напиши администратору: @" + os.getenv("SUPPORT_USERNAME", "support"))

@router.message(CommandStart())
async def admin_start(message: Message):
    pass

async def main():
    bot = Bot(TOKEN)
    dp = Dispatcher()
    dp.include_router(router)
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
