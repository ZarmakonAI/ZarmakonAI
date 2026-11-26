import os
import logging
from telegram import Update
from telegram.ext import (
    ApplicationBuilder,
    CommandHandler,
    MessageHandler,
    ContextTypes,
    filters,
)

logging.basicConfig(level=logging.INFO)

TOKEN = os.getenv("BOT_TOKEN")

WELCOME_UZ = (
    "Assalomu alaykum! ZARMAKON'ga xush kelibsiz! ✨\n\n"
    "Nafosat va ishonch bir joyda.\n"
    "Sizga qanday yordam bera olamiz?\n\n"
    "Taqinchoq tanlash yoki buyurtma berish uchun yozing."
)

WELCOME_RU = (
    "Здравствуйте! Добро пожаловать в ZARMAKON! ✨\n\n"
    "Элегантность и доверие в одном месте.\n"
    "Чем мы можем вам помочь?\n\n"
    "Напишите нам, чтобы выбрать украшение или оформить заказ."
)

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        WELCOME_UZ + "\n\n🇷🇺 Для русского языка напишите: Русский"
    )

async def reply_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    message = update.message.text.strip()
    lower = message.lower()

    if lower in ["русский", "руский", "по-русски"]:
        await update.message.reply_text(WELCOME_RU)
    elif any(word in lower for word in ["narx", "цена", "стоимость"]):
        await update.message.reply_text(
            "Mahsulot narxini bilish uchun qaysi taqinchoq "
            "sizni qiziqtirayotganini yozing.\n\n"
            "Чтобы узнать цену, напишите, какое украшение вас интересует."
        )
    elif any(word in lower for word in ["buyurtma", "заказ", "заказать"]):
        await update.message.reply_text(
            "Buyurtma uchun ism-familiyangiz va telefon raqamingizni yozing. "
            "Xodimimiz siz bilan bog‘lanadi.\n\n"
            "Для заказа отправьте имя и номер телефона."
        )
    else:
        await update.message.reply_text(
            "Rahmat! ✨ ZARMAKON jamoasi sizga yordam berishga tayyor. "
            "Savolingizni batafsilroq yozing.\n\n"
            "Спасибо! ✨ Команда ZARMAKON готова вам помочь."
        )

if not TOKEN:
    raise RuntimeError("BOT_TOKEN environment variable is missing")

app = ApplicationBuilder().token(TOKEN).build()
app.add_handler(CommandHandler("start", start))
app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, reply_message))

app.run_polling()
