"""确保 backend 根目录在 sys.path 中，使测试可导入 app 包。"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
