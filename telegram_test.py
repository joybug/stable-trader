import asyncio
from util.utils import Utils
from const.bithumb_consts import Consts
# import requests
# import asyncio
# import telegram
# from const.bithumb_consts import Consts
# def send_telegram(token: str, chat_id: int | str, text: str):
#     url = f"https://api.telegram.org/bot{token}/sendMessage"
#     payload = {"chat_id": chat_id, "text": text}
#     r = requests.post(url, data=payload, timeout=10)
#     r.raise_for_status()
#     return r.json()

# async def main():
#     bot = telegram.Bot(token=Consts.TELEGRAM_TOKEN)
#     await bot.send_message(chat_id=Consts.TELEGRAM_CHAT_ID, text="Hello from python-telegram-bot!")

# # 사용 예 1 requests 사용
# TOKEN = Consts.TELEGRAM_TOKEN
# CHAT_ID = Consts.TELEGRAM_CHAT_ID
# send_telegram(TOKEN, CHAT_ID, "Wow, send message to telegram!")

# # 사용 예 2 python-telegram-bot 사용
# asyncio.run(main())

asyncio.run(Utils.send_telegram(Consts,"This is a test message!"))
print("Telegram message sent!")
