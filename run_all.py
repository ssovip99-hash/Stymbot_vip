import subprocess
import sys
import time
import logging

# ตั้งค่า Logging สำหรับตัวควบคุมหลัก
logging.basicConfig(level=logging.INFO, format='%(asctime)s - [MASTER] %(message)s')
# รายชื่อไฟล์ที่ต้องการรัน
# ระบุ path ให้ถูกต้องตามโครงสร้างโฟลเดอร์ของคุณ
SCRIPTS = [
    'bottelegram/userbot.py', 
    'bottelegram/fb_bot.py',
    'bottelegram/dny.py'
]
def run_script(script_name):
    """ฟังก์ชันสำหรับเริ่มรันสคริปต์แบบ Subprocess"""
    return subprocess.Popen([sys.executable, script_name])
def main():
    processes = {script: run_script(script) for script in SCRIPTS}
    logging.info(f"Started all bots: {', '.join(SCRIPTS)}")
    try:
        while True:
            time.sleep(5)  # ตรวจสอบสถานะทุกๆ 5 วินาที
            for script, proc in processes.items():
                # ถ้า poll() ไม่เป็น None แปลว่าโปรแกรมหยุดทำงาน
                if proc.poll() is not None:
                    logging.warning(f"⚠️ {script} stopped working. Restarting...")
                    processes[script] = run_script(script)

    except KeyboardInterrupt:
        logging.info("🛑 Stopping all bots...")
        for proc in processes.values():
            proc.terminate()
        logging.info("All bots stopped successfully.")

if __name__ == "__main__":
    main()