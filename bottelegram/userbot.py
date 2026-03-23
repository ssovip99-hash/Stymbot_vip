import os
import asyncio
import logging
from fb_post import post_album_to_facebook
from telethon import TelegramClient, events
from telethon.tl.types import MessageService
from dotenv import load_dotenv
import re  # เพิ่มบรรทัดนี้ไว้บนสุดกับพวก os, asyncio
load_dotenv()

# Configuration from .env
API_ID = os.getenv('API_ID', '')
API_HASH = os.getenv('API_HASH', '')
# ดึงค่ามาแล้วตัดแบ่งด้วยคอมม่าให้กลายเป็น List
source_channels_raw = os.getenv('SOURCE_CHANNEL', '')
SOURCE_CHANNELS = [c.strip() for c in source_channels_raw.split(',') if c.strip()]
TARGET_CHANNEL = os.getenv('TARGET_CHANNEL', '')
SESSION_NAME = os.getenv('SESSION_NAME', 'reuters_monitor')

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

# Dictionary to buffer media groups (albums)
# Key: grouped_id, Value: list of message objects
media_groups = {}

async def process_media_group(client, grouped_id):
    """
    Waits for all parts of a media group to arrive, downloads them, 
    and re-uploads them as an album to the target channel.
    """
    # Wait a bit to ensure all messages in the group have been received
    await asyncio.sleep(3)
    
    if grouped_id not in media_groups:
        return

    messages = media_groups.pop(grouped_id)
    # Sort messages by id to maintain sequence
    messages.sort(key=lambda m: m.id)
    
    media_paths = []
    caption = ""
    
    logger.info(f"Processing media group {grouped_id} with {len(messages)} items...")
    
    try:
        for msg in messages:
            # Capture the first available non-empty caption
            if msg.text and not caption:
              caption = clean_text(msg.text) # ลบ @ ออกจากแคปชั่นอัลบั้ม
            #fb
            #fb_cation =clean_text_for_facebook(caption)
            #await asyncio.get_event_loop().run_in_executor(
                #None, post_album_to_facebook, fb_cation, [], str(grouped_id))
            if msg.media:
                path = await msg.download_media()
                if path:
                    media_paths.append(path)

        if media_paths:
            # send_file with a list of files creates an album (media group)
            await client.send_file(TARGET_CHANNEL, media_paths, caption=caption)
            await asyncio.get_event_loop().run_in_executor(
                None, post_album_to_facebook, caption, media_paths, str(grouped_id))  # --- เพิ่ม: ส่งเข้า Facebook ---
            logger.info(f"Successfully re-uploaded media group {grouped_id}.")
        elif caption:
            # If for some reason there's no media but there is text
            await client.send_message(TARGET_CHANNEL, "Bot is now Online and Testing!")
            logger.info(f"Re-uploaded text from media group {grouped_id} (no media found).")
            await asyncio.get_event_loop().run_in_executor(
                None, post_album_to_facebook, caption, [], str(grouped_id))  # --- เพิ่ม: ส่งเข้า

    except Exception as e:
        logger.error(f"Error processing media group {grouped_id}: {e}")
    
    finally:
        # Cleanup temporary files
        for path in media_paths:
            try:
                # Type narrowing: ensure path is a string or bytes before os operations
                if isinstance(path, (str, bytes)) and os.path.exists(path):
                    os.remove(path)
            except Exception as cleanup_error:
                logger.warning(f"Failed to delete temp file {path}: {cleanup_error}")
                
def clean_text(text):
    if not text:
        return ""
    # ลบ @username (เช่น @reuters) ออกจากข้อความ
    # re.sub จะหาคำที่เริ่มด้วย @ และตามด้วยตัวอักษร/ตัวเลข แล้วแทนที่ด้วยที่ว่าง
    cleaned = re.sub(r'@\w+', '', text)
    
    # ลบช่องว่างที่อาจจะเหลือเกินมา
    return cleaned.strip()
#def clean_text_for_facebook(text):
    if not text:
        return ""
    # ลบ @username (เช่น @reuters) ออกจากข้อความ
    cleaned = re.sub(r'@\w+', '', text)
    cleaned = re.sub(r'\*\*(.*?)\*\*', r'\1', cleaned)
    cleaned = re.sub(r'\[\[.*?\]\]\(.*?\)', '', cleaned)
    cleaned = re.sub(r'\[.*?\]\(.*?\)', '', cleaned)
    cleaned = re.sub(r'https?://t\.me/\S+', '', cleaned)
    cleaned = re.sub(r'https?://\S+', '', cleaned)
    cleaned = re.sub(r'\n{3,}', '\n\n', cleaned)
    cleaned = re.sub(r' {2,}', ' ', cleaned)
    # ลบช่องว่างที่อาจจะเหลือเกินมา
    return cleaned.strip()
async def main():
    # Validate credentials
    if not API_ID or not API_HASH:
        logger.error("API_ID or API_HASH missing in .env file. Please fill them.")
        return

    try:
        api_id_int = int(API_ID)
    except ValueError:
        logger.error("API_ID must be an integer. Check your .env file.")
        return

    logger.info("Initializing Telegram Client...")
    client = TelegramClient(SESSION_NAME, api_id_int, API_HASH)

    @client.on(events.NewMessage(chats=SOURCE_CHANNELS))
    async def handler(event):
        msg = event.message
        
        # Skip service messages (e.g., channel title changed)
        if isinstance(msg, MessageService):
            return
        cleaned_text = clean_text(msg.text)
        # IGNORE FORWARDS if you only want original content, 
        # but here we are monitoring everything.
        
        # 1. Handle Media Groups (Albums)
        if msg.grouped_id:
            if msg.grouped_id not in media_groups:
                media_groups[msg.grouped_id] = [msg]
                # Start a task to process this group after a delay
                asyncio.create_task(process_media_group(client, msg.grouped_id))
            else:
                media_groups[msg.grouped_id].append(msg)
            return

        # 2. Handle Single Media Messages (not part of a group)
        if msg.media:
            logger.info("Processing single media message...")
            path=None
            try:
                path = await msg.download_media()
                if path:
                    await client.send_file(TARGET_CHANNEL, path, caption=clean_text(msg.text))
                    #await asyncio.get_event_loop().run_in_executor(
                        #None, post_album_to_facebook, clean_text_for_facebook(msg.text), [path], str(msg.id))  # --- เพิ่ม: ส่งเข้า Facebook ---
                    logger.info("Successfully re-uploaded single media message.")
            except Exception as e:
                logger.error(f"Error re-uploading single media message: {e}")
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
                await client.send_message(TARGET_CHANNEL, clean_text(msg.text))
                #await asyncio.get_event_loop().run_in_executor(
                    #None, post_album_to_facebook, clean_text_for_facebook(msg.text), [], str(msg.id))  # --- เพิ่ม: ส่งเข้า Facebook ---
                logger.info("Successfully re-uploaded text message.")
            except Exception as e:
                logger.error(f"Error re-uploading text message: {e}")

    logger.info(f"UserBot is running. Monitoring: {source_channels_raw} -> Target: {TARGET_CHANNEL}")
    
    # Start the client
    await client.start()
    
    # Run until disconnected
    await client.run_until_disconnected()

if __name__ == '__main__':
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("Bot stopped by user.")