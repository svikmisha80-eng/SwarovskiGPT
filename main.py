import os
import io
import base64
import httpx

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    CallbackQueryHandler,
    ContextTypes,
    filters,
)

BOT_TOKEN = os.getenv("BOT_TOKEN")
GROQ_API_KEY = os.getenv("GROQ_API_KEY")
CLOUDFLARE_API_TOKEN = os.getenv("CLOUDFLARE_API_TOKEN")
CLOUDFLARE_ACCOUNT_ID = os.getenv("CLOUDFLARE_ACCOUNT_ID")

CHANNEL = "@promo_blackru"
MODEL = "openai/gpt-oss-120b"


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
        "Я ИИ-помощник. Напиши вопрос или используй /image для создания картинки.\n"
        "/help — помощь."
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
        "Напиши вопрос — я отвечу.\n"
        "/image описание — создать картинку\n"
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
        question = question.replace(
            f"@{context.bot_data.get('username', '')}", ""
        ).strip()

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
                        {
                            "role": "system",
                            "content": "Ты дружелюбный русскоязычный ИИ-помощник SwarovskiGPT. Отвечай понятно и полезно."
                        },
                        {"role": "user", "content": question}
                    ],
                    "temperature": 0.7,
                    "max_tokens": 1500
                }
            )
            response.raise_for_status()
            answer = response.json()["choices"][0]["message"]["content"]

        await message.reply_text(answer[:4000])

    except Exception as e:
        print("GROQ ERROR:", repr(e))
        await message.reply_text(
            "⚠️ Сейчас не удалось получить ответ от ИИ. Попробуй позже."
        )


async def generate_image(update: Update, context: ContextTypes.DEFAULT_TYPE):
    message = update.effective_message
    user = update.effective_user

    if not user or not message:
        return

    if not await is_subscribed(user.id, context):
        await message.reply_text(
            "❌ Сначала подпишись на канал @promo_blackru",
            reply_markup=subscribe_keyboard()
        )
        return

    prompt = " ".join(context.args).strip()

    if not prompt:
        await message.reply_text(
            "Напиши описание после команды:\n/image красивый автомобиль ночью"
        )
        return

    if not CLOUDFLARE_API_TOKEN or not CLOUDFLARE_ACCOUNT_ID:
        await message.reply_text("⚠️ Не настроены переменные Cloudflare в Railway.")
        return

    await context.bot.send_chat_action(
        chat_id=message.chat_id,
        action="upload_photo"
    )

    try:
        url = (
            f"https://api.cloudflare.com/client/v4/accounts/"
            f"{CLOUDFLARE_ACCOUNT_ID}/ai/run/"
            f"@cf/black-forest-labs/flux-1-schnell"
        )

        async with httpx.AsyncClient(timeout=180) as client:
            response = await client.post(
                url,
                headers={
                    "Authorization": f"Bearer {CLOUDFLARE_API_TOKEN}"
                },
                json={"prompt": prompt}
            )
            response.raise_for_status()

        if "application/json" in response.headers.get("content-type", ""):
            data = response.json()
            image_data = data.get("result", {}).get("image")

            if not image_data:
                raise ValueError("Cloudflare не вернул изображение")

            image_bytes = base64.b64decode(image_data)
        else:
            image_bytes = response.content

        if not image_bytes:
            raise ValueError("Пустое изображение")

        photo = io.BytesIO(image_bytes)
        photo.name = "swarovskigpt.png"

        await message.reply_photo(
            photo=photo,
            caption="✨ Создано в SwarovskiGPT"
        )

    except Exception as e:
        print("CLOUDFLARE IMAGE ERROR:", repr(e))
        await message.reply_text(
            "⚠️ Не удалось создать изображение. Попробуй позже."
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
    app.add_handler(CommandHandler("image", generate_image))
    app.add_handler(
        CallbackQueryHandler(check_button, pattern="^check_sub$")
    )
    app.add_handler(
        MessageHandler(filters.TEXT & ~filters.COMMAND, ask_ai)
    )

    app.run_polling()


if __name__ == "__main__":
    main()
