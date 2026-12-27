
import os
import httpx
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    ContextTypes,
    filters,
)

BOT_TOKEN = os.getenv("BOT_TOKEN")
GROQ_API_KEY = os.getenv("GROQ_API_KEY")
CHANNEL = "@promo_blackru"
MODEL = "llama-3.3-70b-versatile"

def subscribe_keyboard():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("Подписаться на канал", url="https://t.me/promo_blackru")],
        [InlineKeyboardButton("Проверить подписку", callback_data="check_sub")]
    ])

async def is_subscribed(user_id, context):
    try:
        member = await context.bot.get_chat_member(CHANNEL, user_id)
        return member.status in ("member", "administrator", "creator")
    except Exception:
        return False

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    if not await is_subscribed(user.id, context):
        await update.message.reply_text(
            "✨ Чтобы пользоваться SwarovskiGPT, подпишись на канал:",
            reply_markup=subscribe_keyboard()
        )
        return

    await update.message.reply_text(
        "✨ Добро пожаловать в SwarovskiGPT!\n\n"
        "Я ИИ-помощник. Напиши мне свой вопрос.\n"
        "Команда /help — помощь."
    )

async def check_button(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    if await is_subscribed(query.from_user.id, context):
        await query.message.reply_text("✅ Подписка подтверждена! Можешь пользоваться ботом.")
    else:
        await query.message.reply_text(
            "❌ Подписка не найдена. Подпишись и нажми проверку ещё раз.",
            reply_markup=subscribe_keyboard()
        )

async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "✨ SwarovskiGPT\n\n"
        "Просто напиши вопрос — я отвечу.\n"
        "/start — запуск\n"
        "/help — помощь"
    )

async def ask_ai(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    message = update.effective_message
    if not user or not message or not message.text:
        return

    if not await is_subscribed(user.id, context):
        await message.reply_text(
            "❌ Сначала подпишись на канал @promo_blackru",
            reply_markup=subscribe_keyboard()
        )
        return

    if update.effective_chat.type != "private":
        bot_username = context.bot_data.get("username", "")
        is_reply = (
            message.reply_to_message
            and message.reply_to_message.from_user
            and message.reply_to_message.from_user.id == context.bot_data.get("bot_id")
        )
        is_mention = bot_username and f"@{bot_username.lower()}" in message.text.lower()
        if not (is_reply or is_mention):
            return

    question = message.text
    if update.effective_chat.type != "private":
        question = question.replace(f"@{context.bot_data.get('username', '')}", "").strip()

    await context.bot.send_chat_action(
        chat_id=message.chat_id,
        action="typing"
    )

    try:
        async with httpx.AsyncClient(timeout=60) as client:
            response = await client.post(
                "https://api.groq.com/openai/v1/chat/completions",
                headers={"Authorization": f"Bearer {GROQ_API_KEY}"},
                json={
                    "model": MODEL,
                    "messages": [
                        {"role": "system", "content": "Ты дружелюбный русскоязычный ИИ-помощник SwarovskiGPT. Отвечай понятно и полезно."},
                        {"role": "user", "content": question}
                    ],
                    "temperature": 0.7,
                    "max_tokens": 1500
                }
            )
            response.raise_for_status()
            answer = response.json()["choices"][0]["message"]["content"]

        await message.reply_text(answer[:4000])

    except Exception:
        await message.reply_text(
            "⚠️ Сейчас не удалось получить ответ от ИИ. Попробуй немного позже."
        )

async def post_init(application: Application):
    me = await application.bot.get_me()
    application.bot_data["username"] = me.username
    application.bot_data["bot_id"] = me.id

def main():
    if not BOT_TOKEN or not GROQ_API_KEY:
        raise RuntimeError("Добавь BOT_TOKEN и GROQ_API_KEY в Railway Variables")

    app = (
        Application.builder()
        .token(BOT_TOKEN)
        .post_init(post_init)
        .build()
    )

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(
        __import__("telegram.ext", fromlist=["CallbackQueryHandler"])
        .CallbackQueryHandler(check_button, pattern="^check_sub$")
    )
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, ask_ai))

    app.run_polling()

if __name__ == "__main__":
    main()

