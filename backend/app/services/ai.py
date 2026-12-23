import hashlib
import math
from dataclasses import dataclass, field

from ..config import settings

_COLORS = {"黑": "black", "红": "red", "白": "white", "蓝": "blue", "绿": "green", "黄": "yellow", "灰": "grey", "粉": "pink"}
_SHAPES = {"细长": "细长", "长条": "细长", "圆形": "圆形", "圆的": "圆形", "圆": "圆形", "方形": "方形", "方的": "方形", "方": "方形"}


@dataclass
class StructuredQuery:
    name: str | None = None
    category: str | None = None
    colors: list[str] = field(default_factory=list)
    shape: str | None = None
    tags: list[str] = field(default_factory=list)
    keywords: list[str] = field(default_factory=list)


class AIService:
    """AI 能力统一封装层。真实实现需接入：视觉提取、向量模型、语言模型。"""

    def parse_query(self, q: str) -> StructuredQuery:
        raise NotImplementedError

    def embed(self, text: str) -> list[float]:
        raise NotImplementedError

    def explain_match(self, item_name: str, query: str | None, matched_fields: list[str]) -> list[str]:
        raise NotImplementedError

    def phrase_suggestion(self, query: str, space_name: str | None, items: list[str]) -> list[str]:
        raise NotImplementedError


class MockAIService(AIService):
    """确定性桩实现：保证整条链路能跑通，不依赖任何 API Key。

    说明：mock 的 embedding 是文本哈希生成的伪向量，只有「管道」是真实的——
    换成 BGE-M3 后，只需替换 embed() 的生成方式，其余代码不动。
    """

    def embed(self, text: str) -> list[float]:
        dim = settings.embedding_dim
        vec = []
        for i in range(dim):
            h = hashlib.md5(f"{text}:{i}".encode("utf-8")).digest()
            vec.append(h[0] / 127.5 - 1.0)
        norm = math.sqrt(sum(x * x for x in vec)) or 1.0
        return [x / norm for x in vec]

    def parse_query(self, q: str) -> StructuredQuery:
        colors = [v for k, v in _COLORS.items() if k in q]
        shape = next((v for k, v in _SHAPES.items() if k in q), None)
        keywords = [w for w in q.split() if w]
        return StructuredQuery(colors=colors, shape=shape, keywords=keywords)

    def explain_match(self, item_name: str, query: str | None, matched_fields: list[str]) -> list[str]:
        reasons = list(matched_fields)
        if query:
            reasons.append(f"描述匹配：{query}")
        return reasons

    def phrase_suggestion(self, query: str, space_name: str | None, items: list[str]) -> list[str]:
        reasons = [f"该位置登记了：{'、'.join(items)}"]
        if space_name:
            reasons.append(f"依据同类物品在「{space_name}」的存放情况")
        return reasons


class RealAIService(AIService):
    """TODO：接入真实模型。嵌入用本地 BGE-M3（免费），生成用 DeepSeek/Qwen（便宜）。"""

    def embed(self, text: str) -> list[float]:
        raise NotImplementedError("接入 BGE-M3 嵌入模型")

    def parse_query(self, q: str) -> StructuredQuery:
        raise NotImplementedError("接入 LLM 结构化解析")

    def explain_match(self, item_name, query, matched_fields):
        raise NotImplementedError("接入 LLM 解释生成")

    def phrase_suggestion(self, query, space_name, items):
        raise NotImplementedError("接入 LLM 依据表述")


def get_ai() -> AIService:
    return MockAIService() if settings.mock_ai else RealAIService()


ai = get_ai()
