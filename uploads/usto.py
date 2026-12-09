
import os
import uuid
import sqlite3
import threading

import telebot
from telebot import types
from flask import Flask, request, jsonify
from dotenv import load_dotenv

load_dotenv()

# =========================
# SETTINGS
# =========================

BOT_TOKEN = os.getenv('9165838399:AAEyTqYQpUHIKkhWZAE9dFqNoz-0S_pVWGk')
ADMIN_ID = int(os.getenv("8685522188","0"))
API_SECRET = os.getenv("API_SECRET")
BOT_USERNAME = os.getenv("@usto_tj_check_bot", "")

if not '9165838399:AAEyTqYQpUHIKkhWZAE9dFqNoz-0S_pVWGk' or not API_SECRET or not '8685522188':
    raise RuntimeError("Check your .env configuration")

bot = telebot.TeleBot('9165838399:AAEyTqYQpUHIKkhWZAE9dFqNoz-0S_pVWGk')
app = Flask(__name__)

DB_NAME = "payments.db"

# =========================
# DATABASE
# =========================

def db():
    conn = sqlite3.connect(DB_NAME, timeout=20)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = db()

    conn.execute("""
        CREATE TABLE IF NOT EXISTS payments (
            id TEXT PRIMARY KEY,
            listing_id TEXT NOT NULL,
            telegram_id INTEGER NOT NULL,
            amount REAL NOT NULL,
            status TEXT DEFAULT 'waiting',
            receipt_file_id TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    conn.commit()
    conn.close()


def get_payment(payment_id):
    conn = db()
    payment = conn.execute(
        "SELECT * FROM payments WHERE id = ?",
        (payment_id,)
    ).fetchone()
    conn.close()
    return payment


# =========================
# CREATE PAYMENT API
# =========================

@app.route("/api/payments", methods=["POST"])
def create_payment():

    if request.headers.get("X-API-KEY") != API_SECRET:
        return jsonify({"error": "Unauthorized"}), 401

    data = request.get_json(silent=True) or {}

    listing_id = data.get("listing_id")
    telegram_id = data.get("telegram_id")
    amount = data.get("amount")

    if not listing_id or not telegram_id or amount is None:
        return jsonify({"error": "Missing fields"}), 400

    try:
        telegram_id = int(telegram_id)
        amount = float(amount)

        if telegram_id <= 0 or amount <= 0:
            raise ValueError()

    except (ValueError, TypeError):
        return jsonify({"error": "Invalid data"}), 400

    payment_id = uuid.uuid4().hex

    conn = db()
    conn.execute("""
        INSERT INTO payments
        (id, listing_id, telegram_id, amount, status)
        VALUES (?, ?, ?, ?, 'waiting')
    """, (payment_id, str(listing_id), telegram_id, amount))

    conn.commit()
    conn.close()

    bot_link = (
        f"https://t.me/{BOT_USERNAME}?start={payment_id}"
    )

    return jsonify({
        "success": True,
        "payment_id": payment_id,
        "bot_link": bot_link,
        "status": "waiting"
    })


# =========================
# CHECK PAYMENT STATUS
# =========================

@app.route("/api/payments/<payment_id>", methods=["GET"])
def payment_status(payment_id):

    if request.headers.get("X-API-KEY") != API_SECRET:
        return jsonify({"error": "Unauthorized"}), 401

    payment = get_payment(payment_id)

    if not payment:
        return jsonify({"error": "Not found"}), 404

    return jsonify({
        "payment_id": payment["id"],
        "listing_id": payment["listing_id"],
        "status": payment["status"]
    })


# =========================
# BOT START
# =========================

@bot.message_handler(commands=["start"])
def start(message):

    parts = message.text.split()

    if len(parts) < 2:
        bot.reply_to(
            message,
            "Салом! Барои пардохти эълон аз вебсайт ба ин бот гузар."
        )
        return

    payment_id = parts[1]
    payment = get_payment(payment_id)

    if not payment:
        bot.reply_to(message, "Пардохт ёфт нашуд.")
        return

    if payment["status"] != "waiting":
        bot.reply_to(message, "Ин пардохт дигар фаъол нест.")
        return

    if payment["telegram_id"] != message.from_user.id:
        bot.reply_to(
            message,
            "Ин пардохт ба аккаунти дигари Telegram тааллуқ дорад."
        )
        return

    bot.reply_to(
        message,
        f"Салом!\n\n"
        f"Рақами эълон: {payment['listing_id']}\n"
        f"Маблағ: {payment['amount']}\n\n"
        f"Лутфан скриншоти чекро ҳамчун акс (Photo) фиристед."
    )


# =========================
# RECEIVE RECEIPT
# =========================

@bot.message_handler(content_types=["photo"])
def receive_receipt(message):

    if message.from_user.id == ADMIN_ID:
        return

    # User must have an active waiting payment
    conn = db()

    payment = conn.execute("""
        SELECT * FROM payments
        WHERE telegram_id = ?
        AND status = 'waiting'
        ORDER BY created_at DESC
        LIMIT 1
    """, (message.from_user.id,)).fetchone()

    if not payment:
        conn.close()
        bot.reply_to(
            message,
            "Пардохти интизор ёфт нашуд. Аввал аз вебсайт ба бот гузар."
        )
        return

    file_id = message.photo[-1].file_id

    conn.execute("""
        UPDATE payments
        SET receipt_file_id = ?
        WHERE id = ?
    """, (file_id, payment["id"]))

    conn.commit()
    conn.close()

    # Admin buttons
    keyboard = types.InlineKeyboardMarkup(row_width=2)

    approve = types.InlineKeyboardButton(
        "✅ ҚАБУЛ КАРДАН",
        callback_data=f"approve:{payment['id']}"
    )

    reject = types.InlineKeyboardButton(
        "❌ РАД КАРДАН",
        callback_data=f"reject:{payment['id']}"
    )

    keyboard.add(approve, reject)

    caption = (
        "🔔 ЧЕКИ НАВ!\n\n"
        f"👤 Telegram ID: {message.from_user.id}\n"
        f"📝 Эълон: {payment['listing_id']}\n"
        f"💰 Маблағ: {payment['amount']}\n"
        f"🆔 Payment ID: {payment['id']}\n\n"
        "Чекро санҷида қарор қабул кунед."
    )

    bot.send_photo(
        ADMIN_ID,
        file_id,
        caption=caption,
        reply_markup=keyboard
    )

    bot.reply_to(
        message,
        "✅ Чеки шумо қабул шуд!\n"
        "Пас аз санҷиши администратор натиҷа фиристода мешавад."
    )


# =========================
# ADMIN APPROVE / REJECT
# =========================

@bot.callback_query_handler(
    func=lambda call: call.data.startswith(("approve:", "reject:"))
)
def payment_decision(call):

    if call.from_user.id != ADMIN_ID:
        bot.answer_callback_query(
            call.id,
            "Шумо иҷозати иҷрои ин амалро надоред!",
            show_alert=True
        )
        return

    action, payment_id = call.data.split(":", 1)

    payment = get_payment(payment_id)

    if not payment:
        bot.answer_callback_query(call.id, "Пардохт ёфт нашуд.")
        return

    if payment["status"] != "waiting":
        bot.answer_callback_query(
            call.id,
            "Ин пардохт аллакай коркард шудааст."
        )
        return

    if not payment["receipt_file_id"]:
        bot.answer_callback_query(
            call.id,
            "Чек ҳоло фиристода нашудааст."
        )
        return

    new_status = (
        "approved" if action == "approve" else "rejected"
    )

    conn = db()

    cursor = conn.execute("""
        UPDATE payments
        SET status = ?
        WHERE id = ? AND status = 'waiting'
    """, (new_status, payment_id))

    conn.commit()
    changed = cursor.rowcount
    conn.close()

    if not changed:
        bot.answer_callback_query(
            call.id,
            "Ин пардохт аллакай коркард шудааст."
        )
        return

    if new_status == "approved":

        bot.answer_callback_query(
            call.id,
            "Пардохт қабул шуд!"
        )

        bot.send_message(
            payment["telegram_id"],
            "✅ Пардохти шумо қабул шуд!\n"
            "Эълони шумо метавонад фаъол карда шавад."
        )

        result_text = "✅ ПАРДОХТ ҚАБУЛ ШУД"

    else:

        bot.answer_callback_query(
            call.id,
            "Пардохт рад шуд!"
        )

        bot.send_message(
            payment["telegram_id"],
            "❌ Пардохти шумо рад карда шуд.\n"
            "Лутфан бо администратор тамос гиред."
        )

        result_text = "❌ ПАРДОХТ РАД ШУД"

    bot.edit_message_caption(
        caption=(
            call.message.caption
            + "\n\n"
            + result_text
        ),
        chat_id=call.message.chat.id,
        message_id=call.message.message_id
    )


# =========================
# ERROR HANDLING
# =========================

@bot.message_handler(
    content_types=["document", "video", "text", "audio"]
)
def other_messages(message):

    bot.reply_to(
        message,
        "Лутфан чеки пардохтро ҳамчун акс (Photo) фиристед."
    )


# =========================
# RUN SERVER
# =========================

if __name__ == "__main__":

    init_db()

    threading.Thread(
        target=lambda: bot.infinity_polling(
            skip_pending=True,
            timeout=30,
            long_polling_timeout=30
        ),
        daemon=True
    ).start()

    app.run(
        host="0.0.0.0",
        port=5000,
        debug=False,
        use_reloader=False
    )
