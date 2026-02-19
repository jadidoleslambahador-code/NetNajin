import urllib.parse

INPUT_FILE = "working_configs_dedup.txt"
OUTPUT_FILE = "working_configs_deepclean.txt"

# پارامترهایی که روی ماهیت فنی تأثیر ندارند
IGNORE_PARAMS = {
    "allowInsecure",
    "insecure",
    "fp",
    "note",
    "alpn",  # معمولاً تأثیر عملی ندارد برای تست شما
}

def normalize_config(link: str):
    try:
        link = link.strip()
        if not link:
            return None

        # حذف بخش name
        base = link.split("#")[0]

        parsed = urllib.parse.urlparse(base)
        params = urllib.parse.parse_qs(parsed.query)

        # حذف پارامترهای بی‌اثر
        cleaned_params = {}
        for key, value in params.items():
            if key not in IGNORE_PARAMS:
                cleaned_params[key] = value

        # مرتب‌سازی
        sorted_items = sorted(cleaned_params.items())

        normalized_query = urllib.parse.urlencode(sorted_items, doseq=True)

        # ساخت کلید مقایسه فنی
        fingerprint = (
            parsed.scheme,
            parsed.username,
            parsed.hostname,
            parsed.port,
            parsed.path,
            normalized_query
        )

        return fingerprint

    except:
        return None


def main():
    print("🔥 Starting Deep Clean...")

    seen = {}
    total = 0

    with open(INPUT_FILE, "r", encoding="utf-8") as f:
        lines = f.readlines()

    for line in lines:
        line = line.strip()
        if not line:
            continue

        total += 1
        fingerprint = normalize_config(line)

        if fingerprint and fingerprint not in seen:
            seen[fingerprint] = line

    unique = list(seen.values())

    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        for item in unique:
            f.write(item + "\n")

    print("=" * 50)
    print(f"📦 Total: {total}")
    print(f"🧹 Removed (Deep): {total - len(unique)}")
    print(f"💎 Final Unique: {len(unique)}")
    print(f"📂 Output: {OUTPUT_FILE}")
    print("✅ Deep Clean Complete")


if __name__ == "__main__":
    main()
