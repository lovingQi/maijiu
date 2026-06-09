"""模型计价表 [S4 · Checklist #23]

单位：元 / 1K tokens。占位/未知模型成本按 0 计。
真实价格由运营按所选厂商在此或后台维护。
"""

# model -> (prompt_per_1k, completion_per_1k)
PRICING: dict[str, tuple[float, float]] = {
    "echo": (0.0, 0.0),
}


def get_cost(model: str, prompt_tokens: int, completion_tokens: int) -> float:
    p_rate, c_rate = PRICING.get(model, (0.0, 0.0))
    cost = prompt_tokens / 1000.0 * p_rate + completion_tokens / 1000.0 * c_rate
    return round(cost, 6)
