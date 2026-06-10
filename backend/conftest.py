"""确保 backend 根目录在 sys.path 中，使测试可导入 app 包。"""
import os
import sys
from pathlib import Path

# 测试保持占位/默认行为：禁止加载根 .env（避免真实 Key 改变占位类断言）
os.environ["COACH_DISABLE_DOTENV"] = "1"

sys.path.insert(0, str(Path(__file__).parent))
