import os
import requests
import zipfile
import io

# تنظیمات
XRAY_VERSION = "v1.8.24"  # نسخه پایدار و عالی
DOWNLOAD_URL = f"https://github.com/XTLS/Xray-core/releases/download/{XRAY_VERSION}/Xray-windows-64.zip"
INSTALL_DIR = "bin"

def setup_xray():
    print(f"--- 🚀 Shoruam download Xray Core ({XRAY_VERSION}) ---")
    print(f"🔗 Link: {DOWNLOAD_URL}")
    
    # ساخت پوشه bin اگر نباشد
    if not os.path.exists(INSTALL_DIR):
        os.makedirs(INSTALL_DIR)
        print(f"📁 Pushe '{INSTALL_DIR}' sakhte shod.")

    try:
        # دانلود فایل
        print("⏳ Dar hale download... (Sabr konid)")
        response = requests.get(DOWNLOAD_URL, stream=True)
        response.raise_for_status()
        
        # استخراج فایل زیپ
        print("📦 Dar hale estekhraj file zip...")
        with zipfile.ZipFile(io.BytesIO(response.content)) as z:
            # فقط فایل‌های مهم رو می‌کشیم بیرون
            for file_info in z.infolist():
                if file_info.filename in ["xray.exe", "geoip.dat", "geosite.dat"]:
                    z.extract(file_info, INSTALL_DIR)
                    print(f"✅ Estekhraj shod: {file_info.filename}")

        print("\n🎉 Tamam! Xray Core ba movafaghiat nasb shod.")
        print(f"📍 Location: {os.path.abspath(INSTALL_DIR)}")
        
    except Exception as e:
        print(f"\n❌ Error dar download ya nasb: {e}")
        print("⚠️ Lotfan check konid ke VPN roshan bashad.")

if __name__ == "__main__":
    setup_xray()