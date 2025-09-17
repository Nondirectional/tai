"""
TAI - AI命令行工具

将自然语言描述转换为shell命令的智能CLI工具。
支持Dashscope和VLLM两种AI模型，提供安全的命令生成和执行功能。
"""

__version__ = "0.1.0"
__author__ = "TAI Team"
__email__ = "tai@example.com"
__description__ = "TAI - AI命令行工具，将自然语言转换为shell命令"

from tai.core.config import Config
from tai.core.models import ModelFactory, ModelManager
from tai.core.agent import TAIAgent

__all__ = [
    "Config",
    "ModelFactory", 
    "ModelManager",
    "TAIAgent",
]