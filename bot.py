import os
import logging
import random
from telegram import (
    Update, InlineKeyboardButton, InlineKeyboardMarkup, ChatPermissions
)
from telegram.ext import (
    ApplicationBuilder, CommandHandler, MessageHandler,
    CallbackQueryHandler, ContextTypes, filters
)

# -------------------- TOKEN --------------------
TOKEN = os.getenv("BOT_TOKEN")  # Set in Railway env

logging.basicConfig(level=logging.INFO)

# -------------------- DATABASES --------------------
filters_db = {}
welcome_text = {}
welcome_image = {}
warnings = {}
invite_leaderboard = {}
captcha_pending = {}
flood_control = {}

# -------------------- ADMIN CHECK --------------------
async def is_admin(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    chat = update.effective_chat
    member = await chat.get_member(user.id)
    return member.status in ["administrator", "creator"]

# -------------------- START --------------------
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = (
        "Welcome to NovaZoneXi Protection Bot\n\n"
        "The first community-driven anime universe — evolving like a living comic.\n\n"
        "Protect your community with powerful tools."
    )
    chat_type = update.effective_chat.type

    if chat_type == "private":
        keyboard = [
            [InlineKeyboardButton("➕ Add To Group", url="https://t.me/Novazonexi_bot?startgroup=true")],
            [InlineKeyboardButton("Help", callback_data="help")]
        ]
        await update.message.reply_text(text, reply_markup=InlineKeyboardMarkup(keyboard))
    else:
        await update.message.reply_text(text)

# -------------------- HELP --------------------
async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = """
Admin Commands:
/configure - Open configure panel
/ban @user - Ban a user
/unban @user - Unban a user
/mute @user - Mute a user
/unmute @user - Unmute a user
/warn @user - Warn a user
/setwelcome text - Set welcome text
/setwelcomeimg (reply to image) - Set welcome image
/filter word reply - Add filter
/removefilter word - Remove filter
/delfilters - Delete all filters
/tagall message - Tag all members
/lb - Show invite leaderboard
/resetlb - Reset leaderboard
"""
    await update.message.reply_text(text)

# -------------------- CONFIGURE PANEL --------------------
async def configure(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await is_admin(update, context):
        await update.message.reply_text("❌ Only admins can configure the bot")
        return
    keyboard = [
        [InlineKeyboardButton("🛡 Group Protection", callback_data="protection")],
        [InlineKeyboardButton("👋 Greetings", callback_data="greetings")],
        [InlineKeyboardButton("💡 Filters", callback_data="filters")]
    ]
    await update.message.reply_text("🛠 NovaZoneXi Console", reply_markup=InlineKeyboardMarkup(keyboard))

# -------------------- BUTTON HANDLER --------------------
async def buttons(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    data = query.data

    if data == "help":
        await help_command(update, context)
    elif data == "back_main":
        keyboard = [
            [InlineKeyboardButton("🛡 Group Protection", callback_data="protection")],
            [InlineKeyboardButton("👋 Greetings", callback_data="greetings")],
            [InlineKeyboardButton("💡 Filters", callback_data="filters")]
        ]
        await query.edit_message_text("🛠 NovaZoneXi Console", reply_markup=InlineKeyboardMarkup(keyboard))

# -------------------- WELCOME --------------------
async def setwelcome(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat = update.effective_chat.id
    text = " ".join(context.args)
    if not text:
        await update.message.reply_text("❌ Usage: /setwelcome Welcome text here")
        return
    welcome_text[chat] = text
    await update.message.reply_text("✅ Welcome message saved")

async def setwelcomeimg(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.message.reply_to_message or not update.message.reply_to_message.photo:
        await update.message.reply_text("❌ Reply to an image to set welcome image")
        return
    chat = update.effective_chat.id
    photo = update.message.reply_to_message.photo[-1].file_id
    welcome_image[chat] = photo
    await update.message.reply_text("✅ Welcome image saved")

# -------------------- NEW MEMBER + CAPTCHA --------------------
async def welcome(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat = update.effective_chat.id
    for member in update.message.new_chat_members:
        if member.is_bot:
            await update.message.chat.kick_member(member.id)
            continue

        # CAPTCHA
        num1 = random.randint(1, 10)
        num2 = random.randint(1, 10)
        answer = num1 + num2
        captcha_pending[member.id] = answer
        keyboard = [
            [InlineKeyboardButton(str(answer), callback_data=f"captcha_{answer}_{member.id}")]
        ]
        text = welcome_text.get(chat, f"Welcome {member.mention_html()} to NovaZoneXi!\nSolve CAPTCHA to verify join")
        img = welcome_image.get(chat)
        if img:
            await update.message.reply_photo(photo=img, caption=text, reply_markup=InlineKeyboardMarkup(keyboard), parse_mode="HTML")
        else:
            await update.message.reply_text(text, reply_markup=InlineKeyboardMarkup(keyboard), parse_mode="HTML")

async def captcha_buttons(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    data = query.data
    if data.startswith("captcha_"):
        answer, user_id = map(int, data.split("_")[1:])
        if query.from_user.id != user_id:
            await query.message.reply_text("❌ This captcha is not for you!")
            return
        if captcha_pending.get(user_id) == answer:
            await query.message.reply_text("✅ Verified!")
            del captcha_pending[user_id]
        else:
            await query.message.reply_text("❌ Wrong answer, you are removed!")
            await query.message.chat.kick_member(user_id)
            del captcha_pending[user_id]

# -------------------- FILTERS --------------------
async def filter_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat = update.effective_chat.id
    if len(context.args) < 2:
        await update.message.reply_text("❌ Usage: /filter word reply")
        return
    word = context.args[0].lower()
    reply = " ".join(context.args[1:])
    if chat not in filters_db:
        filters_db[chat] = {}
    filters_db[chat][word] = reply
    await update.message.reply_text(f"✅ Filter added for '{word}'")

async def check_filters(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat = update.effective_chat.id
    text = update.message.text.lower()
    for word, reply in filters_db.get(chat, {}).items():
        if word in text:
            await update.message.reply_text(reply)

# -------------------- TAG ALL --------------------
async def tagall(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat = update.effective_chat.id
    members = await context.bot.get_chat_administrators(chat)
    text = " ".join([f"@{m.user.username}" for m in members if m.user.username])
    await update.message.reply_text(text)

# -------------------- MODERATION --------------------
async def ban(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await is_admin(update, context):
        await update.message.reply_text("❌ Only admins can use this command")
        return
    chat = update.effective_chat
    user = None
    if update.message.reply_to_message:
        user = update.message.reply_to_message.from_user
    elif context.args:
        username = context.args[0].replace("@", "")
        try:
            member = await chat.get_member(username)
            user = member.user
        except:
            pass
    if not user:
        await update.message.reply_text("❌ Specify a user by reply or username")
        return
    await chat.ban_member(user.id)
    await update.message.reply_text(f"✅ Banned {user.mention_html()}", parse_mode="HTML")

# -------------------- INVITE LEADERBOARD --------------------
async def lb(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat = update.effective_chat.id
    leaderboard = sorted(invite_leaderboard.get(chat, {}).items(), key=lambda x: x[1], reverse=True)
    text = "🏆 Invite Leaderboard\n\n"
    text += "\n".join([f"{i+1}. @{uid} - {count}" for i, (uid, count) in enumerate(leaderboard)])
    await update.message.reply_text(text or "No invites yet.")

async def resetlb(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat = update.effective_chat.id
    invite_leaderboard[chat] = {}
    await update.message.reply_text("✅ Leaderboard reset")

# -------------------- MAIN --------------------
def main():
    app = ApplicationBuilder().token(TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(CommandHandler("configure", configure))
    app.add_handler(CommandHandler("setwelcome", setwelcome))
    app.add_handler(CommandHandler("setwelcomeimg", setwelcomeimg))
    app.add_handler(CommandHandler("filter", filter_command))
    app.add_handler(CommandHandler("tagall", tagall))
    app.add_handler(CommandHandler("ban", ban))
    app.add_handler(CommandHandler("lb", lb))
    app.add_handler(CommandHandler("resetlb", resetlb))
    app.add_handler(MessageHandler(filters.StatusUpdate.NEW_CHAT_MEMBERS, welcome))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, check_filters))
    app.add_handler(CallbackQueryHandler(buttons))
    app.add_handler(CallbackQueryHandler(captcha_buttons))

    print("NovaZoneXi Bot is running... ✅")
    app.run_polling()

if __name__ == "__main__":
    main()