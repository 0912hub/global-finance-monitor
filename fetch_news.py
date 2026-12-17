
import json
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError


API_URL = "https://api.gdeltproject.org/api/v2/doc/doc"

SEARCH_QUERY = (
    '(economy OR inflation OR GDP OR '
    '"interest rate" OR "central bank" OR '
    '"monetary policy" OR "trade war" OR '
    '"stock market" OR "oil price" OR '
    '"unemployment" OR "retail sales" OR PMI)'
)

OUTPUT_FILE = Path("data/news.json")


def get_region(country):
    country = (country or "").lower()

    if country == "china":
        return "中国"

    if country in ("united states", "us"):
        return "美国"

    return "全球"


def fetch_news():
    params = {
        "query": SEARCH_QUERY,
        "mode": "ArtList",
        "format": "json",
        "maxrecords": 100,
        "timespan": "24h",
        "sort": "DateDesc",
    }

    url = API_URL + "?" + urlencode(params)

    request = Request(
        url,
        headers={
            "User-Agent": "GlobalFinanceMonitor/1.0"
        }
    )

    for attempt in range(3):
        try:
            print(f"正在请求新闻数据，第 {attempt + 1} 次...")

            with urlopen(request, timeout=60) as response:
                raw_data = response.read().decode("utf-8")

            data = json.loads(raw_data)

            if not isinstance(data, dict):
                raise ValueError("新闻接口返回的数据格式不正确")

            articles = data.get("articles", [])

            news_list = []
            seen_urls = set()

            for article in articles:
                title = article.get("title", "").strip()
                link = article.get("url", "").strip()

                if not title or not link:
                    continue

                if link in seen_urls:
                    continue

                seen_urls.add(link)

                news_list.append({
                    "title": title,
                    "url": link,
                    "source": article.get("domain", ""),
                    "published_at": article.get("seendate", ""),
                    "language": article.get("language", ""),
                    "source_country": article.get("sourcecountry", ""),
                    "region": get_region(
                        article.get("sourcecountry", "")
                    ),
                    "importance": "待分析",
                    "analysis": "待接入AI分析",
                })

            return news_list

        except HTTPError as error:
            if error.code == 429:
                if attempt < 2:
                    wait_seconds = 60 * (attempt + 1)
                    print(
                        f"接口限制请求，等待 {wait_seconds} 秒后重试..."
                    )
                    time.sleep(wait_seconds)
                    continue

                raise RuntimeError(
                    "GDELT 连续返回 HTTP 429，暂时无法获取新闻。"
                ) from error

            raise

        except (URLError, TimeoutError) as error:
            if attempt < 2:
                wait_seconds = 15 * (attempt + 1)
                print(f"网络请求失败，等待 {wait_seconds} 秒后重试...")
                time.sleep(wait_seconds)
                continue

            raise

    raise RuntimeError("新闻抓取失败")


def main():
    print("开始抓取全球财经新闻...")

    news_list = fetch_news()

    OUTPUT_FILE.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    result = {
        "updated_at": datetime.now(
            timezone.utc
        ).isoformat(),
        "source": "GDELT",
        "total": len(news_list),
        "news": news_list,
    }

    OUTPUT_FILE.write_text(
        json.dumps(
            result,
            ensure_ascii=False,
            indent=2
        ),
        encoding="utf-8"
    )

    print(f"抓取完成，共获取 {len(news_list)} 条新闻。")
    print(f"数据已保存到：{OUTPUT_FILE}")


if __name__ == "__main__":
    main()
