"""
AI代理模块

封装agno.Agent的高级功能，提供命令生成、对话历史管理等功能。
"""

import json
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Iterator, List, Optional

from agno.agent import Agent, RunOutput

from tai.core.config import Config, get_config
from tai.core.models import ModelManager
from tai.core.rules import get_rule_manager
from tai.utils.llm_response import extract_code_blocks, parse_llm_response
from tai.utils.logger import get_logger

logger = get_logger(__name__)


class TAIAgent:
    """TAI AI代理，封装agno.Agent的高级功能"""

    def __init__(self, model_manager: ModelManager, config: Optional[Config] = None):
        """初始化TAI代理

        Args:
            model_manager: 模型管理器实例
            config: 配置对象，如果为None则使用全局配置
        """
        self.model_manager = model_manager
        self.config = config or get_config()
        self.conversation_history: List[Dict[str, Any]] = []

        # 加载历史记录
        self._load_history()

    def generate_command(self, prompt: str, context: Optional[str] = None) -> str:
        """生成命令

        Args:
            prompt: 用户输入的自然语言描述
            context: 可选的上下文信息

        Returns:
            str: 生成的命令字符串

        Raises:
            RuntimeError: 当代理不可用时
            Exception: 其他生成错误
        """
        try:
            agent = self.model_manager.get_agent()

            # 构建完整的提示词
            full_prompt = self._build_command_prompt(prompt, context)

            logger.debug(f"Generating command for prompt: {prompt}")

            # 获取响应
            response: RunOutput = agent.run(full_prompt)

            # 提取命令
            command = self._extract_command(response.content)

            # 记录对话历史
            self._add_to_history(prompt, command, context)

            logger.info(f"Generated command: {command}")
            return command

        except Exception as e:
            logger.error(f"Failed to generate command: {e}")
            raise

    def generate_command_stream(
        self, prompt: str, context: Optional[str] = None
    ) -> Iterator[str]:
        """流式生成命令

        Args:
            prompt: 用户输入的自然语言描述
            context: 可选的上下文信息

        Yields:
            str: 命令片段

        Raises:
            RuntimeError: 当代理不可用时
            Exception: 其他生成错误
        """
        try:
            agent = self.model_manager.get_agent()
            full_prompt = self._build_command_prompt(prompt, context)

            logger.debug(f"Streaming command generation for prompt: {prompt}")

            command_parts = []
            for chunk in agent.run(full_prompt, stream=True):
                content = chunk.content
                command_parts.append(content)
                yield content

            # 记录完整的命令到历史
            full_command = "".join(command_parts)
            thinking, answer = parse_llm_response(full_command)
            command = self._extract_command(answer)
            self._add_to_history(prompt, command, context)

            logger.info(f"Streamed command generation completed: {command}")

        except Exception as e:
            logger.error(f"Failed to stream command generation: {e}")
            raise

    def _build_command_prompt(self, prompt: str, context: Optional[str] = None) -> str:
        """构建命令生成提示词

        Args:
            prompt: 用户输入
            context: 上下文信息

        Returns:
            str: 完整的提示词
        """
        system_prompt = """你是一个专业的命令行助手。根据用户的自然语言描述，生成对应的shell命令。

要求：
1. 只返回可执行的命令，不要添加额外的解释
2. 如果是危险操作，在命令前加上 "# WARNING: " 注释
3. 如果需要多个步骤，用 && 连接或分行显示
4. 优先使用常见的、跨平台的命令
5. 确保命令语法正确且可执行
6. 如果用户描述不清楚，生成最可能的命令"""

        # 添加用户规则
        if self.config.rules.enable_rules_in_prompt:
            try:
                rule_manager = get_rule_manager()
                active_rules = rule_manager.list_rules(enabled_only=True)

                if active_rules:
                    rules_text = "\n\n用户特殊要求："
                    for i, rule in enumerate(active_rules, 1):
                        # 转义规则内容中的花括号，避免format异常
                        escaped_content = rule.content.replace("{", "{{").replace(
                            "}", "}}"
                        )
                        rules_text += f"\n{i}. {escaped_content}"
                    system_prompt += rules_text
                    logger.debug(f"Added {len(active_rules)} user rules to prompt")
            except Exception as e:
                logger.warning(f"Failed to load user rules: {e}")

        system_prompt += f"\n\n用户描述：{prompt}"

        if context:
            # 转义context中的花括号，避免format异常
            escaped_context = context.replace("{", "{{").replace("}", "}}")
            system_prompt += f"\n\n当前上下文：{escaped_context}"

        # 添加历史上下文（最近的几条记录）
        if self.conversation_history:
            recent_history = self.conversation_history[-3:]  # 最近3条记录
            history_text = "\n\n最近的对话历史："
            for i, record in enumerate(recent_history, 1):
                # 转义历史记录中的花括号，避免format异常
                escaped_prompt = record["prompt"].replace("{", "{{").replace("}", "}}")
                escaped_command = (
                    record["command"].replace("{", "{{").replace("}", "}}")
                )
                history_text += f"\n{i}. 用户: {escaped_prompt}"
                history_text += f"\n   命令: {escaped_command}"
            system_prompt += history_text

        return system_prompt

    def _extract_command(self, response: str) -> str:
        """从响应中提取命令

        Args:
            response: AI模型的响应

        Returns:
            str: 提取的命令
        """
        thinking, answer = parse_llm_response(response)
        answer = answer.strip()
        extract_code_result = extract_code_blocks(answer)
        if extract_code_result:
            answer = "\n".join(item.get("code") for item in extract_code_result)
        return answer

    def _looks_like_command(self, line: str) -> bool:
        """判断一行文本是否看起来像命令

        Args:
            line: 文本行

        Returns:
            bool: 是否像命令
        """
        if not line or line.startswith("#"):
            return False

        # 常见的命令开头
        command_starters = [
            "ls",
            "cd",
            "pwd",
            "mkdir",
            "rmdir",
            "rm",
            "cp",
            "mv",
            "find",
            "grep",
            "cat",
            "less",
            "more",
            "head",
            "tail",
            "sort",
            "uniq",
            "wc",
            "cut",
            "sed",
            "awk",
            "tar",
            "gzip",
            "gunzip",
            "zip",
            "unzip",
            "wget",
            "curl",
            "git",
            "docker",
            "npm",
            "pip",
            "python",
            "node",
            "java",
            "gcc",
            "make",
            "cmake",
            "sudo",
            "chmod",
            "chown",
            "ps",
            "kill",
            "top",
            "df",
            "du",
            "free",
            "uname",
            "whoami",
            "which",
            "whereis",
        ]

        first_word = line.split()[0] if line.split() else ""
        return first_word in command_starters or "/" in line or line.startswith("./")

    def _add_to_history(
        self, prompt: str, command: str, context: Optional[str] = None
    ) -> None:
        """添加记录到历史

        Args:
            prompt: 用户输入
            command: 生成的命令
            context: 上下文信息
        """
        record = {
            "timestamp": datetime.now().isoformat(),
            "prompt": prompt,
            "command": command,
            "context": context,
            "model_info": self.model_manager.get_model_info(),
        }

        self.conversation_history.append(record)

        # 限制历史记录数量
        max_history = self.config.max_history_size
        if len(self.conversation_history) > max_history:
            self.conversation_history = self.conversation_history[-max_history:]

        # 保存到文件
        self._save_history()

    def _load_history(self) -> None:
        """从文件加载历史记录"""
        try:
            history_file = self.config.get_history_file()
            if history_file.exists():
                with open(history_file, "r", encoding="utf-8") as f:
                    self.conversation_history = json.load(f)
                logger.debug(f"Loaded {len(self.conversation_history)} history records")
        except Exception as e:
            logger.warning(f"Failed to load history: {e}")
            self.conversation_history = []

    def _save_history(self) -> None:
        """保存历史记录到文件"""
        try:
            history_file = self.config.get_history_file()
            history_file.parent.mkdir(parents=True, exist_ok=True)

            with open(history_file, "w", encoding="utf-8") as f:
                json.dump(self.conversation_history, f, ensure_ascii=False, indent=2)

            logger.debug(f"Saved {len(self.conversation_history)} history records")
        except Exception as e:
            logger.warning(f"Failed to save history: {e}")

    def get_history(self, limit: Optional[int] = None) -> List[Dict[str, Any]]:
        """获取历史记录

        Args:
            limit: 限制返回的记录数量

        Returns:
            List[Dict]: 历史记录列表
        """
        if limit is None:
            return self.conversation_history.copy()
        else:
            return self.conversation_history[-limit:] if limit > 0 else []

    def clear_history(self) -> None:
        """清空历史记录"""
        self.conversation_history.clear()
        self._save_history()
        logger.info("History cleared")

    def get_stats(self) -> Dict[str, Any]:
        """获取使用统计

        Returns:
            Dict: 统计信息
        """
        if not self.conversation_history:
            return {"total_commands": 0}

        # 统计模型使用情况
        model_usage = {}
        for record in self.conversation_history:
            model_info = record.get("model_info", {})
            model_type = model_info.get("model_type", "unknown")
            model_usage[model_type] = model_usage.get(model_type, 0) + 1

        # 最近使用时间
        last_used = (
            self.conversation_history[-1]["timestamp"]
            if self.conversation_history
            else None
        )

        return {
            "total_commands": len(self.conversation_history),
            "model_usage": model_usage,
            "last_used": last_used,
            "history_file": str(self.config.get_history_file()),
        }
