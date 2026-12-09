import re
import json
import os
from datetime import datetime, timezone
from curl_cffi import requests
from bs4 import BeautifulSoup
from feedgen.feed import FeedGenerator

BASE_URL = "https://www.olehdtv.com"
LIST_URL = f"{BASE_URL}/index.php/vod/type/id/2.html"

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Referer": BASE_URL
}

def fetch_html(url):
    resp = requests.get(url, headers=HEADERS, impersonate="chrome124", timeout=15)
    resp.raise_for_status()
    return resp.text

def extract_m3u8(play_url):
    try:
        html = fetch_html(play_url)
        match = re.search(r'var player_aaaa\s*=\s*(\{.*?\});', html)
        if match:
            data = json.loads(match.group(1))
            return data.get("url", "")
    except Exception as e:
        print(f"略過播放頁 {play_url}: {e}")
    return ""

def main():
    fg = FeedGenerator()
    fg.title("歐樂影院 - 最新劇集")
    fg.link(href=LIST_URL, rel="alternate")
    fg.description("olehdtv.com 自動更新劇集 RSS")
    fg.language("zh-HK")

    html = fetch_html(LIST_URL)
    soup = BeautifulSoup(html, "html.parser")
    items = soup.select(".module-item, .vodlist_item, li.col-md-2")[:15]

    for item in items:
        a_tag = item.select_one("a")
        if not a_tag:
            continue

        title = a_tag.get("title") or a_tag.get_text(strip=True)
        href = a_tag.get("href", "")
        detail_url = href if href.startswith("http") else BASE_URL + href

        img_tag = item.select_one("img")
        poster = ""
        if img_tag:
            poster = img_tag.get("data-original") or img_tag.get("data-src") or img_tag.get("src") or ""
            if poster.startswith("/"):
                poster = BASE_URL + poster

        try:
            detail_html = fetch_html(detail_url)
            detail_soup = BeautifulSoup(detail_html, "html.parser")
            ep_links = detail_soup.select(".module-play-list-link, .content_playlist li a")
            if not ep_links:
                continue

            latest_ep = ep_links[-1]
            ep_name = latest_ep.get_text(strip=True)
            play_href = latest_ep.get("href", "")
            play_url = play_href if play_href.startswith("http") else BASE_URL + play_href

            m3u8_url = extract_m3u8(play_url)

            fe = fg.add_entry()
            fe.id(play_url)
            fe.title(f"{title} - {ep_name}")
            fe.link(href=play_url)
            fe.pubDate(datetime.now(timezone.utc))
            fe.description(f'<img src="{poster}" /><br/>劇名：{title}<br/>集數：{ep_name}')

            if m3u8_url:
                fe.enclosure(url=m3u8_url, length="0", type="application/vnd.apple.mpegurl")
        except Exception as e:
            print(f"處理劇集失敗 {title}: {e}")

    os.makedirs("public", exist_ok=True)
    fg.rss_file("public/dramas.xml", pretty=True)
    print("完成更新 public/dramas.xml")

if __name__ == "__main__":
    main()
