import asyncio
import logging

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode

from config import config
from database.database import async_session_maker
from handlers.admin_handlers import admin_router
from handlers.barber_handlers import barber_router
from handlers.client_handlers import user_private_router
from middlewares.db import DbSessionMiddleware
from middlewares.role import RoleFilterMiddleware

logging.basicConfig(level=logging.INFO)

bot = Bot(token=config.tg_bot.token, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
dp = Dispatcher()

dp.update.outer_middleware(DbSessionMiddleware(session_pool=async_session_maker))
dp.update.middleware(RoleFilterMiddleware(config.tg_bot.admin_ids))
dp.include_router(admin_router)
dp.include_router(barber_router)
dp.include_router(user_private_router)

async def main():
    print('Бот успешно запущен!')
    await bot.delete_webhook(drop_pending_updates=True)
    await dp.start_polling(bot)

if __name__ == '__main__':
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print('Бот остановлен!')