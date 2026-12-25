import os
import asyncio
import tempfile
import logging
from telegram.ext import Application, CommandHandler, MessageHandler, filters
from engine import Engine

logging.basicConfig(level=logging.WARNING)
logging.getLogger("httpx").setLevel(logging.WARNING)
owner = int(os.environ["TELEGRAM_OWNER_ID"])
engine = None
lock = asyncio.Lock()

async def start(update, context):
    if update.effective_user.id == owner:
        await update.message.reply_text("MCV Anime Engine: send an English scene description.")

async def generate(update, context):
    global engine
    if update.effective_user.id != owner:
        return
    if lock.locked():
        await update.message.reply_text("Busy. Try again after the current video.")
        return
    async with lock:
        await update.message.reply_text("Generating...")
        try:
            if engine is None:
                engine = await asyncio.to_thread(Engine)
            with tempfile.TemporaryDirectory() as folder:
                path = os.path.join(folder, "anime.mp4")
                await asyncio.to_thread(engine.generate, update.message.text[:1500], path)
                with open(path, "rb") as video:
                    await update.message.reply_video(video=video, write_timeout=120)
        except Exception as exc:
            logging.error("Generation failed: %s", type(exc).__name__)
            await update.message.reply_text("Generation failed. Check the runtime logs.")

if __name__ == "__main__":
    app = Application.builder().token(os.environ["TELEGRAM_BOT_TOKEN"]).concurrent_updates(2).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, generate))
    app.run_polling()
