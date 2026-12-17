
import json
import os
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError


class AIProviderError(Exception):
    """统一 AI 接口异常"""
    pass


class AIProvider:
    """
    通用 AI 接口。

    默认支持 OpenAI 兼容格式的模型服务。
    通过环境变量切换服务商、模型和 API Key。
    """

    def __init__(self):
        self.api_key = os.getenv("AI_API_KEY", "").strip()
        self.base_url = os.getenv("AI_BASE_URL", "").strip()
        self.model = os.getenv("AI_MODEL", "").strip()
        self.api_url = os.getenv("AI_API_URL", "").strip()

    def check_config(self):
        missing = []

        if not self.api_key:
            missing.append("AI_API_KEY")

        if not self.model:
            missing.append("AI_MODEL")

        if not self.api_url and not self.base_url:
            missing.append("AI_BASE_URL 或 AI_API_URL")

        if missing:
            raise AIProviderError(
                "缺少配置：" + ", ".join(missing)
            )

    def get_endpoint(self):
        # 如果直接提供完整 API 地址，优先使用
        if self.api_url:
            return self.api_url

        base = self.base_url.rstrip("/")

        if base.endswith("/chat/completions"):
            return base

        return base + "/chat/completions"

    def chat(self, messages, temperature=0.2):
        self.check_config()

        payload = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature,
        }

        request = Request(
            self.get_endpoint(),
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            },
            method="POST",
        )

        try:
            with urlopen(request, timeout=60) as response:
                result = json.loads(
                    response.read().decode("utf-8")
                )

            # 解析 OpenAI 兼容格式的返回结果
            content = result["choices"][0]["message"]["content"]

            if isinstance(content, list):
                content = "".join(
                    item.get("text", "")
                    for item in content
                    if isinstance(item, dict)
                )

            if not content:
                raise AIProviderError("AI 返回内容为空")

            return content.strip()

        except HTTPError as error:
            detail = error.read().decode(
                "utf-8", errors="replace"
            )
            raise AIProviderError(
                f"AI 服务请求失败，HTTP {error.code}：{detail[:500]}"
            )

        except URLError as error:
            raise AIProviderError(
                f"无法连接 AI 服务：{error}"
            )

        except (KeyError, IndexError, TypeError, ValueError) as error:
            raise AIProviderError(
                f"AI 返回数据格式无法识别：{error}"
            )


def get_ai_provider():
    """创建统一 AI 接口实例"""
    return AIProvider()
