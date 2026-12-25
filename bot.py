"""Optional owner-only Telegram interface for a runtime that permits it."""
import asyncio
import logging
import os
from pathlib import Path
import tempfile

from engine import Engine

log = logging.getLogger(__name__)


def credentials(env=None):
    env = os.environ if env is None else env
    token = env.get("TELEGRAM_BOT_TOKEN", "").strip()
    owner = env.get("TELEGRAM_OWNER_ID", "").strip()
    if not token or ":" not in token or not owner.isdecimal() or int(owner) <= 0:
        raise ValueError("Configure TELEGRAM_BOT_TOKEN and numeric TELEGRAM_OWNER_ID privately.")
    return token, int(owner)


def build_application():
    from telegram.ext import Application, CommandHandler, MessageHandler, filters

    token, owner = credentials()
    engine = None
    lock = asyncio.Lock()

    def allowed(update):
        return bool(update.effective_user and update.effective_user.id == owner
                    and update.effective_chat and update.effective_chat.type == "private"
                    and update.effective_message)

    async def start(update, context):
        if allowed(update):
            await update.effective_message.reply_text("MCV Anime Engine: send an English scene description.")

    async def generate(update, context):
        nonlocal engine
        if not allowed(update):
            return
        message = update.effective_message
        prompt = (message.text or "").strip()
        if not prompt:
            return
        if lock.locked():
            await message.reply_text("Busy. Try again after the current video.")
            return
        async with lock:
            try:
                await message.reply_text("Generating... First run may download large model weights.")
                if engine is None:
                    engine = await asyncio.to_thread(Engine)
                with tempfile.TemporaryDirectory() as folder:
                    path = Path(folder) / "anime.mp4"
                    await asyncio.to_thread(engine.generate, prompt[:1500], path)
                    with path.open("rb") as video:
                        await message.reply_video(video=video, write_timeout=120, read_timeout=120)
            except Exception as exc:
                # Do not log tokens, message contents or URLs with credentials.
                log.error("Generation or delivery failed: %s", type(exc).__name__)
                await message.reply_text("Generation failed. Check the local console and CUDA resources.")

    async def error_handler(update, context):
        log.error("Telegram error: %s", type(context.error).__name__)

    app = Application.builder().token(token).concurrent_updates(2).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, generate))
    app.add_error_handler(error_handler)
    return app


def main():
    logging.basicConfig(level=logging.INFO)
    for name in ("httpx", "httpcore", "telegram"):
        logging.getLogger(name).setLevel(logging.WARNING)
    build_application().run_polling(allowed_updates=["message"])


if __name__ == "__main__":
    main()
