@echo off
echo ==================================================
echo 🛑 DAR HALE MOTAVAGHEF KARDAN HAME CHIZ...
echo ==================================================

:: 1. بستن زورکی تمام پایتون‌های باز
taskkill /F /IM python.exe /T
echo ✅ Python ha baste shodand.

:: 2. بستن زورکی تمام xray های باز (مهمترین بخش)
taskkill /F /IM xray.exe /T
echo ✅ Xray ha koshte shodand!

:: 3. پاک کردن فایل‌های موقت اضافی که هارد رو پر کردن
del /Q temp_*.json
echo ✅ File haye ezafi (temp_*.json) pak shodand.

echo ==================================================
echo 🎉 Hame chiz tamiz va reset shod!
echo Hala mitooni dobare az aval shoru koni.
echo ==================================================
pause