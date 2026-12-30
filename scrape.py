import json
import os
from datetime import datetime, timedelta, timezone
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup

BD_TZ = timezone(timedelta(hours=6))

SOURCES = [
    # আগের সোর্সগুলো
    ("BTEB-Home", "https://bteb.gov.bd/"),
    ("BTEB-Notices", "https://bteb.gov.bd/pages/notices"),
    ("BTEB-Service", "https://service.bteb.gov.bd/"),
    ("DTE", "https://techedu.gov.bd/"),
    ("MoTJ", "https://motj.gov.bd/pages/notices"),
    ("DoT", "https://dot.gov.bd/"),
    # নতুন ১০টা সোর্স
    ("BHB", "https://bhb.portal.gov.bd/"),
    ("SMCIF", "https://smcif.portal.gov.bd/"),
    ("DME", "https://dme.gov.bd/"),
    ("DPE", "https://dpe.gov.bd/"),
    ("DG-Jute", "https://dgjute.gov.bd/"),
    ("CDB", "https://cdb.gov.bd/"),
    ("BJRI", "https://bjri.gov.bd/"),
    ("BTMC", "https://btmc.gov.bd/"),
    ("BJMC", "https://bjmc.gov.bd/"),
    ("BJC", "https://bjc.portal.gov.bd/"),
]

CHANNEL_ID = "-1005753187472"

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Accept-Language": "bn-BD,bn;q=0.9,en-US;q=0.8,en;q=0.7",
}

KEYWORDS = (
    "নোটিশ", "বিজ্ঞপ্তি", "পরীক্ষা", "ফলাফল", "রেজাল্ট", "ভর্তি",
    "সময়সূচি", "সময়সূচি", "ছুটি", "রুটিন", "প্রজ্ঞাপন", "সার্কুলার",
    "notice", "result", "exam", "admission", "tender", "circular", ".pdf"
)

BLOCK_DOMAINS = ("admin.shared.io", "facebook.com", "youtube.com", "twitter.com", "x.com")


def send_tg(text):
    token = os.environ.get("TG_BOT_TOKEN", "").strip()
    targets = [
        os.environ.get("TG_CHAT_ID", "").strip(),
        os.environ.get("TG_GROUP_CHAT_ID", "").strip() or CHANNEL_ID,
    ]
    targets = list(dict.fromkeys([t for t in targets if t]))

    if not token or not targets:
        print("TG env missing")
        return

    for chat_id in targets:
        try:
            r = requests.post(
                f"https://api.telegram.org/bot{token}/sendMessage",
                json={
                    "chat_id": chat_id,
                    "text": text[:4000],
                    "disable_web_page_preview": False,
                },
                timeout=15,
            )
            print(f"tg status ({chat_id}):", r.status_code)
            if r.status_code != 200:
                print(f"tg body ({chat_id}):", r.text[:250])
        except Exception as e:
            print(f"tg error ({chat_id}):", e)


def looks_like_notice(title, href):
    low_t = title.lower()
    low_h = href.lower()
    if not href or href.startswith("#") or href.startswith("javascript:") or href.startswith("mailto:"):
        return False
    if any(d in low_h for d in BLOCK_DOMAINS):
        return False
    if "/2024/" in low_h or "/2025/" in low_h:
        return False
    if low_h.endswith(".pdf") or "/notices/" in low_h or "/notice" in low_h:
        return True
    return any(k in low_t or k in low_h for k in KEYWORDS)


def fetch_items():
    items = []
    seen_pairs = set()
    now_str = datetime.now(BD_TZ).strftime("%Y-%m-%d %I:%M %p")

    for name, url in SOURCES:
        try:
            r = requests.get(url, headers=HEADERS, timeout=25, verify=True)
            r.raise_for_status()
            soup = BeautifulSoup(r.text, "html.parser")

            anchors = soup.select("table a[href], .notice a[href], .list-group a[href], main a[href]")
            if len(anchors) < 3:
                anchors = soup.select("a[href]")

            count = 0
            for a in anchors:
                title = " ".join(a.get_text().split())
                raw_href = (a.get("href") or "").strip()
                href = urljoin(url, raw_href)

                if len(title) < 10 or not looks_like_notice(title, href):
                    continue

                pair = (name, href)
                if pair in seen_pairs:
                    continue

                seen_pairs.add(pair)
                items.append({
                    "source": name,
                    "title": title[:220],
                    "link": href,
                    "scraped_at": now_str,
                })
                count += 1
                if count >= 20:
                    break

            print(f"fetched {name}: {count} items")
        except Exception as e:
            print(f"fetch error: {name} -> {e}")

    return items


def load_old_news(path="news.json"):
    if not os.path.exists(path):
        return []
    try:
        with open(path, "r", encoding="utf-8") as f:
            raw = f.read().strip()
        if not raw:
            return []
        data = json.loads(raw)
        return data if isinstance(data, list) else []
    except Exception as e:
        print("old news load warning:", e)
        return []


def main():
    old = load_old_news("news.json")
    old_links = {x.get("link") for x in old if isinstance(x, dict)}
    fresh = fetch_items()

    merged = list(old)
    merged_links = {x.get("link") for x in merged if isinstance(x, dict)}
    new_items = []

    for x in fresh:
        if x["link"] not in merged_links:
            merged.append(x)
            merged_links.add(x["link"])
            new_items.append(x)

    with open("news.json", "w", encoding="utf-8") as f:
        json.dump(merged, f, ensure_ascii=False, indent=2)

    if not old_links:
        send_tg(f"টেক্সটাইল হেল্পলাইন নোটিশ বট আপডেট হয়েছে ({len(merged)}টি আইটেম বেসলাইনে সেভ)।")
        return

    for x in new_items[:15]:
        send_tg(f"[{x['source']}] {x['title']}\nসময়: {x['scraped_at']}\n{x['link']}")


if __name__ == "__main__":
    main()
