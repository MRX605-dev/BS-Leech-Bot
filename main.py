import sqlite3
import os
import logging
import asyncio
from pyrogram import Client, filters
from pyrogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from pyrogram.errors import FloodWait, UserNotParticipant, ChatForbidden

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# Database setup
DB_NAME = "bot_data.db"

def init_db():
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute("CREATE TABLE IF NOT EXISTS users (user_id INTEGER PRIMARY KEY)")
    cursor.execute("CREATE TABLE IF NOT EXISTS logs (id INTEGER PRIMARY KEY AUTOINCREMENT, link TEXT, timestamp DATETIME DEFAULT CURRENT_TIMESTAMP)")
    cursor.execute("CREATE TABLE IF NOT EXISTS required_channels (channel_id TEXT PRIMARY KEY)")
    conn.commit()
    conn.close()

init_db()

# Configuration
api_id = os.environ.get("API_ID")
api_hash = os.environ.get("API_HASH")

# Initialize client with HTML parse_mode
app = Client("my_account", api_id=api_id, api_hash=api_hash, parse_mode="html")

async def is_member(user_id):
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute("SELECT channel_id FROM required_channels")
    channels = cursor.fetchall()
    conn.close()

    if not channels:
        return True

    for (channel_id,) in channels:
        try:
            member = await app.get_chat_member(channel_id, user_id)
            if member.status.value in ["left", "kicked"]:
                return False
        except Exception as e:
            logger.error(f"Error checking membership for user {user_id} in {channel_id}: {e}")
            return False
    return True

@app.on_message(filters.command("start"))
async def start(client, message):
    await message.reply(
        "<b>Welcome to X Apis Bot!</b>\n\nI can help you forward messages from private channels using links.",
        reply_markup=InlineKeyboardMarkup([
            [
                InlineKeyboardButton("Check Membership", callback_data="check_membership"),
                InlineKeyboardButton("Help", callback_data="help")
            ]
        ])
    )

@app.on_callback_query()
async def callback_handler(client, query):
    try:
        if query.data == "help":
            await query.message.edit_text(
                "<b>Help Menu</b>\n\n"
                "1. Ensure you have joined all required channels.\n"
                "2. Send any t.me link (e.g., t.me/c/123/456).\n"
                "3. The bot will automatically fetch and forward it to your Saved Messages.",
                reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("Back", callback_data="start")]])
            )
        
        elif query.data == "start":
            await query.message.edit_text(
                "<b>Welcome to X Apis Bot!</b>\n\nI can help you forward messages from private channels using links.",
                reply_markup=InlineKeyboardMarkup([
                    [
                        InlineKeyboardButton("Check Membership", callback_data="check_membership"),
                        InlineKeyboardButton("Help", callback_data="help")
                    ]
                ])
            )
            
        elif query.data == "check_membership":
            user_id = query.from_user.id
            if await is_member(user_id):
                await query.answer("✅ You are a member!", show_alert=True)
            else:
                await query.answer("❌ You are not a member of all required channels.", show_alert=True)
    except Exception as e:
        logger.error(f"Error in callback: {e}")
        await query.answer("An error occurred. Please try again later.")

@app.on_message(filters.text & filters.me)
async def handle_links(client, message):
    text = message.text
    
    # Check membership first
    try:
        if not await is_member(message.from_user.id):
            await message.reply("❌ Please join the required channels first.")
            return
    except Exception as e:
        logger.error(f"Membership check failed: {e}")
        return

    if "t.me/" in text:
        status_msg = await message.reply("⏳ Fetching...")
        try:
            link = text.split("t.me/")[1].split()[0]
            
            if link.startswith("c/"):
                parts = link.split("/")
                chat_id = int("-100" + parts[1])
                message_id = int(parts[2])
                
                msg = await client.get_messages(chat_id, message_id)
                await msg.forward("me")
                
                # Log to DB
                conn = sqlite3.connect(DB_NAME)
                cursor = conn.cursor()
                cursor.execute("INSERT INTO logs (link) VALUES (?)", (text,))
                conn.commit()
                conn.close()
                
                await status_msg.edit_text(
                    "✅ Message forwarded to your Saved Messages!",
                    reply_markup=InlineKeyboardMarkup([
                        [InlineKeyboardButton("Open Saved Messages", url="https://t.me/saved")]
                    ])
                )
        except FloodWait as e:
            await status_msg.edit_text(f"⏳ Rate limit: sleeping for {e.value} seconds.")
            await asyncio.sleep(e.value)
        except ChatForbidden:
            await status_msg.edit_text("❌ Access denied: You might not be a member of the target channel.")
        except Exception as e:
            logger.error(f"Error forwarding link: {e}")
            await status_msg.edit_text(f"❌ Error: {str(e)}")

if __name__ == "__main__":
    app.run()
