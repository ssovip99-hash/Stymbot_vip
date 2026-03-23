import requests
import os
import logging
import json
from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger(__name__)

FB_PAGE_ID = os.getenv('FB_PAGE_ID')
FB_PAGE_ACCESS_TOKEN = os.getenv('FB_PAGE_ACCESS_TOKEN')

# ไฟล์เก็บ ID ของโพสต์ล่าสุดที่ส่งไป Facebook แล้ว
FB_LAST_ID_FILE = "fb_last_post_id.txt"

def get_fb_last_id():
    if os.path.exists(FB_LAST_ID_FILE):
        with open(FB_LAST_ID_FILE, "r") as f:
            return f.read().strip()
    return ""

def save_fb_last_id(post_id: str):
    with open(FB_LAST_ID_FILE, "w") as f:
        f.write(post_id)

def post_text_to_facebook(caption: str, post_id: str = None):
    """โพสต์ข้อความลง Facebook Page พร้อมเช็คไม่ให้ซ้ำ"""
    
    # เช็คว่าโพสต์นี้เคยส่งไปแล้วหรือยัง
    if post_id and post_id == get_fb_last_id():
        logger.info(f"⏭️ ข้ามโพสต์ซ้ำ: {post_id}")
        return None

    url = f"https://graph.facebook.com/v19.0/{FB_PAGE_ID}/feed"
    payload = {
        "message": caption,
        "access_token": FB_PAGE_ACCESS_TOKEN,
        "published": "true",
        "privacy": '{"value":"EVERYONE"}'
    }
    try:
        res = requests.post(url, data=payload, timeout=15)
        res.raise_for_status()
        result = res.json()
        logger.info(f"✅ โพสต์ลง Facebook สำเร็จ")
        
        # บันทึก ID ป้องกันโพสต์ซ้ำ
        if post_id:
            save_fb_last_id(post_id)
        
        return result
    except Exception as e:
        logger.error(f"❌ Facebook post error: {e}")
        return None


def post_photo_to_facebook(caption: str, image_path: str, post_id: str = None):
    """โพสต์รูปภาพลง Facebook Page"""
    
    if post_id and post_id == get_fb_last_id():
        logger.info(f"⏭️ ข้ามโพสต์ซ้ำ: {post_id}")
        return None

    url = f"https://graph.facebook.com/v19.0/{FB_PAGE_ID}/photos"
    try:
        with open(image_path, 'rb') as img:
            payload = {"access_token": FB_PAGE_ACCESS_TOKEN, 
                       "caption": caption}
            files = {"source": img}
            res = requests.post(url, data=payload, files=files, timeout=30)
            res.raise_for_status()
            logger.info(f"✅ โพสต์รูปลง Facebook สำเร็จ")
            if post_id:
                save_fb_last_id(post_id)
            return res.json()
    except Exception as e:
        logger.error(f"❌ Facebook photo error: {e}")
        return None


def post_album_to_facebook(caption: str, image_paths: list, post_id: str = None):
    """โพสต์หลายรูป (album) ลง Facebook Page"""
    
    # เช็คซ้ำก่อนเลย
    if post_id and post_id == get_fb_last_id():
        logger.info(f"⏭️ ข้ามโพสต์ซ้ำ: {post_id}")
        return None

    if not image_paths:
        return post_text_to_facebook(caption, post_id)

    if len(image_paths) == 1:
        return post_photo_to_facebook(caption, image_paths[0], post_id)

    # Upload แต่ละรูปก่อน (unpublished)
    photo_ids = []
    upload_url = f"https://graph.facebook.com/v19.0/{FB_PAGE_ID}/photos"

    for path in image_paths:
        if not str(path).lower().endswith(('.jpg', '.jpeg', '.png', '.gif', '.webp')):
            logger.info(f"⏭️ ข้าม file ที่ไม่ใช่รูป: {path}")
            continue
        try:
            with open(path, 'rb') as img:
                res = requests.post(
                    upload_url,
                    data={"access_token": FB_PAGE_ACCESS_TOKEN, "published": "false"},
                    files={"source": img},
                    timeout=30
                )
                res.raise_for_status()
                pid = res.json().get("id")
                if pid:
                    photo_ids.append({"media_fbid": pid})
                    logger.info(f"📤 อัพโหลดรูปสำเร็จ id={pid}")
        except Exception as e:
            logger.error(f"❌ อัพโหลดรูปล้มเหลว {path}: {e}")

    if not photo_ids:
        return post_text_to_facebook(caption, post_id)

    # โพสต์ album
    feed_url = f"https://graph.facebook.com/v19.0/{FB_PAGE_ID}/feed"
    payload = {
        "message": caption,
        "attached_media": json.dumps(photo_ids),
        "access_token": FB_PAGE_ACCESS_TOKEN,
        "privacy": '{"value":"EVERYONE"}'
    }
    try:
        res = requests.post(feed_url, data=payload, timeout=15)
        res.raise_for_status()
        logger.info(f"✅ โพสต์ album {len(photo_ids)} รูปลง Facebook สำเร็จ")
        if post_id:
            save_fb_last_id(post_id)
        return res.json()
    except Exception as e:
        logger.error(f"❌ Facebook album error: {e}")
        return None


if __name__ == "__main__":
    print(f"PAGE_ID: {FB_PAGE_ID}")
    print(f"TOKEN: {FB_PAGE_ACCESS_TOKEN[:20]}...")
    result = post_text_to_facebook("🧪 ทดสอบระบบ Auto-post จาก Bot", post_id="test_001")
    print(f"Result: {result}")