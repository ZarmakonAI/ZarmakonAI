import os
import logging
from telegram import Update, ReplyKeyboardMarkup
from telegram.ext import (
    ApplicationBuilder, CommandHandler, MessageHandler,
    ContextTypes, filters
)

logging.basicConfig(level=logging.INFO)

TOKEN = os.getenv("BOT_TOKEN")
ADMIN_ID = 8460637857

products = {}


def is_admin(update):
    return update.effective_user.id == ADMIN_ID


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if is_admin(update):
        keyboard = [
            ["➕ Mahsulot qo‘shish", "📦 Mahsulotlar"],
            ["🗑 Mahsulotni o‘chirish"]
        ]
        await update.message.reply_text(
            "Assalomu alaykum, Marufjon! 👑\n"
            "ZARMAKON admin paneliga xush kelibsiz.",
            reply_markup=ReplyKeyboardMarkup(
                keyboard, resize_keyboard=True
            )
        )
    else:
        await update.message.reply_text(
            "Assalomu alaykum! ZARMAKON'ga xush kelibsiz! ✨\n"
            "Nafosat va ishonch bir joyda.\n"
            "Mahsulot nomini yozib, katalogimizdan qidiring."
        )


async def message_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.message or not update.message.text:
        return

    user_id = update.effective_user.id
    message = update.message.text.strip()

    if user_id == ADMIN_ID:
        if message == "➕ Mahsulot qo‘shish":
            context.user_data["adding"] = "name"
            await update.message.reply_text("Mahsulot nomini yuboring:")

        elif message == "📦 Mahsulotlar":
            if not products:
                await update.message.reply_text("Hozircha mahsulot yo‘q.")
            else:
                for name, price in products.items():
                    await update.message.reply_text(
                        f"💎 {name}\nNarxi: {price:,} so‘m"
                    )

        elif message == "🗑 Mahsulotni o‘chirish":
            context.user_data["deleting"] = True
            await update.message.reply_text(
                "O‘chiriladigan mahsulot nomini yozing."
            )

        elif context.user_data.get("deleting"):
            name = message
            if name in products:
                del products[name]
                await update.message.reply_text("Mahsulot o‘chirildi.")
            else:
                await update.message.reply_text(
                    "Bunday mahsulot topilmadi."
                )
            context.user_data["deleting"] = False

        elif context.user_data.get("adding") == "name":
            context.user_data["product_name"] = message
            context.user_data["adding"] = "price"
            await update.message.reply_text(
                "Mahsulot narxini so‘mda yozing:"
            )

        elif context.user_data.get("adding") == "price":
            try:
                price = int(message.replace(" ", ""))
                name = context.user_data["product_name"]
                products[name] = price
                context.user_data.clear()
                await update.message.reply_text(
                    f"✅ {name} qo‘shildi.\nNarxi: {price:,} so‘m"
                )
            except ValueError:
                await update.message.reply_text(
                    "Narxni faqat raqam bilan yozing."
                )
        else:
            await update.message.reply_text(
                "Admin menyusidan foydalaning: /start"
            )
        return

    # Guruhda mahsulotga aloqasiz xabarlarga javob bermaydi
    is_group = update.effective_chat.type in ("group", "supergroup")

    if not products:
        if not is_group:
            await update.message.reply_text(
                "Hozircha mahsulotlar katalogi tayyorlanmoqda. ✨"
            )
        return

    # Faqat yozilgan xabarga mos mahsulotlarni qidiradi
    query = message.casefold()

    matched = [
        (name, price)
        for name, price in products.items()
        if name.casefold() in query or query in name.casefold()
    ]

    if matched:
        for name, price in matched:
            await update.message.reply_text(
                f"💎 ZARMAKON\n\n"
                f"Mahsulot: {name}\n"
                f"Narxi: {price:,} so‘m"
            )
    elif not is_group:
        await update.message.reply_text(
            "Kechirasiz, bu nomdagi mahsulot topilmadi. ✨\n"
            "Mahsulot nomini tekshirib qayta yozing."
        )


if not TOKEN:
    raise RuntimeError("BOT_TOKEN environment variable is missing")

app = ApplicationBuilder().token(TOKEN).build()
app.add_handler(CommandHandler("start", start))
app.add_handler(
    MessageHandler(filters.TEXT & ~filters.COMMAND, message_handler)
)
app.run_polling()
