import os
import sqlite3
import asyncio
import logging
from telegram import (
    Update, InlineKeyboardButton, InlineKeyboardMarkup,
    ReplyKeyboardMarkup, KeyboardButton
)
from telegram.ext import (
    ApplicationBuilder, CommandHandler, CallbackQueryHandler,
    MessageHandler, filters, ContextTypes
)

# ================= CONFIG =================
BOT_TOKEN = os.environ.get("BOT_TOKEN", "8206764921:AAHJJFMlLtmTWnRImAubQdgfcchH8UCe0WI")
ADMIN_ID = int(os.environ.get("ADMIN_ID", "7996260382"))
UPI_ID = os.environ.get("UPI_ID", "Shivxpreeti@ptyes")
SUPPORT_USERNAME = "qckowner"

CHANNEL_LINKS = [
    ("📢 Channel 1", "https://t.me/svXcpn"),
    ("📢 Channel 2", "https://t.me/trxstore3"),
    ("📢 Channel 3", "https://t.me/goatedloots"),
]

AUTO_CODES = ["Hdisaoaos", "Hdisososos", "Hdisososos"]
AUTO_CARD_NAMES = [
    "Blinkit ₹800", "Flipkart ₹1,500", "Amazon ₹1,500",
    "Myntra ₹1,500", "Blinkit ₹1,000"
]

# ================= DATABASE (FAST) =================
conn = sqlite3.connect("bot_data.db", check_same_thread=False)
cursor = conn.cursor()

cursor.execute("PRAGMA journal_mode=WAL;")
cursor.execute("PRAGMA synchronous=NORMAL;")
cursor.execute("PRAGMA cache_size=10000;")
cursor.execute("PRAGMA temp_store=MEMORY;")
conn.commit()

cursor.execute("""CREATE TABLE IF NOT EXISTS users (
    user_id INTEGER PRIMARY KEY, username TEXT, is_banned INTEGER DEFAULT 0, points INTEGER DEFAULT 0
)""")
cursor.execute("""CREATE TABLE IF NOT EXISTS cards (
    id INTEGER PRIMARY KEY AUTOINCREMENT, category TEXT, name TEXT, value INTEGER, price INTEGER
)""")
cursor.execute("""CREATE TABLE IF NOT EXISTS stock (
    id INTEGER PRIMARY KEY AUTOINCREMENT, card_id INTEGER, code TEXT, used INTEGER DEFAULT 0
)""")
cursor.execute("""CREATE TABLE IF NOT EXISTS orders (
    id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, card_id INTEGER,
    qty INTEGER, total INTEGER, screenshot_id TEXT, status TEXT DEFAULT 'pending',
    code_delivered INTEGER DEFAULT 0, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
)""")
cursor.execute("""CREATE TABLE IF NOT EXISTS settings (
    key TEXT PRIMARY KEY, value TEXT
)""")
cursor.execute("""CREATE TABLE IF NOT EXISTS refunds (
    id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, order_id INTEGER,
    reason TEXT, status TEXT DEFAULT 'pending'
)""")
conn.commit()

# ================= CARDS SETUP (HVC & LVC) =================
cursor.execute("SELECT COUNT(*) FROM cards")
if cursor.fetchone()[0] == 0:
    cards_data = [
        # HVC (High Validity Code)
        ("HVC", "Amazon ₹1,800", 1800, 1300),
        ("HVC", "Myntra ₹3,800", 3800, 3200),
        ("HVC", "Google Play ₹500", 500, 330),
        # LVC (Low Validity Code)
        ("LVC", "Amazon ₹5,000", 5000, 3000),
        ("LVC", "Amazon ₹6,500", 6500, 3900),
        ("LVC", "Flipkart ₹5,000", 5000, 2750),
        ("LVC", "Blinkit ₹2,000", 2000, 740),
        ("LVC", "Blinkit ₹800", 800, 296),
        ("LVC", "Myntra ₹5,000", 5000, 2750),
        ("LVC", "Flipkart ₹1,500", 1500, 499),
        ("LVC", "Amazon ₹1,500", 1500, 459),
        ("LVC", "Myntra ₹1,500", 1500, 660),
        ("LVC", "Flipkart ₹2,000", 2000, 1200),
        ("LVC", "Blinkit ₹1,000", 1000, 650),
        ("LVC", "Shein ₹1,000 (800 off)", 1000, 200),
        ("LVC", "Google Play ₹500", 500, 300),
        # MakeMyTrip Cards
        ("LVC", "MakeMyTrip ₹3,900", 3900, 1300),
        ("LVC", "MakeMyTrip ₹5,500", 5500, 1950),
        ("LVC", "MakeMyTrip ₹4,500", 4500, 1550),
    ]
    cursor.executemany("INSERT INTO cards (category, name, value, price) VALUES (?, ?, ?, ?)", cards_data)
    conn.commit()

# Ensure MakeMyTrip cards exist even on old DB
new_cards = [
    ("LVC", "MakeMyTrip ₹3,900", 3900, 1300),
    ("LVC", "MakeMyTrip ₹5,500", 5500, 1950),
    ("LVC", "MakeMyTrip ₹4,500", 4500, 1550),
]
for cat, name, val, price in new_cards:
    exists = cursor.execute("SELECT id FROM cards WHERE name=?", (name,)).fetchone()
    if not exists:
        cursor.execute("INSERT INTO cards (category, name, value, price) VALUES (?, ?, ?, ?)", (cat, name, val, price))
conn.commit()

# ================= AUTO-STOCK =================
for cname in AUTO_CARD_NAMES:
    row = cursor.execute("SELECT id FROM cards WHERE name LIKE ?", (f"%{cname}%",)).fetchone()
    if row:
        cid = row[0]
        cnt = cursor.execute("SELECT COUNT(*) FROM stock WHERE card_id=? AND used=0", (cid,)).fetchone()[0]
        if cnt < len(AUTO_CODES):
            for code in AUTO_CODES:
                exists = cursor.execute("SELECT id FROM stock WHERE card_id=? AND code=?", (cid, code)).fetchone()
                if not exists:
                    cursor.execute("INSERT INTO stock (card_id, code) VALUES (?, ?)", (cid, code))
conn.commit()

# ================= HELPERS =================
def get_card(card_id):
    return cursor.execute("SELECT id, category, name, value, price FROM cards WHERE id=?", (card_id,)).fetchone()

def get_user(user_id):
    return cursor.execute("SELECT * FROM users WHERE user_id=?", (user_id,)).fetchone()

def add_user(user_id, username):
    cursor.execute("INSERT OR IGNORE INTO users (user_id, username) VALUES (?, ?)", (user_id, username or "None"))
    conn.commit()

def is_banned(user_id):
    u = get_user(user_id)
    return u and u[2] == 1

def get_stock_count(card_id):
    return cursor.execute("SELECT COUNT(*) FROM stock WHERE card_id=? AND used=0", (card_id,)).fetchone()[0]

def get_unused_code(card_id):
    c = cursor.execute("SELECT id, code FROM stock WHERE card_id=? AND used=0 LIMIT 1", (card_id,)).fetchone()
    if c:
        cursor.execute("UPDATE stock SET used=1 WHERE id=?", (c[0],))
        conn.commit()
        return c[1]
    return None

def get_approved_count(user_id):
    return cursor.execute("SELECT COUNT(*) FROM orders WHERE user_id=? AND status='approved'", (user_id,)).fetchone()[0]

def main_keyboard():
    kb = [
        [KeyboardButton("🛒 Buy Now"), KeyboardButton("📦 Your Orders")],
        [KeyboardButton("🔄 Refund"), KeyboardButton("🆘 Support")]
    ]
    return ReplyKeyboardMarkup(kb, resize_keyboard=True)

# ================= START & JOIN FLOW =================
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    add_user(user.id, user.username)

    if is_banned(user.id):
        await update.message.reply_text("🚫 You are banned from using this bot.")
        return

    kb = [[InlineKeyboardButton(name, url=link)] for name, link in CHANNEL_LINKS]
    kb.append([InlineKeyboardButton("✅ Joined All, Continue", callback_data="joined")])
    await update.message.reply_text(
        "👋 Welcome!\n\nOrder karne se pehle hamare channels join karein:",
        reply_markup=InlineKeyboardMarkup(kb)
    )

async def joined_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    text = (
        "📜 Terms & Conditions\n\n"
        "1. All payments are final.\n"
        "2. Screenshot must be clear and match the UPI ID.\n"
        "3. Minimum 2 purchases are required to receive codes.\n"
        "   - After 1st approval, you will be notified.\n"
        "   - After 2nd approval, all your codes will be sent together.\n"
        "4. Codes are delivered only after admin approval.\n"
        "5. For support, use the Support button.\n\n"
        "By clicking 'I Agree' you accept these terms."
    )
    kb = [[InlineKeyboardButton("✅ I Agree", callback_data="agree")]]
    await q.edit_message_text(text, reply_markup=InlineKeyboardMarkup(kb))

async def agree_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    try:
        await q.message.delete()
    except:
        pass
    await context.bot.send_message(
        q.message.chat_id,
        "🛒 Niche diye gaye keyboard se 'Buy Now' dabayein ya support ke liye 'Support' dabayein.",
        reply_markup=main_keyboard()
    )

# ================= CATEGORY & CARD SELECTION =================
async def category_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    cat = q.data.split("_")[1]
    cards = cursor.execute("SELECT id, name, price FROM cards WHERE category=?", (cat,)).fetchall()
    kb = []
    for c in cards:
        stock = get_stock_count(c[0])
        label = f"{c[1]} - ₹{c[2]} " + ("✅" if stock > 0 else "❌ Out of Stock")
        kb.append([InlineKeyboardButton(label, callback_data=f"card_{c[0]}")])
    kb.append([InlineKeyboardButton("⬅️ Back", callback_data="back_cat")])
    await q.edit_message_text(f"Select {cat} Card:", reply_markup=InlineKeyboardMarkup(kb))

async def back_cat_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    kb = [
        [InlineKeyboardButton("🔥 HVC (High Validity Code)", callback_data="cat_HVC")],
        [InlineKeyboardButton("💎 LVC (Low Validity Code)", callback_data="cat_LVC")]
    ]
    await q.edit_message_text("Select Giftcard Category:", reply_markup=InlineKeyboardMarkup(kb))

async def card_select(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    card_id = int(q.data.split("_")[1])

    if get_stock_count(card_id) == 0:
        await q.answer("❌ Stock Not Available!", show_alert=True)
        return

    card = get_card(card_id)
    context.user_data["card_id"] = card_id

    kb = [[InlineKeyboardButton("📸 Pay & Send Screenshot", callback_data=f"pay_{card_id}")]]
    await q.edit_message_text(
        f"💳 Card: {card[2]}\nPrice: ₹{card[4]}\n\nUPI ID: `{UPI_ID}`\nQR Code niche diya gaya hai.",
        reply_markup=InlineKeyboardMarkup(kb),
        parse_mode="Markdown"
    )

async def pay_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    card_id = int(q.data.split("_")[1])
    card = get_card(card_id)
    context.user_data["awaiting_screenshot"] = card_id

    await q.edit_message_text(f"📤 Please send screenshot for {card[2]} (₹{card[4]}).")

    qr = cursor.execute("SELECT value FROM settings WHERE key='qr_file_id'").fetchone()
    if qr:
        await context.bot.send_photo(q.message.chat_id, qr[0])
    else:
        await context.bot.send_message(q.message.chat_id, f"⚠️ QR set nahi hai. UPI ID `{UPI_ID}` par pay karein.", parse_mode="Markdown")

# ================= SCREENSHOT & QR FIX =================
async def handle_screenshot(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user

    if user.id == ADMIN_ID and context.user_data.get("admin_state") == "set_qr":
        file_id = update.message.photo[-1].file_id
        cursor.execute("INSERT OR REPLACE INTO settings (key, value) VALUES ('qr_file_id', ?)", (file_id,))
        conn.commit()
        await update.message.reply_text("✅ QR Code Set ho gaya!")
        context.user_data["admin_state"] = None
        return

    if "awaiting_screenshot" not in context.user_data:
        return

    card_id = context.user_data["awaiting_screenshot"]
    card = get_card(card_id)
    file_id = update.message.photo[-1].file_id

    cursor.execute(
        "INSERT INTO orders (user_id, card_id, qty, total, screenshot_id) VALUES (?, ?, ?, ?, ?)",
        (user.id, card_id, 1, card[4], file_id)
    )
    conn.commit()
    order_id = cursor.lastrowid
    context.user_data.pop("awaiting_screenshot", None)

    await update.message.reply_text("✅ Screenshot receive ho gaya! Admin approval ka wait karein.")

    caption = (
        f"🆕 New Order #{order_id}\nUser: {user.first_name} (@{user.username or 'None'})\n"
        f"ID: {user.id}\nCard: {card[2]}\nQty: 1\nTotal: ₹{card[4]}"
    )
    kb = [[InlineKeyboardButton("✅ Approve", callback_data=f"approve_{order_id}"),
           InlineKeyboardButton("❌ Reject", callback_data=f"reject_{order_id}")]]
    await context.bot.send_photo(ADMIN_ID, file_id, caption=caption, reply_markup=InlineKeyboardMarkup(kb))

# ================= APPROVE / REJECT (2-ORDER RULE) =================
async def approve_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    order_id = int(q.data.split("_")[1])
    order = cursor.execute("SELECT user_id, card_id, total, status FROM orders WHERE id=?", (order_id,)).fetchone()
    if not order:
        return await q.edit_message_caption("Not found")
    if order[3] == "approved":
        return await q.answer("Already approved", show_alert=True)

    cursor.execute("UPDATE orders SET status='approved' WHERE id=?", (order_id,))
    conn.commit()
    user_id = order[0]
    approved_count = get_approved_count(user_id)

    if approved_count == 1:
        await context.bot.send_message(user_id, "✅ 1st Order Approved!\nAb dusra order complete karein, dono codes ek saath milenge.")
        await q.edit_message_caption(f"✅ Order #{order_id} approved (1st).")
    else:
        pending_orders = cursor.execute(
            "SELECT id, card_id FROM orders WHERE user_id=? AND status='approved' AND code_delivered=0 ORDER BY id LIMIT 2",
            (user_id,)
        ).fetchall()
        codes_text = "🎁 Aapke Codes:\n\n"
        for o in pending_orders:
            card = get_card(o[1])
            code = get_unused_code(o[1])
            codes_text += f"🔹 {card[2]}: `{code or 'Out of Stock'}`\n"
            cursor.execute("UPDATE orders SET code_delivered=1 WHERE id=?", (o[0],))
        conn.commit()
        await context.bot.send_message(user_id, codes_text, parse_mode="Markdown")
        await q.edit_message_caption(f"✅ Order #{order_id} approved. Codes sent.")

async def reject_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    order_id = int(q.data.split("_")[1])
    cursor.execute("UPDATE orders SET status='rejected' WHERE id=?", (order_id,))
    conn.commit()
    order = cursor.execute("SELECT user_id FROM orders WHERE id=?", (order_id,)).fetchone()
    if order:
        await context.bot.send_message(order[0], "❌ Order rejected.")
    await q.edit_message_caption(f"❌ Order #{order_id} rejected.")

# ================= REFUND & CANCEL ORDER FLOW =================
async def refund_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    order_id = int(q.data.split("_")[1])
    user_id = q.from_user.id
    cursor.execute("INSERT INTO refunds (user_id, order_id, reason) VALUES (?, ?, ?)", (user_id, order_id, "User requested"))
    conn.commit()
    await q.edit_message_text(f"✅ Refund request Order #{order_id} ke liye bhej di gayi hai. Admin check karega.")
    await context.bot.send_message(ADMIN_ID, f"🔄 New Refund Request:\nUser: {user_id}\nOrder: #{order_id}")

async def cancel_order_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    order_id = int(q.data.split("_")[1])
    user_id = q.from_user.id
    order = cursor.execute("SELECT user_id, status FROM orders WHERE id=?", (order_id,)).fetchone()
    if not order or order[0] != user_id:
        return await q.answer("Order not found!", show_alert=True)
    if order[1] != "pending":
        return await q.answer("Ye order cancel nahi ho sakta!", show_alert=True)
    cursor.execute("UPDATE orders SET status='cancelled' WHERE id=?", (order_id,))
    conn.commit()
    await q.edit_message_text(f"❌ Order #{order_id} cancel kar diya gaya hai.")
    await context.bot.send_message(ADMIN_ID, f"❌ Order Cancelled\nUser: {user_id}\nOrder: #{order_id}")
    # ================= ADMIN PANEL =================
async def admin_panel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID:
        return
    kb = [
        [InlineKeyboardButton("🚫 Ban", callback_data="admin_ban"),
         InlineKeyboardButton("✅ Unban", callback_data="admin_unban")],
        [InlineKeyboardButton("📢 Broadcast", callback_data="admin_broadcast"),
         InlineKeyboardButton("📩 Send to User", callback_data="admin_send_user")],
        [InlineKeyboardButton("➕ Add Stock", callback_data="admin_add_stock"),
         InlineKeyboardButton("➖ Remove Stock", callback_data="admin_remove_stock")],
        [InlineKeyboardButton("📊 Stock Status", callback_data="admin_stock_status"),
         InlineKeyboardButton("📋 Orders List", callback_data="admin_orders")],
        [InlineKeyboardButton("💰 Revenue", callback_data="admin_revenue"),
         InlineKeyboardButton("💰 Sales", callback_data="admin_sales")],
        [InlineKeyboardButton("➕ Add Points", callback_data="admin_add_points"),
         InlineKeyboardButton("➖ Deduct Points", callback_data="admin_deduct_points")],
        [InlineKeyboardButton("📸 Set QR", callback_data="admin_set_qr"),
         InlineKeyboardButton("🗑 Clear Users", callback_data="admin_clear_users")],
        [InlineKeyboardButton("🔄 Refund Requests", callback_data="admin_refunds")],
    ]
    await update.message.reply_text("🛠 Admin Panel", reply_markup=InlineKeyboardMarkup(kb))

async def admin_callbacks(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    data = q.data
    if data == "admin_stock_status":
        rows = cursor.execute("SELECT c.name, COUNT(s.id) FROM cards c LEFT JOIN stock s ON c.id=s.card_id AND s.used=0 GROUP BY c.id").fetchall()
        await q.message.edit_text("📊 Stock:\n" + "\n".join([f"{r[0]}: {r[1]}" for r in rows]))
    elif data == "admin_orders":
        rows = cursor.execute("SELECT id, card_id, total, status FROM orders ORDER BY id DESC LIMIT 10").fetchall()
        txt = "📋 Orders:\n" + "\n".join([f"#{r[0]} | {get_card(r[1])[2]} | ₹{r[2]} | {r[3]}" for r in rows])
        await q.message.edit_text(txt)
    elif data == "admin_sales":
        total = cursor.execute("SELECT SUM(total) FROM orders WHERE status='approved'").fetchone()[0] or 0
        await q.message.edit_text(f"💰 Sales: ₹{total}")
    elif data == "admin_revenue":
        total = cursor.execute("SELECT SUM(total) FROM orders WHERE status='approved'").fetchone()[0] or 0
        await q.message.edit_text(f"💰 Revenue: ₹{total}")
    elif data == "admin_add_stock":
        cards = cursor.execute("SELECT id, category, name FROM cards").fetchall()
        kb = [[InlineKeyboardButton(f"{c[1]} | {c[2]} (ID:{c[0]})", callback_data=f"addstock_{c[0]}")] for c in cards]
        await q.message.edit_text("Select card to add stock:", reply_markup=InlineKeyboardMarkup(kb))
    elif data == "admin_set_qr":
        await q.message.edit_text("QR image bhejein.")
        context.user_data["admin_state"] = "set_qr"
    elif data == "admin_clear_users":
        cursor.execute("DELETE FROM users WHERE user_id != ?", (ADMIN_ID,))
        conn.commit()
        await q.message.edit_text("✅ Purane users delete ho gaye! Ab broadcast fast hoga.")
    elif data == "admin_broadcast":
        await q.message.edit_text("Broadcast message bhejein.")
        context.user_data["admin_state"] = "broadcast"
    elif data == "admin_send_user":
        await q.message.edit_text("Format bhejein: `@username message`\nExample: `@qckowner Hello bhai`")
        context.user_data["admin_state"] = "send_specific_user"
    elif data == "admin_ban":
        await q.message.edit_text("User ID bhejein:")
        context.user_data["admin_state"] = "ban"
    elif data == "admin_unban":
        await q.message.edit_text("User ID bhejein:")
        context.user_data["admin_state"] = "unban"
    elif data == "admin_add_points":
        await q.message.edit_text("Format: USER_ID POINTS")
        context.user_data["admin_state"] = "add_points"
    elif data == "admin_deduct_points":
        await q.message.edit_text("Format: USER_ID POINTS")
        context.user_data["admin_state"] = "deduct_points"
    elif data == "admin_refunds":
        rows = cursor.execute("SELECT id, user_id, order_id FROM refunds WHERE status='pending'").fetchall()
        if not rows:
            await q.message.edit_text("No pending refunds.")
        else:
            txt = "🔄 Pending Refunds:\n" + "\n".join([f"ID:{r[0]} | User:{r[1]} | Order:#{r[2]}" for r in rows])
            await q.message.edit_text(txt)

async def addstock_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    card_id = int(q.data.split("_")[1])
    card = get_card(card_id)
    context.user_data["stock_card_id"] = card_id
    context.user_data["admin_state"] = "add_stock_codes"
    await q.message.edit_text(f"✅ {card[2]} selected. Codes bhejein (one per line).")

# ================= UNIFIED TEXT HANDLER =================
async def handle_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    text = update.message.text

    if user.id == ADMIN_ID and context.user_data.get("admin_state"):
        state = context.user_data["admin_state"]
        if state == "set_qr":
            return
        if state == "add_stock_codes":
            codes = [l.strip() for l in text.split("\n") if l.strip()]
            cid = context.user_data["stock_card_id"]
            cursor.executemany("INSERT INTO stock (card_id, code) VALUES (?, ?)", [(cid, c) for c in codes])
            conn.commit()
            await update.message.reply_text(f"✅ {len(codes)} codes added.")
            context.user_data["admin_state"] = None
            return
        if state == "broadcast":
            users = cursor.execute("SELECT user_id FROM users WHERE is_banned=0").fetchall()
            sent = 0
            failed = 0
            status_msg = await update.message.reply_text("📢 Broadcast start ho gaya... (0 users)")
            for index, u in enumerate(users, start=1):
                try:
                    await context.bot.send_message(u[0], text)
                    sent += 1
                except Exception:
                    failed += 1
                if index % 20 == 0:
                    await asyncio.sleep(1)
                    try:
                        await status_msg.edit_text(f"📢 Broadcast chal raha hai...\n✅ Sent: {sent}\n❌ Failed: {failed}")
                    except:
                        pass
            await status_msg.edit_text(f"✅ Broadcast Complete!\n✅ Sent: {sent}\n❌ Failed: {failed}")
            context.user_data["admin_state"] = None
            return
        if state == "send_specific_user":
            try:
                parts = text.strip().split(" ", 1)
                target = parts[0].replace("@", "").strip()
                msg_text = parts[1] if len(parts) > 1 else ""
                if not msg_text:
                    await update.message.reply_text("❌ Message khali hai. Format: `@username message`")
                    return
                row = cursor.execute("SELECT user_id FROM users WHERE LOWER(username)=LOWER(?)", (target,)).fetchone()
                if not row:
                    await update.message.reply_text(f"❌ User @{target} database mein nahi mila.")
                else:
                    await context.bot.send_message(row[0], msg_text)
                    await update.message.reply_text(f"✅ Message @{target} ko bhej diya gaya.")
            except Exception as e:
                await update.message.reply_text(f"❌ Error: {e}")
            context.user_data["admin_state"] = None
            return
        if state == "ban":
            try:
                uid = int(text.strip())
                cursor.execute("UPDATE users SET is_banned=1 WHERE user_id=?", (uid,))
                conn.commit()
                await update.message.reply_text(f"🚫 Banned {uid}")
            except:
                await update.message.reply_text("Invalid ID")
            context.user_data["admin_state"] = None
            return
        if state == "unban":
            try:
                uid = int(text.strip())
                cursor.execute("UPDATE users SET is_banned=0 WHERE user_id=?", (uid,))
                conn.commit()
                await update.message.reply_text(f"✅ Unbanned {uid}")
            except:
                await update.message.reply_text("Invalid ID")
            context.user_data["admin_state"] = None
            return
        if state in ("add_points", "deduct_points"):
            try:
                uid, pts = map(int, text.split())
                op = "+" if state == "add_points" else "-"
                cursor.execute(f"UPDATE users SET points=points{op}? WHERE user_id=?", (pts, uid))
                conn.commit()
                await update.message.reply_text("✅ Points updated.")
            except:
                await update.message.reply_text("Format: USER_ID POINTS")
            context.user_data["admin_state"] = None
            return

    add_user(user.id, user.username)
    if is_banned(user.id):
        return

    if text == "🛒 Buy Now":
        kb = [
            [InlineKeyboardButton("🔥 HVC (High Validity Code)", callback_data="cat_HVC")],
            [InlineKeyboardButton("💎 LVC (Low Validity Code)", callback_data="cat_LVC")]
        ]
        await update.message.reply_text("Select Giftcard Category:", reply_markup=InlineKeyboardMarkup(kb))

    elif text == "📦 Your Orders":
        orders = cursor.execute(
            "SELECT id, card_id, total, status, code_delivered FROM orders WHERE user_id=? ORDER BY id DESC LIMIT 10",
            (user.id,)
        ).fetchall()
        if not orders:
            await update.message.reply_text("❌ Aapne abhi tak koi order nahi kiya.")
            return
        txt = "📦 Your Last Orders:\n\n"
        kb = []
        for o in orders:
            c = get_card(o[1])
            txt += f"#{o[0]} | {c[2]} | ₹{o[2]} | Status: {o[3]}\n"
            if o[3] == "pending":
                kb.append([InlineKeyboardButton(f"❌ Cancel Order #{o[0]}", callback_data=f"cancel_{o[0]}")])
        markup = InlineKeyboardMarkup(kb) if kb else None
        await update.message.reply_text(txt, reply_markup=markup)

    elif text == "🔄 Refund":
        orders = cursor.execute(
            "SELECT id, card_id, total FROM orders WHERE user_id=? AND status='approved' AND code_delivered=0 LIMIT 5",
            (user.id,)
        ).fetchall()
        if not orders:
            await update.message.reply_text("❌ Refund ke liye koi eligible order nahi mila.")
            return
        kb = [[InlineKeyboardButton(f"Order #{o[0]} - {get_card(o[1])[2]}", callback_data=f"refund_{o[0]}")] for o in orders]
        await update.message.reply_text("🔄 Select order for refund request:", reply_markup=InlineKeyboardMarkup(kb))

    elif text == "🆘 Support":
        await update.message.reply_text(f"🆘 Support ke liye yahan message karein: @{SUPPORT_USERNAME}")

# ================= MAIN =================
def main():
    logging.basicConfig(level=logging.WARNING)
    app = ApplicationBuilder().token(BOT_TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("admin", admin_panel))

    app.add_handler(CallbackQueryHandler(joined_callback, pattern="^joined$"))
    app.add_handler(CallbackQueryHandler(agree_callback, pattern="^agree$"))
    app.add_handler(CallbackQueryHandler(category_callback, pattern="^cat_"))
    app.add_handler(CallbackQueryHandler(back_cat_callback, pattern="^back_cat$"))
    app.add_handler(CallbackQueryHandler(card_select, pattern="^card_"))
    app.add_handler(CallbackQueryHandler(pay_callback, pattern="^pay_"))
    app.add_handler(CallbackQueryHandler(approve_callback, pattern="^approve_"))
    app.add_handler(CallbackQueryHandler(reject_callback, pattern="^reject_"))
    app.add_handler(CallbackQueryHandler(refund_callback, pattern="^refund_"))
    app.add_handler(CallbackQueryHandler(cancel_order_callback, pattern="^cancel_"))
    app.add_handler(CallbackQueryHandler(admin_callbacks, pattern="^admin_"))
    app.add_handler(CallbackQueryHandler(addstock_callback, pattern="^addstock_"))

    app.add_handler(MessageHandler(filters.PHOTO, handle_screenshot))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text))

    print("🤖 Bot Started...")
    port = int(os.environ.get("PORT", 8080))
    webhook_url = os.environ.get("WEBHOOK_URL", "")
    if webhook_url:
        app.run_webhook(listen="0.0.0.0", port=port, url_path="webhook", webhook_url=f"{webhook_url}/webhook")
    else:
        app.run_polling(poll_interval=0.2, timeout=15, drop_pending_updates=True)

if __name__ == "__main__":
    main()
