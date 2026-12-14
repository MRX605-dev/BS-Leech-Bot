import sqlite3
import os
import asyncio
import logging
from dotenv import load_dotenv
from pyrogram import Client, filters, enums
from pyrogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from pyrogram.errors import FloodWait

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Database setup
DB_NAME = "bot_data.db"

load_dotenv()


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

if not api_id or not api_hash:
    logger.error("API_ID or API_HASH not found in environment! Check your .env file.")
    exit(1)

try:
    api_id = int(api_id)
except ValueError:
    logger.error("API_ID must be a number!")
    exit(1)

# Initialize Client
session_string = os.environ.get("SESSION_STRING")
if session_string:
    app = Client("my_account", api_id=api_id, api_hash=api_hash, session_string=session_string, parse_mode=enums.ParseMode.HTML)
else:
    app = Client("my_account", api_id=api_id, api_hash=api_hash, parse_mode=enums.ParseMode.HTML)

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
        except Exception:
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

@app.on_message(filters.text & filters.me)
async def handle_links(client, message):
    text = message.text
    
    # Check membership first
    if not await is_member(message.from_user.id):
        await message.reply("❌ Please join the required channels first.")
        return

    if "t.me/" in text:
        try:
            # Extract link
            link = text.split("t.me/")[1].split()[0]
            status_msg = await message.reply("⏳ Fetching...")
            
            if link.startswith("c/"):
                parts = link.split("/")
                chat_id = int("-100" + parts[1])
                message_id = int(parts[2])
                
                # Fetch message
                try:
                    # Warm up the cache
                    await client.get_chat(chat_id)
                    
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
                    await asyncio.sleep(e.value)
                    await message.reply("Rate limited, please try again in a few moments.")
                except Exception as e:
                    logger.error(f"Error forwarding: {e}")
                    await status_msg.edit_text(f"❌ Error: {e}")
        except Exception as e:
            logger.error(f"Error parsing link: {e}")
            await message.reply("❌ Invalid link format.")

if __name__ == "__main__":
    app.run()