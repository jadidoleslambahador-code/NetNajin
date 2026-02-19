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
# 🚀 NET NAJIN - PRO CHECKER (Direct 204 Test)
# ==============================================================================

# --- تنظیمات ---
INPUT_FILE = "raw_configs.txt"
OUTPUT_FILE = "working_configs_final.txt"
XRAY_PATH = os.path.join("bin", "xray.exe")

# تارگت تست: آدرس سبک گوگل برای تشخیص عبور از فیلترینگ
TEST_URL = "http://www.gstatic.com/generate_204"
TIMEOUT = 4        # ثانیه (زمان انتظار برای پاسخ)
MAX_WORKERS = 40   # تعداد تست همزمان

# قفل برای چاپ منظم و ذخیره فایل
file_lock = threading.Lock()
print_lock = threading.Lock()

# رنگ‌های ترمینال
class Colors:
    HEADER = '\033[95m'
    OKGREEN = '\033[92m'
    WARNING = '\033[93m'
    FAIL = '\033[91m'
    ENDC = '\033[0m'

def get_free_port():
    """پیدا کردن یک پورت آزاد"""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(('', 0))
        return s.getsockname()[1]

# --- PARSERS ---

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

def is_server_alive(host, port):
    """تست اولیه: آیا پورت باز است؟ (برای جلوگیری از اجرای بیهوده Xray)"""
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(2) 
        result = sock.connect_ex((host, int(port)))
        sock.close()
        return result == 0
    except:
        return False

def check_config(config_link):
    if not config_link: return
    
    # 1. پارس کردن کانفیگ
    outbound = None
    protocol_name = "UNK"
    host, port = "", 0

    try:
        if config_link.startswith("vmess://"): 
            outbound = parse_vmess(config_link)
            protocol_name = "VMess"
        elif config_link.startswith("vless://"): 
            outbound = parse_vless(config_link)
            protocol_name = "VLESS"
            p = urllib.parse.urlparse(config_link)
            host, port = p.hostname, p.port
        elif config_link.startswith("trojan://"): 
            outbound = parse_trojan(config_link)
            protocol_name = "Trojan"
            p = urllib.parse.urlparse(config_link)
            host, port = p.hostname, p.port
    except:
        return

    if not outbound: return

    # 2. تست پینگ سریع (Pre-Check)
    # اگر خودِ سرور خاموش باشه، الکی Xray رو باز نکنیم که CPU درگیر نشه
    if host and port:
        if not is_server_alive(host, port):
            return

    local_port = get_free_port()
    config_filename = f"temp_{local_port}.json"
    process = None

    try:
        # 3. ساخت فایل موقت
        with open(config_filename, "w") as f:
            json.dump(create_xray_config(outbound, local_port), f)

        # 4. اجرای Xray (مخفی)
        startupinfo = subprocess.STARTUPINFO()
        startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW
        
        process = subprocess.Popen(
            [XRAY_PATH, "-c", config_filename],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, startupinfo=startupinfo
        )
        
        time.sleep(0.8) # کمی فرصت برای لود شدن

        # 5. تست اتصال واقعی به گوگل
        proxies = {"http": f"http://127.0.0.1:{local_port}", "https": f"http://127.0.0.1:{local_port}"}
        headers = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/120.0.0.0 Safari/537.36'}
        
        start_time = time.time()
        resp = requests.get(TEST_URL, proxies=proxies, headers=headers, timeout=TIMEOUT)
        
        # کد 204 یعنی فیلترینگ دور زده شد
        if resp.status_code == 204 or resp.status_code == 200:
            duration = round((time.time() - start_time) * 1000)
            
            with print_lock:
                print(f"{Colors.OKGREEN}✅ {protocol_name.ljust(6)} | Ping: {str(duration).rjust(4)}ms | ALIVE!{Colors.ENDC}")
            
            with file_lock:
                with open(OUTPUT_FILE, "a", encoding="utf-8") as f:
                    f.write(config_link + "\n")

    except:
        pass # خطاها رو نادیده بگیر (کانفیگ خراب)
        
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
    # پاک کردن فایل خروجی قبلی
    if os.path.exists(OUTPUT_FILE):
        os.remove(OUTPUT_FILE)

    print(f"{Colors.HEADER}================================================={Colors.ENDC}")
    print(f"{Colors.HEADER}    NET NAJIN - PRO CHECKER (Direct 204)         {Colors.ENDC}")
    print(f"{Colors.HEADER}================================================={Colors.ENDC}")
    print(f"🔥 Target: {TEST_URL}")
    print(f"⚡ Max Workers: {MAX_WORKERS}")
    print(f"{Colors.WARNING}⚠️  VPN Bayad KHAMUSH Bashad!{Colors.ENDC}")
    print("-" * 50)

    if not os.path.exists(INPUT_FILE):
        print(f"{Colors.FAIL}❌ File {INPUT_FILE} peyda nashod!{Colors.ENDC}")
        return

    with open(INPUT_FILE, "r", encoding="utf-8") as f:
        lines = [line.strip() for line in f if line.strip()]

    print(f"📦 Total Configs to Scan: {len(lines)}")
    print("🚀 Starting Engine...")
    
    # اجرای همزمان
    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
        executor.map(check_config, lines)

    print("\n" + "="*50)
    print(f"🎉 Done! Config-haye salem dar: {OUTPUT_FILE}")

if __name__ == "__main__":
    main()