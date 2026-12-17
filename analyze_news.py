
import argparse
import json
import re
from pathlib import Path

from ai_provider import get_ai_provider


NEWS_FILE = Path("data/news.json")


SYSTEM_PROMPT = """
你是一名专业的全球宏观经济与金融新闻分析员。

请客观分析用户指定的财经新闻。

重要程度分为三级：

重大：可能影响全球金融市场、货币政策或重大经济趋势。
重要：可能影响某个国家、行业或市场走势。
一般：常规经济新闻、企业动态及一般市场信息。

注意：
1. 重要程度不等于利好或利空。
2. 只根据提供的新闻内容判断，不要编造事实。
3. 信息不足时，明确说明判断依据有限。
4. 分析简洁、客观。
5. 只返回JSON，不要添加其他文字。

返回格式：

{
  "importance": "重大/重要/一般",
  "impact_scope": "影响范围",
  "market_impact": "对经济和金融市场的潜在影响",
  "reason": "判断理由"
}
"""


def extract_json(content):
    """提取AI返回的JSON内容"""

    content = content.strip()

    content = re.sub(r"^```(?:json)?\s*", "", content)
    content = re.sub(r"\s*```$", "", content)

    start = content.find("{")
    end = content.rfind("}")

    if start == -1 or end == -1:
        raise ValueError("AI没有返回有效JSON")

    return json.loads(content[start:end + 1])


def analyze_news(news):
    """调用统一AI接口分析指定新闻"""

    provider = get_ai_provider()

    prompt = f"""
请分析以下财经新闻：

标题：{news.get("title", "")}

来源：{news.get("source", "")}

地区：{news.get("region", "")}

发布时间：{news.get("published_at", "")}

新闻摘要：{news.get("description", "")}

请按照要求返回JSON。
"""

    response = provider.chat(
        [
            {
                "role": "system",
                "content": SYSTEM_PROMPT
            },
            {
                "role": "user",
                "content": prompt
            }
        ],
        temperature=0.1
    )

    result = extract_json(response)

    if result.get("importance") not in ["重大", "重要", "一般"]:
        raise ValueError("AI返回的重要程度不符合要求")

    return {
        "importance": result["importance"],
        "impact_scope": str(result.get("impact_scope", "")),
        "market_impact": str(result.get("market_impact", "")),
        "reason": str(result.get("reason", ""))
    }


def main():
    parser = argparse.ArgumentParser(
        description="手动分析指定的财经新闻"
    )

    parser.add_argument(
        "--url",
        required=True,
        help="需要分析的新闻链接"
    )

    args = parser.parse_args()

    if not args.url.startswith(("https://", "http://")):
        raise ValueError("新闻链接格式不正确")

    if not NEWS_FILE.exists():
        raise FileNotFoundError("找不到 data/news.json")

    data = json.loads(
        NEWS_FILE.read_text(encoding="utf-8")
    )

    news_list = data.get("news", [])

    # 根据新闻链接精确查找
    target = next(
        (
            item for item in news_list
            if item.get("url") == args.url
        ),
        None
    )

    if target is None:
        raise ValueError(
            "没有找到这条新闻，请确认新闻链接是否存在于新闻列表中"
        )

    print(f"开始分析：{target.get('title', '')}")

    result = analyze_news(target)

    # 保存AI分析结果
    target["importance"] = result["importance"]
    target["analysis_detail"] = result

    target["analysis"] = (
        f"影响范围：{result['impact_scope']}；"
        f"潜在影响：{result['market_impact']}；"
        f"判断理由：{result['reason']}"
    )

    target["analysis_status"] = "completed"

    NEWS_FILE.write_text(
        json.dumps(
            data,
            ensure_ascii=False,
            indent=2
        ),
        encoding="utf-8"
    )

    print("--------------------------")
    print("AI分析完成")
    print(f"重要程度：{result['importance']}")
    print(f"分析结果已保存：{NEWS_FILE}")


if __name__ == "__main__":
    main()
