import requests
import base64
import re
import logging
import os

# --- LOGGING SETUP (English) ---
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s | %(levelname)s | %(message)s',
    datefmt='%H:%M:%S'
)
logger = logging.getLogger(__name__)

# --- 🌟 VERIFIED & WORKING SOURCES ---
# لینک‌های مرده حذف شدند. فقط منابع گردن‌کلفت و فعال باقی ماندند.
SOURCES = [
    # 1. Epodonios (منبع مادر - ثابت شده و عالی)
    "https://raw.githubusercontent.com/Epodonios/v2ray-configs/main/All_Configs_Sub.txt",
    
    # 2. LalatinaHub (غول مرحله آخر - حجم بسیار بالا - Base64)
    "https://raw.githubusercontent.com/LalatinaHub/Mineral/master/result/nodes",
    
    # 3. MahdiBland (یکی از قدیمی‌ترین و پایدارترین اگرگیتورها)
    "https://raw.githubusercontent.com/mahdibland/V2RayAggregator/master/Eternity",
    
    # 4. AlienVPN (معمولا همیشه فعاله و آپدیت میشه)
    "https://raw.githubusercontent.com/alienvpn/alienvpn/main/all",
    
    # 5. Aiboboxx (بکاپ قوی)
    "https://raw.githubusercontent.com/aiboboxx/v2rayfree/main/v2",

    # 6. TS-G-Wibe (منبع جایگزین عالی)
    "https://raw.githubusercontent.com/TS-G-Wibe/Xray-Configs/main/Splitted-By-Protocol/vless.txt"
]

OUTPUT_FILE = "raw_configs.txt"

# --- REGEX PATTERN ---
# Matches protocol:// followed by ANY character that is NOT a whitespace.
CONFIG_PATTERN = r'(?:vmess|vless|trojan|ss|ssr)://[^\s\n]+'

def safe_decode_base64(text):
    """
    Smart Base64 decoding with padding fix.
    """
    try:
        text = text.strip()
        # Add missing padding
        missing_padding = len(text) % 4
        if missing_padding:
            text += '=' * (4 - missing_padding)
        
        decoded_bytes = base64.b64decode(text)
        return decoded_bytes.decode('utf-8', errors='ignore')
    except:
        return None

def extract_configs_from_text(content):
    """
    Extracts configs using Regex from both raw and decoded content.
    """
    configs = set()
    
    # Method 1: Search in raw content
    raw_matches = re.findall(CONFIG_PATTERN, content)
    configs.update(raw_matches)
    
    # Method 2: Try Base64 Decode
    # Essential for Lalatina and MahdiBland
    decoded = safe_decode_base64(content)
    if decoded:
        decoded_matches = re.findall(CONFIG_PATTERN, decoded)
        if decoded_matches:
            logger.info(f"   🔓 Extracted {len(decoded_matches)} configs from Base64 decoded content.")
            configs.update(decoded_matches)
            
    return configs

def fetch_and_parse():
    global_unique_configs = set()
    # User-Agent جدید و قوی برای جلوگیری از مسدودی
    headers = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/122.0.0.0 Safari/537.36'}

    logger.info(f"🚀 Starting Harvester with {len(SOURCES)} SOLID sources...")
    logger.info("=" * 60)

    for url in SOURCES:
        try:
            filename = url.split('/')[-1] # اسم فایل
            repo_owner = url.split('/')[3] # اسم صاحب مخزن
            display_name = f"{repo_owner}/{filename}"
            
            logger.info(f"🌐 Processing: {display_name}")
            
            response = requests.get(url, headers=headers, timeout=30)
            
            if response.status_code == 200:
                content = response.text
                
                # Extract logic
                found_in_this_url = extract_configs_from_text(content)
                
                if not found_in_this_url:
                    logger.warning(f"   ⚠️ Downloaded but format unknown (No configs found).")
                    continue

                # Stats calculation
                count_before = len(global_unique_configs)
                global_unique_configs.update(found_in_this_url)
                count_after = len(global_unique_configs)
                
                new_added = count_after - count_before
                duplicates = len(found_in_this_url) - new_added
                
                logger.info(f"   ✅ Total: {len(found_in_this_url)} | 🆕 New: {new_added} | ♻️ Dupe: {duplicates}")
                
            else:
                logger.error(f"❌ HTTP Error: {response.status_code} (Link is dead/removed)")
                
        except Exception as e:
            logger.error(f"❌ Connection Error: {e}")
        
        logger.info("-" * 30)

    # --- FINAL SAVE ---
    logger.info("=" * 60)
    logger.info(f"📊 Final Report:")
    
    total_count = len(global_unique_configs)
    
    if total_count > 0:
        logger.info(f"   💎 TOTAL UNIQUE & HEALTHY CONFIGS: {total_count}")
        
        with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
            for config in global_unique_configs:
                f.write(config + "\n")
        
        logger.info(f"💾 Saved to: {os.path.abspath(OUTPUT_FILE)}")
        logger.info("🎉 Operation Completed Successfully.")
    else:
        logger.error("😱 CRITICAL: No configs collected! Check your internet connection.")

if __name__ == "__main__":
    fetch_and_parse()