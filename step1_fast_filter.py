import re
import socket
import threading
import urllib.parse
import base64
import json
import sys
from concurrent.futures import ThreadPoolExecutor

# --- تنظیمات ---
INPUT_FILE = "raw_configs.txt"
OUTPUT_FILE = "alive_configs.txt"
MAX_WORKERS = 50   # تعداد همزمان (چون تست سبکه، 50 تا عالیه)
TIMEOUT = 2        # تایم‌اوت 2 ثانیه برای تشخیص خاموش بودن

# متغیرهای سراسری
alive_configs = []
total_configs = 0
processed_count = 0
lock = threading.Lock()

def get_host_port(link):
    """استخراج آدرس و پورت از لینک کانفیگ"""
    try:
        if link.startswith("vmess://"):
            b64 = link.replace("vmess://", "")
            padding = len(b64) % 4
            if padding: b64 += '=' * (4 - padding)
            decoded = base64.b64decode(b64).decode('utf-8')
            data = json.loads(decoded)
            return data['add'], int(data['port'])
            
        elif link.startswith(("vless://", "trojan://", "ss://")):
            parsed = urllib.parse.urlparse(link)
            return parsed.hostname, parsed.port
            
        return None, None
    except:
        return None, None

def print_progress():
    """نمایش نوار پیشرفت در یک خط ثابت"""
    global processed_count, total_configs
    
    percent = 100 * (processed_count / float(total_configs))
    bar_length = 40
    filled_length = int(bar_length * processed_count // total_configs)
    bar = '█' * filled_length + '-' * (bar_length - filled_length)
    
    # چاپ در همان خط قبلی (بدون رفتن به خط جدید)
    sys.stdout.write(f'\r⏳ Pishraft: |{bar}| {percent:.1f}% ({processed_count}/{total_configs})')
    sys.stdout.flush()

def check_server_alive(config):
    """تست اتصال ساده (TCP Ping) و بروزرسانی پیشرفت"""
    global processed_count
    
    is_alive = False
    host, port = get_host_port(config)
    
    if host and port:
        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.settimeout(TIMEOUT)
            result = sock.connect_ex((host, int(port)))
            sock.close()
            
            if result == 0:
                is_alive = True
        except:
            pass

    with lock:
        if is_alive:
            alive_configs.append(config)
        
        processed_count += 1
        print_progress()

def main():
    global total_configs
    
    print("\n" + "="*60)
    print("🚀 Shoru Marhale 1: Gharbal-gari Sari (TCP Ping)")
    print(f"⚡ Threads: {MAX_WORKERS}")
    print("🔇 Mode: Silent (Bedune Noghte!)")
    print("="*60 + "\n")

    # خواندن فایل
    try:
        with open(INPUT_FILE, "r", encoding="utf-8") as f:
            lines = [line.strip() for line in f if line.strip()]
    except FileNotFoundError:
        print("❌ File raw_configs.txt peyda nashod! Aval code daryaft (fetcher) ro ejra kon.")
        return

    total_configs = len(lines)
    print(f"📦 Tedad kol config-ha baraye baresi: {total_configs}")
    print("-" * 60)

    # اجرای تست‌ها
    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
        executor.map(check_server_alive, lines)

    # رفتن به خط بعد پس از پر شدن نوار پیشرفت
    print("\n" + "-" * 60)
    
    # آمار نهایی
    removed_count = total_configs - len(alive_configs)
    
    print(f"📊 Gozaresh Nahayi:")
    print(f"   🔵 Kol:      {total_configs}")
    print(f"   ✅ Salem:    {len(alive_configs)}")
    print(f"   🗑️  Hazf:     {removed_count}")
    
    # ذخیره فایل
    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        for config in alive_configs:
            f.write(config + "\n")
            
    print("-" * 60)
    print(f"💾 File 'alive_configs.txt' zakhire shod.")
    print("👉 Hala code marhale 2 (Keyfiyat Sanji) ro ejra kon.")

if __name__ == "__main__":
    main()