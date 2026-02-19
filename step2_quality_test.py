import os
import json
import subprocess
import requests
import threading
import time
import socket
import base64
import urllib.parse
from concurrent.futures import ThreadPoolExecutor

# ==============================================================================
# 💎 NET NAJIN - STEP 2: QUALITY CONTROL (HTTPS TEST)
# ==============================================================================

# --- تنظیمات ---
INPUT_FILE = "alive_configs.txt"       # خروجی مرحله قبل
OUTPUT_FILE = "working_configs_final.txt" # خروجی نهایی
XRAY_PATH = os.path.join("bin", "xray.exe")

# تست واقعی: اتصال امن به گوگل (اگر این باز شود، اینستاگرام هم باز می‌شود)
TEST_URL = "https://www.google.com" 

# تنظیمات بهینه شده برای لپ‌تاپ مدل 2014 (Intel Core i7-4710MQ + 5.5GB RAM)
TIMEOUT = 4        # 4 ثانیه فرصت برای لود کردن گوگل (برای حفظ کیفیت)
MAX_WORKERS = 12   # افزایش به 20 (تعادل بین سرعت بالا و عدم فریز شدن سیستم)

# لیست نهایی
valid_configs = []

# قفل‌ها برای جلوگیری از تداخل
file_lock = threading.Lock()
print_lock = threading.Lock()

class Colors:
    OKGREEN = '\033[92m'
    OKCYAN = '\033[96m'
    WARNING = '\033[93m'
    FAIL = '\033[91m'
    ENDC = '\033[0m'

def get_free_port():
    """پیدا کردن یک پورت آزاد"""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(('', 0))
        return s.getsockname()[1]

def wait_for_xray_start(port, max_wait=2.0):
    """
    بررسی هوشمند پورت:
    به جای صبر کردن ثابت، چک میکند که آیا پورت باز شده است یا خیر.
    این کار سرعت را روی سیستم‌های سریع بالا میبرد و روی سیستم‌های کند ایمن است.
    """
    start_time = time.time()
    while time.time() - start_time < max_wait:
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                s.settimeout(0.1)
                if s.connect_ex(('127.0.0.1', port)) == 0:
                    return True # پورت باز شد، برو بریم!
        except:
            pass
        time.sleep(0.05) # وقفه کوتاه 50 میلی‌ثانیه‌ای
    return False

# --- PARSERS (تبدیل لینک به فرمت Xray) ---
def parse_vmess(link):
    try:
        b64 = link.replace("vmess://", "")
        padding = len(b64) % 4
        if padding: b64 += '=' * (4 - padding)
        decoded = base64.b64decode(b64).decode('utf-8')
        data = json.loads(decoded)
        return {
            "protocol": "vmess",
            "settings": {
                "vnext": [{"address": data['add'], "port": int(data['port']), "users": [{"id": data['id'], "alterId": int(data.get('aid', 0)), "security": "auto"}]}]
            },
            "streamSettings": {
                "network": data.get('net', 'tcp'),
                "security": data.get('tls', ''),
                "wsSettings": {"path": data.get('path', ''), "headers": {"Host": data.get('host', '')}} if data.get('net') == 'ws' else None,
                "grpcSettings": {"serviceName": data.get('path', '')} if data.get('net') == 'grpc' else None
            }
        }
    except: return None

def parse_vless(link):
    try:
        parsed = urllib.parse.urlparse(link)
        params = urllib.parse.parse_qs(parsed.query)
        return {
            "protocol": "vless",
            "settings": {
                "vnext": [{"address": parsed.hostname, "port": parsed.port, "users": [{"id": parsed.username, "encryption": "none"}]}]
            },
            "streamSettings": {
                "network": params.get('type', ['tcp'])[0],
                "security": params.get('security', ['none'])[0],
                "realitySettings": {"publicKey": params.get('pbk', [''])[0], "fingerprint": params.get('fp', ['chrome'])[0], "serverName": params.get('sni', [''])[0], "shortId": params.get('sid', [''])[0]} if params.get('security', [''])[0] == 'reality' else None,
                "tlsSettings": {"serverName": params.get('sni', [''])[0]} if params.get('security', [''])[0] == 'tls' else None,
                "wsSettings": {"path": params.get('path', ['/'])[0], "headers": {"Host": params.get('host', [''])[0]}} if params.get('type', [''])[0] == 'ws' else None,
                "grpcSettings": {"serviceName": params.get('serviceName', [''])[0]} if params.get('type', [''])[0] == 'grpc' else None
            }
        }
    except: return None

def parse_trojan(link):
    try:
        parsed = urllib.parse.urlparse(link)
        params = urllib.parse.parse_qs(parsed.query)
        return {
            "protocol": "trojan",
            "settings": {
                "servers": [{"address": parsed.hostname, "port": parsed.port, "password": parsed.username}]
            },
            "streamSettings": {
                "network": params.get('type', ['tcp'])[0],
                "security": params.get('security', ['tls'])[0],
                "tlsSettings": {"serverName": params.get('sni', [''])[0]} if params.get('security', ['tls'])[0] == 'tls' else None,
                "wsSettings": {"path": params.get('path', ['/'])[0], "headers": {"Host": params.get('host', [''])[0]}} if params.get('type', [''])[0] == 'ws' else None,
                "grpcSettings": {"serviceName": params.get('serviceName', [''])[0]} if params.get('type', [''])[0] == 'grpc' else None
            }
        }
    except: return None

def create_xray_config(outbound, local_port):
    return {
        "log": {"loglevel": "none"},
        "inbounds": [{"port": local_port, "protocol": "http", "settings": {"timeout": TIMEOUT}}],
        "outbounds": [outbound]
    }

# --- ENGINE ---
def test_config_quality(config_link):
    if not config_link: return
    
    # تشخیص پروتکل
    outbound = None
    protocol_name = "UNK"
    try:
        if config_link.startswith("vmess://"): 
            outbound = parse_vmess(config_link)
            protocol_name = "VMess"
        elif config_link.startswith("vless://"): 
            outbound = parse_vless(config_link)
            protocol_name = "VLESS"
        elif config_link.startswith("trojan://"): 
            outbound = parse_trojan(config_link)
            protocol_name = "Trojan"
    except:
        return

    if not outbound: return

    local_port = get_free_port()
    config_filename = f"temp_{local_port}.json"
    process = None

    try:
        # ساخت فایل کانفیگ موقت
        with open(config_filename, "w") as f:
            json.dump(create_xray_config(outbound, local_port), f)

        # اجرای Xray
        startupinfo = subprocess.STARTUPINFO()
        startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW
        
        process = subprocess.Popen(
            [XRAY_PATH, "-c", config_filename],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, startupinfo=startupinfo
        )
        
        # --- تغییر مهم: انتظار هوشمند ---
        # به جای خوابیدن ثابت، چک میکنیم پورت کی باز میشه
        if not wait_for_xray_start(local_port):
            # اگر بعد از 2 ثانیه باز نشد، یعنی هسته مشکل داره یا خیلی کنده
            return 

        # تست HTTPS واقعی
        proxies = {"http": f"http://127.0.0.1:{local_port}", "https": f"http://127.0.0.1:{local_port}"}
        headers = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/120.0.0.0 Safari/537.36'}
        
        start_time = time.time()
        try:
            resp = requests.get(TEST_URL, proxies=proxies, headers=headers, timeout=TIMEOUT)
            
            if resp.status_code == 200:
                duration = round((time.time() - start_time) * 1000)
                
                if duration < 1000:
                    color = Colors.OKGREEN
                    msg = "HIGH QUALITY 🚀"
                elif duration < 2500:
                    color = Colors.OKCYAN
                    msg = "GOOD ✨"
                else:
                    color = Colors.WARNING
                    msg = "NORMAL"

                with print_lock:
                    print(f"{color}✅ {protocol_name.ljust(6)} | Speed: {str(duration).rjust(4)}ms | {msg}{Colors.ENDC}")
                
                with file_lock:
                    valid_configs.append({"link": config_link, "ping": duration})
        except:
            # تایم اوت یا ارور شبکه
            pass
        
    except:
        pass
        
    finally:
        # پاکسازی
        if process:
            try: 
                process.terminate()
                process.wait(timeout=0.5)
            except:
                process.kill()
        
        try: os.remove(config_filename)
        except: pass

def main():
    print(f"{Colors.OKCYAN}🚀 Shoru marhale 2: Test Keyfiyat (HTTPS Google Test){Colors.ENDC}")
    print(f"⚡ Max Workers: {MAX_WORKERS} (Optimized for i7-4710MQ)")
    print(f"🎯 Target: {TEST_URL}")
    print("-" * 50)

    if not os.path.exists(INPUT_FILE):
        print(f"{Colors.FAIL}❌ File {INPUT_FILE} peyda nashod! Aval marhale 1 ro ejra kon.{Colors.ENDC}")
        return

    with open(INPUT_FILE, "r", encoding="utf-8") as f:
        lines = [line.strip() for line in f if line.strip()]

    print(f"📦 Config-haye zende az marhale ghabl: {len(lines)}")
    print("⏳ Dar hale test... (Smart Mode Activated)")

    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
        executor.map(test_config_quality, lines)

    print("\n" + "="*50)
    print(f"🔄 Moratab sazi bar asas sorat...")
    
    # مرتب‌سازی: سریع‌ترین‌ها اول لیست
    valid_configs.sort(key=lambda x: x['ping'])

    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        for item in valid_configs:
            f.write(item['link'] + "\n")

    print(f"{Colors.OKGREEN}🎉 TAMAM SHOD!{Colors.ENDC}")
    print(f"💎 Tedad config-haye ba keyfiyat: {len(valid_configs)}")
    print(f"📂 Khrooji nahayi: {OUTPUT_FILE}")
    print("✅ In file ro mitooni mostaghim be robot bedi.")

if __name__ == "__main__":
    main()