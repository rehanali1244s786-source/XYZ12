#!/usr/bin/env python3
"""Telegram MD userbot — runs on the paired session string."""
import io
import logging
import os
import random
import time
from dotenv import load_dotenv
from telethon import TelegramClient, events
from telethon.sessions import StringSession
from telethon.errors import FloodWaitError

load_dotenv()

API_ID = int(os.getenv("API_ID") or "2040")
API_HASH = os.getenv("API_HASH")
SESSION_STRING = os.getenv("SESSION_STRING", "")

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger(__name__)

client = TelegramClient(StringSession(SESSION_STRING), API_ID, API_HASH)


async def safe_reply(event, text, **kwargs):
    try:
        return await event.reply(text, **kwargs)
    except FloodWaitError as e:
        logger.warning("flood wait %ss", e.seconds)
    except Exception as e:
        logger.exception("reply failed: %s", e)


@client.on(events.NewMessage(pattern=r"^\.menu$"))
async def menu(event):
    text = (
        "╭─「 *MD USERBOT* 」\n"
        "├─ *MAIN*\n"
        "│  .menu — show this menu\n"
        "│  .ping — latency check\n"
        "│  .id — your user/chat id\n"
        "├─ *TOOLS*\n"
        "│  .vv — decrypt view-once media\n"
        "│  .save — save replied media\n"
        "│  .tts <text> — text to speech\n"
        "├─ *FUN*\n"
        "│  .dice — roll a dice\n"
        "│  .coin — flip a coin\n"
        "╰─ prefix: . | total: 8 commands"
    )
    await safe_reply(event, text, parse_mode="md")


@client.on(events.NewMessage(pattern=r"^\.ping$"))
async def ping(event):
    start = time.time()
    msg = await safe_reply(event, "Pinging...")
    if not msg:
        return
    ms = int((time.time() - start) * 1000)
    try:
        await msg.edit(f"Pong! {ms}ms")
    except Exception:
        pass


@client.on(events.NewMessage(pattern=r"^\.id$"))
async def get_id(event):
    await safe_reply(
        event,
        f"User ID: `{event.sender_id}`\nChat ID: `{event.chat_id}`",
        parse_mode="md",
    )


@client.on(events.NewMessage(pattern=r"^\.vv$"))
async def view_once(event):
    reply = await event.get_reply_message()
    if not reply:
        await safe_reply(event, "Reply to a view-once media with .vv")
        return
    ttl = getattr(reply.media, "ttl_seconds", None) if reply.media else None
    if not ttl:
        await safe_reply(event, "That's not view-once media.")
        return
    try:
        data = await client.download_media(reply.media, file=io.BytesIO())
        data.seek(0)
        await client.send_file(event.chat_id, data, caption="Saved view-once")
    except FloodWaitError as e:
        await safe_reply(event, f"Flood wait: {e.seconds}s")
    except Exception as e:
        logger.exception("vv failed")
        await safe_reply(event, f"Couldn't save: {e}")


@client.on(events.NewMessage(pattern=r"^\.save$"))
async def save_media(event):
    reply = await event.get_reply_message()
    if not reply or not reply.media:
        await safe_reply(event, "Reply to media with .save")
        return
    try:
        data = await client.download_media(reply.media, file=io.BytesIO())
        data.seek(0)
        await client.send_file(event.chat_id, data, caption="Saved")
    except FloodWaitError as e:
        await safe_reply(event, f"Flood wait: {e.seconds}s")
    except Exception as e:
        logger.exception("save failed")
        await safe_reply(event, f"Couldn't save: {e}")


@client.on(events.NewMessage(pattern=r"^\.tts (.+)$"))
async def tts(event):
    text = event.pattern_match.group(1).strip()
    if not text:
        await safe_reply(event, "Usage: .tts <text>")
        return
    try:
        from gtts import gTTS
    except ImportError:
        await safe_reply(event, "gTTS not installed.")
        return
    try:
        buf = io.BytesIO()
        gTTS(text=text).write_to_fp(buf)
        buf.seek(0)
        buf.name = "tts.mp3"
        await event.reply(file=buf)
    except Exception as e:
        logger.exception("tts failed")
        await safe_reply(event, f"TTS error: {e}")


@client.on(events.NewMessage(pattern=r"^\.dice$"))
async def dice(event):
    await safe_reply(event, f"🎲 {random.randint(1, 6)}")


@client.on(events.NewMessage(pattern=r"^\.coin$"))
async def coin(event):
    await safe_reply(event, random.choice(["Heads", "Tails"]))


async def main():
    await client.start()
    me = await client.get_me()
    print(f"Userbot running as {me.first_name} (@{me.username}).")
    await client.run_until_disconnected()


if __name__ == "__main__":
    client.loop.run_until_complete(main())