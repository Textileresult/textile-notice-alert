import json, os, requests
from bs4 import BeautifulSoup

SOURCES = [
    ("BTEB", "https://bteb.gov.bd/"),
    ("DTE", "https://techedu.gov.bd/"),
    ("DoT", "https://dot.gov.bd/"),
]

def send_tg(text):
    token = os.environ.get("TG_BOT_TOKEN", "").strip()
    chat_id = os.environ.get("TG_CHAT_ID", "").strip()
    if not token or not chat_id:
        print("TG env missing")
        return
    try:
        r = requests.post(
            f"https://api.telegram.org/bot{token}/sendMessage",
            json={"chat_id": chat_id, "text": text, "disable_web_page_preview": False},
            timeout=15,
        )
        print("tg status:", r.status_code)
    except Exception as e:
        print("tg error:", e)

def fetch_items():
    items = []
    for name, url in SOURCES:
        try:
            r = requests.get(url, timeout=20)
            soup = BeautifulSoup(r.text, "html.parser")
            for a in soup.select("a[href]")[:15]:
                title = " ".join(a.get_text().split())
                href = a.get("href", "").strip()
                if len(title) >= 12 and href:
                    if href.startswith("/"):
                        href = url.rstrip("/") + href
                    items.append({"source": name, "title": title[:180], "link": href})
        except Exception as e:
            print("fetch error:", name, e)
    return items

def main():
    old = []
    if os.path.exists("news.json"):
        with open("news.json", "r", encoding="utf-8") as f:
            old = json.load(f)

    old_links = {x.get("link") for x in old}
    fresh = fetch_items()

    with open("news.json", "w", encoding="utf-8") as f:
        json.dump(fresh, f, ensure_ascii=False, indent=2)

    if not old:
        send_tg("টেক্সটাইল হেল্পলাইন নোটিশ বট চালু হয়েছে (প্রথম বেসলাইন সেভ)।")
        return

    new_items = [x for x in fresh if x["link"] not in old_links][:5]
    for x in new_items:
        send_tg(f"[{x['source']}] {x['title']}\n{x['link']}")

if __name__ == "__main__":
    main()
