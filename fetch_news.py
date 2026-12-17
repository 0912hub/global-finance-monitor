
import json
import time
import re
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError
from xml.etree import ElementTree as ET
from email.utils import parsedate_to_datetime
from html import unescape


OUTPUT_FILE = Path("data/news.json")

# 新闻来源：彭博社、路透社（Google News）、CNBC
RSS_FEEDS = [
    {
        "name": "Bloomberg",
        "url": "https://feeds.bloomberg.com/news.rss",
        "region": "全球",
    },
    {
        "name": "Reuters",
        "url": "https://news.google.com/rss/search?q=when:24h+site:reuters.com&ceid=US:en&hl=en-US&gl=US",
        "region": "全球",
    },
    {
        "name": "CNBC",
        "url": "https://www.cnbc.com/id/100003114/device/rss/rss.html",
        "region": "美国",
    },
]

MAX_RETRIES = 2


def clean_text(value):
    if not value:
        return ""

    value = re.sub(r"<[^>]+>", "", value)
    return unescape(value).strip()


def parse_date(value):
    if not value:
        return ""

    try:
        return parsedate_to_datetime(value).isoformat()
    except Exception:
        return value


def fetch_feed(feed):
    request = Request(
        feed["url"],
        headers={
            "User-Agent": "Mozilla/5.0 GlobalFinanceMonitor/1.0",
            "Accept": "application/rss+xml, application/xml, text/xml",
        },
    )

    for attempt in range(MAX_RETRIES + 1):
        try:
            with urlopen(request, timeout=30) as response:
                content = response.read()

            root = ET.fromstring(content)

            items = root.findall(".//item")

            # 兼容 Atom 格式
            if not items:
                items = [
                    element
                    for element in root.iter()
                    if element.tag.endswith("entry")
                ]

            news = []

            for item in items:
                title = item.findtext("title") or ""
                link = item.findtext("link") or ""

                if not link:
                    link_element = item.find("link")
                    if link_element is not None:
                        link = link_element.attrib.get("href", "")

                description = (
                    item.findtext("description")
                    or item.findtext(
                        "{http://www.w3.org/2005/Atom}summary"
                    )
                    or ""
                )

                pub_date = (
                    item.findtext("pubDate")
                    or item.findtext(
                        "{http://www.w3.org/2005/Atom}published"
                    )
                    or item.findtext(
                        "{http://www.w3.org/2005/Atom}updated"
                    )
                    or ""
                )

                title = clean_text(title)
                link = link.strip()

                if not title or not link:
                    continue

                news.append({
                    "title": title,
                    "url": link,
                    "source": feed["name"],
                    "published_at": parse_date(pub_date),
                    "language": "",
                    "source_country": "",
                    "region": feed["region"],
                    "importance": "待分析",
                    "analysis": "待接入AI分析",
                    "description": clean_text(description),
                })

            print(
                f"{feed['name']}：获取 {len(news)} 条新闻"
            )

            return news

        except HTTPError as error:
            if error.code == 429 and attempt < MAX_RETRIES:
                wait_time = 30 * (attempt + 1)
                print(
                    f"{feed['name']} 请求受限，"
                    f"等待 {wait_time} 秒后重试"
                )
                time.sleep(wait_time)
            else:
                raise

        except (URLError, TimeoutError):
            if attempt < MAX_RETRIES:
                time.sleep(10)
            else:
                raise


def main():
    print("开始抓取财经新闻...")

    all_news = []
    failed_sources = []

    for feed in RSS_FEEDS:
        try:
            all_news.extend(fetch_feed(feed))
        except Exception as error:
            print(f"{feed['name']} 抓取失败：{error}")
            failed_sources.append(feed["name"])

    # 按新闻链接去重
    unique_news = []
    seen_urls = set()

    for news in all_news:
        url = news["url"]

        if url in seen_urls:
            continue

        seen_urls.add(url)
        unique_news.append(news)

    # 按发布时间排序
    unique_news.sort(
        key=lambda item: item["published_at"],
        reverse=True,
    )

    result = {
        "updated_at": datetime.now(
            timezone.utc
        ).isoformat(),
        "source": "RSS",
        "total": len(unique_news),
        "failed_sources": failed_sources,
        "news": unique_news,
    }

    OUTPUT_FILE.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    OUTPUT_FILE.write_text(
        json.dumps(
            result,
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )

    print("--------------------------")
    print(f"新闻总数：{len(unique_news)}")
    print(f"失败来源：{failed_sources}")
    print(f"数据保存位置：{OUTPUT_FILE}")
    print("新闻抓取完成。")

    if not unique_news:
        raise RuntimeError("所有新闻来源均未获取到新闻")


if __name__ == "__main__":
    main()
