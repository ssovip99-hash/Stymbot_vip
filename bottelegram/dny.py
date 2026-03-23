import os
import asyncio
import logging
from fb_post import post_album_to_facebook
from telethon import TelegramClient, events
from telethon.tl.types import MessageService
from dotenv import load_dotenv
import re
load_dotenv()

# Configuration from .env
API_ID = os.getenv('API_ID', '')
API_HASH = os.getenv('API_HASH', '')
source_channels_raw = os.getenv('ASIA_CHANNEL', '')
ASIA_CHANNEL = [c.strip() for c in source_channels_raw.split(',') if c.strip()]
CHANNEL_DONGNAN = os.getenv('CHANNEL_DONGNAN', '')
SESSION_NAME_DONG = os.getenv('SESSION_NAME_DONG', 'SESSION_DONG_monitor')

# Setup Logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("userbot.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# ============================================================
# คำที่บ่งบอกว่าเป็นโฆษณา — ถ้าเจอคำเหล่านี้จะข้ามโพสต์ทันที
# ============================================================
AD_KEYWORDS = [
    '#付费广告', '#广告', 'G7COMBOT', 'WWWG7COM', 'G71111.TOP',
    '上押', '爆彩金', '免费点击领取', '一键登录', '无需注册',
    '入款笔笔送', '点查看', '爆奖大哥', '连胜大哥', '天选之子',
    '#全球盘', '电子台', '高爆电子', '付费广告', '投注',
]

def is_advertisement(text: str) -> bool:
    """ตรวจสอบว่าข้อความเป็นโฆษณาหรือไม่"""
    if not text:
        return False
    for keyword in AD_KEYWORDS:
        if keyword in text:
            logger.info(f"⛔ Skipped AD post (keyword: {keyword})")
            return True
    return False

# ============================================================
# ทำความสะอาดข้อความก่อนส่ง
# ============================================================
def clean_text(text: str) -> str:
    if not text:
        return ""
    # ✅ จับทั้ง t.me/+xxx และ https://t.me/+xxx
    cleaned = re.sub(r'(?:https?://)?t\.me/\+\S+', 'https://t.me/+SGs54_23t48zMGFl', text)
    # ✅ จับทั้ง t.me/xxx และ https://t.me/xxx
    cleaned = re.sub(r'(?:https?://)?t\.me/\S+', 'https://t.me/+SGs54_23t48zMGFl', cleaned)
    # แทนที่ @username ด้วย @dongnanyazh01
    cleaned = re.sub(r'@\w+', '@dongnanyazh01', cleaned)
    return cleaned.strip()

def clean_text_for_facebook(text: str) -> str:
    if not text:
        return ""
    # แทนที่ลิงก์ t.me ทุกรูปแบบด้วยลิงก์ของเรา
    cleaned = re.sub(r'https?://t\.me/\+\S+', 'https://t.me/+SGs54_23t48zMGFl', text)
    cleaned = re.sub(r'https?://t\.me/\S+', 'https://t.me/+SGs54_23t48zMGFl', cleaned)
    # แทนที่ @username ทุกตัวด้วย @dongnanyazh01
    cleaned = re.sub(r'@\w+', '@dongnanyazh01', cleaned)
    # ลบ Markdown และลิงก์อื่นๆ
    cleaned = re.sub(r'\*\*(.*?)\*\*', r'\1', cleaned)
    cleaned = re.sub(r'\[\[.*?\]\]\(.*?\)', '', cleaned)
    cleaned = re.sub(r'\[.*?\]\(.*?\)', '', cleaned)
    cleaned = re.sub(r'https?://\S+', '', cleaned)
    cleaned = re.sub(r'\n{3,}', '\n\n', cleaned)
    cleaned = re.sub(r' {2,}', ' ', cleaned)
    return cleaned.strip()

# ============================================================
# Dictionary to buffer media groups (albums)
# ============================================================
media_groups = {}

async def process_media_group(client, grouped_id):
    """รอให้ครบ album แล้วส่งพร้อมกัน"""
    await asyncio.sleep(3)

    if grouped_id not in media_groups:
        return

    messages = media_groups.pop(grouped_id)
    messages.sort(key=lambda m: m.id)

    media_paths = []
    caption = ""

    logger.info(f"Processing media group {grouped_id} with {len(messages)} items...")

    try:
        # ดึง caption จากข้อความแรกที่มี
        for msg in messages:
            if msg.text and not caption:
                caption = msg.text  # เก็บข้อความดิบไว้ก่อน

        # ✅ กรองโฆษณาก่อนดาวน์โหลดไฟล์
        if is_advertisement(caption):
            logger.info(f"⛔ Skipped AD media group {grouped_id}")
            return

        # ทำความสะอาด caption
        caption = clean_text(caption)

        for msg in messages:
            if msg.media:
                path = await msg.download_media()
                if path:
                    media_paths.append(path)

        if media_paths:
            await client.send_file(CHANNEL_DONGNAN, media_paths, caption=caption)
            await asyncio.get_event_loop().run_in_executor(
                None, post_album_to_facebook, caption, media_paths, str(grouped_id))
            logger.info(f"✅ Successfully re-uploaded media group {grouped_id}.")
        elif caption:
            await client.send_message(CHANNEL_DONGNAN, caption)
            logger.info(f"✅ Re-uploaded text from media group {grouped_id} (no media found).")
            await asyncio.get_event_loop().run_in_executor(
                None, post_album_to_facebook, caption, [], str(grouped_id))

    except Exception as e:
        logger.error(f"Error processing media group {grouped_id}: {e}")

    finally:
        for path in media_paths:
            try:
                if isinstance(path, (str, bytes)) and os.path.exists(path):
                    os.remove(path)
            except Exception as cleanup_error:
                logger.warning(f"Failed to delete temp file {path}: {cleanup_error}")


async def main():
    if not API_ID or not API_HASH:
        logger.error("API_ID or API_HASH missing in .env file.")
        return

    try:
        api_id_int = int(API_ID)
    except ValueError:
        logger.error("API_ID must be an integer.")
        return

    logger.info("Initializing Telegram Client...")
    client = TelegramClient(SESSION_NAME_DONG, api_id_int, API_HASH)

    @client.on(events.NewMessage(chats=ASIA_CHANNEL))
    async def handler(event):
        msg = event.message

        # ข้ามข้อความ service
        if isinstance(msg, MessageService):
            return

        # ✅ กรองโฆษณาก่อนทำอะไรทั้งหมด
        if is_advertisement(msg.text):
            return

        # 1. Handle Media Groups (Albums)
        if msg.grouped_id:
            if msg.grouped_id not in media_groups:
                media_groups[msg.grouped_id] = [msg]
                asyncio.create_task(process_media_group(client, msg.grouped_id))
            else:
                media_groups[msg.grouped_id].append(msg)
            return

        # 2. Handle Single Media Messages
        if msg.media:
            logger.info("Processing single media message...")
            path = None
            try:
                path = await msg.download_media()
                if path:
                    await client.send_file(CHANNEL_DONGNAN, path, caption=clean_text(msg.text))
                    logger.info("✅ Successfully re-uploaded single media message.")
            except Exception as e:
                logger.error(f"Error re-uploading single media: {e}")
            finally:
                if path and isinstance(path, (str, bytes)) and os.path.exists(path):
                    try:
                        os.remove(path)
                    except Exception as cleanup_error:
                        logger.warning(f"Failed to delete temp file {path}: {cleanup_error}")
            return

        # 3. Handle Text-only Messages
        if msg.text:
            try:
                await client.send_message(CHANNEL_DONGNAN, clean_text(msg.text))
                logger.info("✅ Successfully re-uploaded text message.")
            except Exception as e:
                logger.error(f"Error re-uploading text: {e}")

    logger.info(f"UserBot is running. Monitoring: {source_channels_raw} -> Target: {CHANNEL_DONGNAN}")
    await client.start()
    await client.run_until_disconnected()


if __name__ == '__main__':
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("Bot stopped by user.")