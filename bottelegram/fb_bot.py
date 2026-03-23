import feedparser
import time
import os
import requests
import logging
from dotenv import load_dotenv

# 1. ตั้งค่า Logging ให้ดูเป็นระบบ
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[logging.FileHandler("fb_to_tg.log", encoding='utf-8'),logging.StreamHandler()]
)
logger = logging.getLogger(__name__)

load_dotenv()

# Configuration
TELEGRAM_TOKEN = os.getenv('TELEGRAM_TOKEN')
TARGET_CHANNEL = os.getenv('TARGET_CHANNEL')
FB_RSS_URL = "https://rss.app/feeds/3H8iHj2xprzTE9Gw.xml"
CHECK_INTERVAL = 600
ID_FILE = "last_entry_id.txt" # ไฟล์เก็บ ID ล่าสุด

def get_last_id( ):
    """ดึง ID ล่าสุดจากไฟล์"""
    if os.path.exists(ID_FILE):
        with open(ID_FILE, "r") as f:
            return f.read().strip()
    return ""

def save_last_id(entry_id):
    """บันทึก ID ล่าสุดลงไฟล์"""
    with open(ID_FILE, "w") as f:
        f.write(entry_id)

def send_to_telegram(title, link):
    """ส่งเฉพาะเนื้อหาข่าว โดยไม่มีลิงก์เชื่อมไปยัง Facebook"""
    
    # แก้ไขตรงนี้: เอาส่วน 🔗 <a href='{link}'>...</a> ออก
    # และใช้เฉพาะ title หรือเนื้อหาที่ต้องการ
    message = f"<b>{title}</b>"
    
    url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage"
    payload = {
        "chat_id": TARGET_CHANNEL,
        "text": message,
        "parse_mode": "HTML",
        "disable_web_page_preview": True # ปิดการแสดงพรีวิวลิงก์ (เพราะเราไม่ต้องการลิงก์แล้ว )
    }
    
    try:
        response = requests.post(url, json=payload, timeout=15)
        response.raise_for_status()
        logger.info(f"✅ ส่งเนื้อหาสำเร็จ (ไม่มีลิงก์): {title[:50]}...")
    except requests.exceptions.RequestException as e:
        logger.error(f"❌ Error: {e}")


def main():
    logger.info("🚀 บอท Facebook to Telegram เริ่มทำงาน (Professional Mode)...")
    last_entry_id = get_last_id()

    while True:
        try:
            feed = feedparser.parse(FB_RSS_URL)
            
            # ตรวจสอบว่าดึง Feed สำเร็จหรือไม่
            if feed.bozo:
                logger.warning("⚠️ ไม่สามารถดึงข้อมูลจาก RSS ได้ชั่วคราว...")
            elif feed.entries:
                latest_entry = feed.entries[0]
                current_id = latest_entry.id
                
                if current_id != last_entry_id:
                    send_to_telegram(latest_entry.title, latest_entry.link)
                    last_entry_id = current_id
                    save_last_id(current_id)
                else:
                    logger.info("💤 ยังไม่มีโพสต์ใหม่...")
            
        except Exception as e:
            logger.error(f"🔥 เกิดข้อผิดพลาดที่ไม่คาดคิด: {e}")

        time.sleep(CHECK_INTERVAL)

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        logger.info("🛑 บอทหยุดทำงานโดยผู้ใช้")
