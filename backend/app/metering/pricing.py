"""模型计价表 [S4 · Checklist #23]

单位：元 / 1K tokens。占位/未知模型成本按 0 计。
真实价格由运营按所选厂商在此或后台维护。
"""

# model -> (prompt_per_1k, completion_per_1k)
# 单价来源：SiliconFlow 定价（元/百万 tokens）换算为 元/1K tokens（÷1000）。
PRICING: dict[str, tuple[float, float]] = {
    "echo": (0.0, 0.0),
    "deepseek-ai/DeepSeek-V3.2": (0.002, 0.003),
    "deepseek-ai/DeepSeek-V3": (0.002, 0.008),
    "Qwen/Qwen3.5-27B": (0.0006, 0.0048),
    "Pro/zai-org/GLM-5.1": (0.006, 0.024),
    "Qwen/Qwen3.5-9B": (0.0001, 0.00015),
    # 官方 DeepSeek（api.deepseek.com）估算价，运营可调
    "deepseek-chat": (0.002, 0.008),
}


def get_cost(model: str, prompt_tokens: int, completion_tokens: int) -> float:
    p_rate, c_rate = PRICING.get(model, (0.0, 0.0))
    cost = prompt_tokens / 1000.0 * p_rate + completion_tokens / 1000.0 * c_rate
    return round(cost, 6)
