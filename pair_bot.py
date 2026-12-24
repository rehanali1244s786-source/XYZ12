#!/usr/bin/env python3
"""Pair bot — links a Telegram account via pair code. Owner-only."""
import logging
import os
import time
from dotenv import load_dotenv
from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes
from telethon import TelegramClient
from telethon.sessions import StringSession
from telethon.errors import (
    FloodWaitError,
    PhoneCodeInvalidError,
    PhoneCodeExpiredError,
    SessionPasswordNeededError,
    PhoneNumberInvalidError,
)

load_dotenv()

BOT_TOKEN = os.getenv("BOT_TOKEN")
API_ID = int(os.getenv("API_ID") or "2040")
API_HASH = os.getenv("API_HASH")
OWNER_ID = int(os.getenv("OWNER_ID") or "0")

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger(__name__)

PENDING = {}


def owner_only(fn):
    async def wrapper(update: Update, context: ContextTypes.DEFAULT_TYPE):
        if OWNER_ID and update.effective_user.id != OWNER_ID:
            await update.message.reply_text("Not authorized.")
            return
        return await fn(update, context)
    return wrapper


@owner_only
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text(
        "Send /pair <phone_number> to link your account.\n"
        "Example: /pair +1234567890"
    )


@owner_only
async def pair(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user_id = update.effective_user.id
    if not context.args:
        await update.message.reply_text("Usage: /pair +1234567890")
        return
    phone = context.args[0].strip()
    if not phone.startswith("+") or not phone[1:].isdigit():
        await update.message.reply_text("Phone must be +countrycode format.")
        return

    old = PENDING.get(user_id)
    if old and old.get("client"):
        try:
            await old["client"].disconnect()
        except Exception:
            pass

    client = TelegramClient(StringSession(), API_ID, API_HASH)
    try:
        await client.connect()
        sent = await client.send_code_request(phone)
    except FloodWaitError as e:
        await client.disconnect()
        await update.message.reply_text(f"Flood wait: retry in {e.seconds}s.")
        return
    except PhoneNumberInvalidError:
        await client.disconnect()
        await update.message.reply_text("Invalid phone number.")
        return
    except Exception as e:
        await client.disconnect()
        logger.exception("pair error")
        await update.message.reply_text(f"Error: {e}")
        return

    PENDING[user_id] = {
        "client": client,
        "phone": phone,
        "phone_code_hash": sent.phone_code_hash,
        "created": time.time(),
    }
    await update.message.reply_text(
        f"Code sent to {phone}.\nNow send /code <code>"
    )


@owner_only
async def code(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user_id = update.effective_user.id
    data = PENDING.get(user_id)
    if not data:
        await update.message.reply_text("Run /pair first.")
        return
    if time.time() - data["created"] > 600:
        await data["client"].disconnect()
        PENDING.pop(user_id, None)
        await update.message.reply_text("Pair expired. Run /pair again.")
        return
    if not context.args:
        await update.message.reply_text("Usage: /code 12345")
        return

    code_str = context.args[0].strip().replace(" ", "")
    client = data["client"]
    try:
        await client.sign_in(
            phone=data["phone"],
            code=code_str,
            phone_code_hash=data["phone_code_hash"],
        )
    except SessionPasswordNeededError:
        data["needs_password"] = True
        await update.message.reply_text(
            "2FA is on. Send /password <your_password>"
        )
        return
    except PhoneCodeInvalidError:
        await update.message.reply_text("Wrong code. Try again.")
        return
    except PhoneCodeExpiredError:
        PENDING.pop(user_id, None)
        await update.message.reply_text("Code expired. Run /pair again.")
        return
    except FloodWaitError as e:
        await update.message.reply_text(f"Flood wait: retry in {e.seconds}s.")
        return
    except Exception as e:
        logger.exception("code error")
        await update.message.reply_text(f"Sign-in error: {e}")
        return

    await _finish(update, data, user_id)


@owner_only
async def password(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user_id = update.effective_user.id
    data = PENDING.get(user_id)
    if not data or not data.get("needs_password"):
        await update.message.reply_text("No pending 2FA step.")
        return
    if not context.args:
        await update.message.reply_text("Usage: /password <your_password>")
        return
    try:
        await data["client"].sign_in(password=context.args[0].strip())
    except Exception as e:
        await update.message.reply_text(f"2FA error: {e}")
        return
    await _finish(update, data, user_id)


async def _finish(update: Update, data: dict, user_id: int) -> None:
    client = data["client"]
    session = client.session.save()
    try:
        await client.disconnect()
    except Exception:
        pass
    PENDING.pop(user_id, None)
    await update.message.reply_text(
        "Linked.\n\nYour .session string:\n"
        f"`{session}`\n\nPaste into SESSION_STRING env var.",
        parse_mode="Markdown",
    )
    logger.info("Session generated for user %s", user_id)


def main() -> None:
    app = Application.builder().token(BOT_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("pair", pair))
    app.add_handler(CommandHandler("code", code))
    app.add_handler(CommandHandler("password", password))
    logger.info("Pair bot starting...")
    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()