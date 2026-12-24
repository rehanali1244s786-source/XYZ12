#!/usr/bin/env python3
"""Railway entrypoint. Runs pair bot + userbot concurrently."""
import asyncio
import logging
import os
import sys
from dotenv import load_dotenv

load_dotenv()
logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger("start")

SESSION_STRING = os.getenv("SESSION_STRING", "").strip()

async def run_pair_bot():
    import pair_bot
    pair_bot.main()  # blocks via run_polling

def run_userbot_sync():
    import userbot
    userbot.client.loop.run_until_complete(userbot.main())

def main():
    if not SESSION_STRING:
        logger.warning("SESSION_STRING empty — pair bot only.")
        import pair_bot
        pair_bot.main()
        return

    logger.info("Starting pair bot + userbot.")
    # run pair bot in a thread (it owns its own asyncio loop)
    import threading
    t = threading.Thread(target=run_pair_bot, daemon=True)
    t.start()
    # userbot on main thread
    run_userbot_sync()

if __name__ == "__main__":
    main()