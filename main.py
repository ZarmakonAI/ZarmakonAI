
import os
import re
import logging
import sqlite3
from pathlib import Path

from telegram import (
    Update,
    ReplyKeyboardMarkup,
    InlineKeyboardMarkup,
    InlineKeyboardButton,
    InputMediaPhoto
)
from telegram.ext import (
    ApplicationBuilder,
    CommandHandler,
    MessageHandler,
    CallbackQueryHandler,
    ContextTypes,
    filters
)

logging.basicConfig(level=logging.INFO)

TOKEN = os.getenv("BOT_TOKEN")
ADMIN_ID = 8460637857
DB_PATH = os.getenv("DB_PATH", "zarmakon.db")
PAGE_SIZE = 10

Path(DB_PATH).parent.mkdir(parents=True, exist_ok=True)


# =========================
# MA'LUMOTLAR BAZASI
# =========================

def db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db():
    with db() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS products (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                description TEXT DEFAULT '',
                price INTEGER DEFAULT 0,
                weight TEXT DEFAULT '',
                purity TEXT DEFAULT ''
            )
        """)

        conn.execute("""
            CREATE TABLE IF NOT EXISTS product_media (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                product_id INTEGER NOT NULL,
                media_type TEXT NOT NULL,
                file_id TEXT NOT NULL,
                FOREIGN KEY(product_id)
                REFERENCES products(id) ON DELETE CASCADE
            )
        """)


def get_product(product_id):
    with db() as conn:
        return conn.execute(
            "SELECT * FROM products WHERE id=?",
            (product_id,)
        ).fetchone()


def get_products(page=0):
    with db() as conn:
        total = conn.execute(
            "SELECT COUNT(*) FROM products"
        ).fetchone()[0]

        items = conn.execute(
            "SELECT * FROM products ORDER BY id DESC LIMIT ? OFFSET ?",
            (PAGE_SIZE, page * PAGE_SIZE)
        ).fetchall()

    return items, total


def search_products(query):
    with db() as conn:
        return conn.execute(
            "SELECT * FROM products WHERE name LIKE ? COLLATE NOCASE ORDER BY id DESC",
            (f"%{query}%",)
        ).fetchall()


def create_product(data):
    with db() as conn:
        cursor = conn.execute("""
            INSERT INTO products
            (name, description, price, weight, purity)
            VALUES (?, ?, ?, ?, ?)
        """, (
            data["name"],
            data["description"],
            data["price"],
            data["weight"],
            data["purity"]
        ))

        product_id = cursor.lastrowid

        for file_id in data["photos"]:
            conn.execute("""
                INSERT INTO product_media
                (product_id, media_type, file_id)
                VALUES (?, 'photo', ?)
            """, (product_id, file_id))

        for file_id in data["videos"]:
            conn.execute("""
                INSERT INTO product_media
                (product_id, media_type, file_id)
                VALUES (?, 'video', ?)
            """, (product_id, file_id))

    return product_id


def update_product(product_id, data):
    with db() as conn:
        conn.execute("""
            UPDATE products
            SET name=?, description=?, price=?, weight=?, purity=?
            WHERE id=?
        """, (
            data["name"],
            data["description"],
            data["price"],
            data["weight"],
            data["purity"],
            product_id
        ))

        for file_id in data["photos"]:
            conn.execute("""
                INSERT INTO product_media
                (product_id, media_type, file_id)
                VALUES (?, 'photo', ?)
            """, (product_id, file_id))

        for file_id in data["videos"]:
            conn.execute("""
                INSERT INTO product_media
                (product_id, media_type, file_id)
                VALUES (?, 'video', ?)
            """, (product_id, file_id))


def delete_product(product_id):
    with db() as conn:
        conn.execute(
            "DELETE FROM products WHERE id=?",
            (product_id,)
        )


def get_product_media(product_id):
    with db() as conn:
        return conn.execute(
            "SELECT * FROM product_media WHERE product_id=?",
            (product_id,)
        ).fetchall()


# =========================
# YORDAMCHI FUNKSIYALAR
# =========================

def is_admin(update):
    return (
        update.effective_user is not None
        and update.effective_user.id == ADMIN_ID
    )


def admin_keyboard():
    return ReplyKeyboardMarkup([
        ["➕ Mahsulot qo‘shish", "📦 Mahsulotlar"],
        ["✏️ Mahsulotni tahrirlash"],
        ["🗑 Mahsulotni o‘chirish"],
        ["📖 Katalogni ko‘rish"]
    ], resize_keyboard=True)


def customer_keyboard():
    return ReplyKeyboardMarkup([
        ["📖 Katalogni ko‘rish"],
        ["🛍 Buyurtma berish"],
        ["⭐ Sevimlilar"],
        ["🚚 Yetkazib berish"]
    ], resize_keyboard=True)


def product_text(product):
    return (
        f"💎 ZARMAKON\n\n"
        f"Mahsulot: {product['name']}\n"
        f"Tavsif: {product['description'] or 'Kiritilmagan'}\n"
        f"Narxi: {product['price']:,} so‘m\n"
        f"Vazni: {product['weight'] or 'Kiritilmagan'}\n"
        f"Proba: {product['purity'] or 'Kiritilmagan'}"
    )


# =========================
# KATALOG
# =========================

async def show_catalog(chat_id, context, page=0):
    items, total = get_products(page)

    if total == 0:
        await context.bot.send_message(
            chat_id,
            "Hozircha katalogimizda mahsulot yo‘q. ✨"
        )
        return

    keyboard = []

    for item in items:
        keyboard.append([
            InlineKeyboardButton(
                f"💎 {item['name']} — {item['price']:,} so‘m",
                callback_data=f"product:{item['id']}"
            )
        ])

    navigation = []

    if page > 0:
        navigation.append(
            InlineKeyboardButton(
                "⬅️ Oldingi",
                callback_data=f"page:{page-1}"
            )
        )

    if (page + 1) * PAGE_SIZE < total:
        navigation.append(
            InlineKeyboardButton(
                "Keyingi ➡️",
                callback_data=f"page:{page+1}"
            )
        )

    if navigation:
        keyboard.append(navigation)

    await context.bot.send_message(
        chat_id,
        f"👑 ZARMAKON PREMIUM KATALOG\n\n"
        f"Jami mahsulotlar: {total}\n"
        f"Sahifa: {page+1}",
        reply_markup=InlineKeyboardMarkup(keyboard)
    )


async def show_product(chat_id, context, product_id):
    product = get_product(product_id)

    if not product:
        await context.bot.send_message(
            chat_id, "Mahsulot topilmadi."
        )
        return

    await context.bot.send_message(
        chat_id,
        product_text(product)
    )

    media = get_product_media(product_id)

    photos = [
        item["file_id"]
        for item in media
        if item["media_type"] == "photo"
    ]

    videos = [
        item["file_id"]
        for item in media
        if item["media_type"] == "video"
    ]

    if len(photos) >= 2:
        await context.bot.send_media_group(
            chat_id,
            [InputMediaPhoto(photo) for photo in photos[:10]]
        )
        for photo in photos[10:]:
            await context.bot.send_photo(chat_id, photo)

    elif len(photos) == 1:
        await context.bot.send_photo(chat_id, photos[0])

    for video in videos:
        await context.bot.send_video(chat_id, video)


async def show_delete_list(chat_id, context):
    items, total = get_products(0)

    if not total:
        await context.bot.send_message(
            chat_id, "O‘chirish uchun mahsulot yo‘q."
        )
        return

    keyboard = [
        [InlineKeyboardButton(
            f"🗑 {item['name']}",
            callback_data=f"delete:{item['id']}"
        )]
        for item in items
    ]

    await context.bot.send_message(
        chat_id,
        "O‘chiriladigan mahsulotni tanlang:",
        reply_markup=InlineKeyboardMarkup(keyboard)
    )


async def show_edit_list(chat_id, context):
    items, total = get_products(0)

    if not total:
        await context.bot.send_message(
            chat_id, "Tahrirlash uchun mahsulot yo‘q."
        )
        return

    keyboard = [
        [InlineKeyboardButton(
            f"✏️ {item['name']}",
            callback_data=f"editpick:{item['id']}"
        )]
        for item in items
    ]

    await context.bot.send_message(
        chat_id,
        "Tahrirlanadigan mahsulotni tanlang:",
        reply_markup=InlineKeyboardMarkup(keyboard)
    )


# =========================
# START
# =========================

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data.clear()

    if is_admin(update):
        await update.message.reply_text(
            "Assalomu alaykum, Marufjon! 👑\n"
            "ZARMAKON admin paneliga xush kelibsiz.",
            reply_markup=admin_keyboard()
        )
    else:
        await update.message.reply_text(
            "Assalomu alaykum! 👑\n\n"
            "ZARMAKON — oltin nafislik, betakror did "
            "va yuksak ishonch uyg‘unligi.\n\n"
            "Hashamat olamiga xush kelibsiz. ✨",
            reply_markup=customer_keyboard()
        )
        await show_catalog(
            update.effective_chat.id, context
        )



# =========================
# CALLBACK TUGMALARI
# =========================

async def callback_handler(update: Update, context):
    query = update.callback_query
    await query.answer()

    data = query.data
    chat_id = query.message.chat_id

    if data.startswith("page:"):
        page = int(data.split(":")[1])
        await show_catalog(chat_id, context, page)
        return

    if data.startswith("product:"):
        product_id = int(data.split(":")[1])
        await show_product(chat_id, context, product_id)
        return

    if not is_admin(update):
        return

    if data.startswith("delete:"):
        product_id = int(data.split(":")[1])
        product = get_product(product_id)

        if product:
            delete_product(product_id)
            await query.edit_message_text(
                f"✅ {product['name']} o‘chirildi."
            )
        return

    if data.startswith("editpick:"):
        product_id = int(data.split(":")[1])
        product = get_product(product_id)

        if not product:
            await query.edit_message_text(
                "Mahsulot topilmadi."
            )
            return

        context.user_data["flow"] = {
            "mode": "edit",
            "step": "name",
            "product_id": product_id,
            "name": product["name"],
            "description": product["description"],
            "price": product["price"],
            "weight": product["weight"],
            "purity": product["purity"],
            "photos": [],
            "videos": []
        }

        await context.bot.send_message(
            chat_id,
            "Yangi nomni yozing.\n"
            "O‘zgartirmaslik uchun - yuboring:"
        )


# =========================
# MAHSULOT QO‘SHISH
# =========================

async def begin_add(update, context):
    context.user_data["flow"] = {
        "mode": "add",
        "step": "name",
        "photos": [],
        "videos": []
    }

    await update.message.reply_text(
        "Mahsulot nomini yuboring:"
    )


async def ask_media(message, context):
    flow = context.user_data["flow"]
    flow["step"] = "media"

    await message.reply_text(
        "📸 Endi mahsulot suratlarini yuboring.\n"
        "🎥 Mahsulot videosini ham yuborishingiz mumkin.\n\n"
        "Bir nechta surat va video yuborish mumkin.\n"
        "Tugatgach, «✅ Saqlash» tugmasini bosing.\n"
        "Media qo‘shmasdan saqlash uchun ham shu tugmani bosing.",
        reply_markup=ReplyKeyboardMarkup(
            [["✅ Saqlash"]],
            resize_keyboard=True
        )
    )


async def finish_flow(update, context):
    flow = context.user_data.get("flow")

    if not flow:
        return

    if flow["mode"] == "add":
        product_id = create_product(flow)
        name = flow["name"]
        price = flow["price"]

    else:
        product_id = flow["product_id"]
        update_product(product_id, flow)
        name = flow["name"]
        price = flow["price"]

    context.user_data.pop("flow", None)

    await update.message.reply_text(
        f"✅ Mahsulot saqlandi!\n\n"
        f"💎 {name}\n"
        f"Narxi: {price:,} so‘m\n"
        f"Mahsulot ID: {product_id}",
        reply_markup=admin_keyboard()
    )


# =========================
# SURAT VA VIDEO QABUL QILISH
# =========================

async def media_handler(update, context):
    if not is_admin(update):
        return

    flow = context.user_data.get("flow")

    if not flow or flow.get("step") != "media":
        return

    message = update.message

    if message.photo:
        flow["photos"].append(
            message.photo[-1].file_id
        )
        await message.reply_text(
            f"📸 Surat qabul qilindi. "
            f"Jami: {len(flow['photos'])}"
        )

    elif message.video:
        flow["videos"].append(
            message.video.file_id
        )
        await message.reply_text(
            f"🎥 Video qabul qilindi. "
            f"Jami: {len(flow['videos'])}"
        )


# =========================
# ASOSIY XABARLAR
# =========================


    
async def message_handler(update, context):
    message = update.message

    if not message or not message.text:
        return

    text = message.text.strip()
    admin = is_admin(update)
    flow = context.user_data.get("flow")
    order = context.user_data.get("order")

    if not admin and text == "🛍 Buyurtma berish":
        context.user_data["order"] = {"step": "product"}
        await message.reply_text(
            "💎 Qaysi mahsulotga buyurtma bermoqchisiz?\n"
            "Mahsulot nomini yozing:"
        )
        return

    if not admin and order:
        if order["step"] == "product":
            order["product"] = text
            order["step"] = "name"
            await message.reply_text("Ismingizni yozing:")
            return

        if order["step"] == "name":
            order["name"] = text
            order["step"] = "phone"
            await message.reply_text(
                "Telefon raqamingizni yozing:"
            )
            return

        if order["step"] == "phone":
            order["phone"] = text

            await context.bot.send_message(
                chat_id=ADMIN_ID,
                text=(
                    "🛍 YANGI BUYURTMA!\n\n"
                    f"💎 Mahsulot: {order['product']}\n"
                    f"👤 Ism: {order['name']}\n"
                    f"📞 Telefon: {order['phone']}"
                )
            )

            context.user_data.pop("order", None)

            await message.reply_text(
                "Rahmat! 👑 Buyurtmangiz qabul qilindi.\n"
                "Tez orada siz bilan bog‘lanamiz. ✨"
            )
            return

    if not admin and text == "📖 Katalogni ko‘rish":
        await show_catalog(
            update.effective_chat.id, context
        )
        return

    if admin:
        if text == "➕ Mahsulot qo‘shish":
            await begin_add(update, context)
            return
        if text == "📦 Mahsulotlar" or text == "📖 Katalogni ko‘rish":
            await show_catalog(
                update.effective_chat.id, context
            )
            return

        if text == "🗑 Mahsulotni o‘chirish":
            await show_delete_list(
                update.effective_chat.id, context
            )
            return

        if text == "✏️ Mahsulotni tahrirlash":
            await show_edit_list(
                update.effective_chat.id, context
            )
            return

        if flow and flow.get("step") == "media":
            if text == "✅ Saqlash":
                await finish_flow(update, context)
            else:
                await message.reply_text(
                    "Surat yoki video yuboring yoki "
                    "«✅ Saqlash» tugmasini bosing."
                )
            return

        if flow:
            step = flow["step"]
            value = text

            if flow["mode"] == "edit" and value == "-":
                pass

            elif step == "name":
                flow["name"] = value

            elif step == "description":
                flow["description"] = (
                    "" if value == "-" else value
                )

            elif step == "price":
                try:
                    price = int(re.sub(r"\D", "", value))
                    if price <= 0:
                        raise ValueError
                    flow["price"] = price
                except ValueError:
                    await message.reply_text(
                        "Narxni musbat raqam bilan yozing."
                    )
                    return

            elif step == "weight":
                flow["weight"] = (
                    "" if value == "-" else value
                )

            elif step == "purity":
                flow["purity"] = (
                    "" if value == "-" else value
                )

            if step == "name":
                flow["step"] = "description"
                prompt = "Mahsulot tavsifini yuboring:"

            elif step == "description":
                flow["step"] = "price"
                prompt = "Mahsulot narxini so‘mda yozing:"

            elif step == "price":
                flow["step"] = "weight"
                prompt = "Mahsulot vaznini yozing (masalan, 5.2 g):"

            elif step == "weight":
                flow["step"] = "purity"
                prompt = "Oltin probasini yozing (masalan, 585):"

            elif step == "purity":
                await ask_media(message, context)
                return

            await message.reply_text(prompt)
            return

    # Buyruqlar va menyu matnlarini qidiruvga yubormaymiz
    if text.startswith("/"):
        return

    if not text:
        return

    matches = search_products(text)
    keyboard = [
        [InlineKeyboardButton(
            f"💎 {item['name']} — {item['price']:,} so‘m",
            callback_data=f"product:{item['id']}"
        )]
        for item in matches[:20]
    ]
    if matches:
        await message.reply_text(
            f"🔍 Qidiruv natijalari: {len(matches)} ta",
            reply_markup=InlineKeyboardMarkup(keyboard)
        )

    else:
        await message.reply_text(
            "Kechirasiz, bu mahsulot katalogimizda topilmadi. ✨"
         )

# =========================
# BOTNI ISHGA TUSHIRISH
# =========================

if not TOKEN:
    raise RuntimeError(
        "BOT_TOKEN environment variable is missing"
    )

init_db()

app = ApplicationBuilder().token(TOKEN).build()

app.add_handler(CommandHandler("start", start))
app.add_handler(CallbackQueryHandler(callback_handler))

app.add_handler(
    MessageHandler(
        (filters.PHOTO | filters.VIDEO) & ~filters.COMMAND,
        media_handler
    )
)

app.add_handler(
    MessageHandler(
        filters.TEXT & ~filters.COMMAND,
        message_handler
    )
)

app.run_polling()
