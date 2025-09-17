"""
模型管理模块

使用agno框架提供的模型类，统一创建和管理AI模型实例。
支持Dashscope和VLLM两种模型类型。
"""

import os
from typing import Any, Dict, Optional

from agno.agent import Agent
from agno.models.dashscope import DashScope
from agno.models.vllm import VLLM

from tai.core.config import Config, ModelConfig
from tai.utils.logger import get_logger

logger = get_logger(__name__)


class ModelFactory:
    """模型工厂，统一创建和管理AI模型实例"""

    @staticmethod
    def create_dashscope_agent(
        model_id: str = "qwen-plus", api_key: Optional[str] = None, **kwargs
    ) -> Agent:
        """创建DashScope代理

        Args:
            model_id: 模型ID，如 "qwen-plus", "qwen-max", "qwen-vl-plus"
            api_key: API密钥，如果为None则从环境变量读取
            **kwargs: 其他模型参数

        Returns:
            Agent: agno.Agent实例

        Raises:
            ValueError: 当API密钥未设置时
        """
        if api_key is None:
            api_key = os.getenv("DASHSCOPE_API_KEY")

        if not api_key:
            raise ValueError(
                "DASHSCOPE_API_KEY environment variable is required for DashScope model. "
                "Please set it using: export DASHSCOPE_API_KEY=your_api_key"
            )

        try:
            # 创建DashScope模型实例
            model = DashScope(id=model_id, **kwargs)

            # 创建Agent实例
            agent = Agent(model=model, markdown=True)

            logger.info(f"Created DashScope agent with model: {model_id}")
            return agent

        except Exception as e:
            logger.error(f"Failed to create DashScope agent: {e}")
            raise

    @staticmethod
    def create_vllm_agent(
        model_id: str = "qwen3-14b", base_url: str = "http://localhost:8000/", **kwargs
    ) -> Agent:
        """创建VLLM代理

        Args:
            model_id: 模型ID
            base_url: VLLM服务器地址
            **kwargs: 其他模型参数

        Returns:
            Agent: agno.Agent实例

        Raises:
            ValueError: 当base_url无效时
        """
        if not base_url:
            raise ValueError("base_url is required for VLLM model")

        try:
            # 创建VLLM模型实例
            model = VLLM(
                id=model_id, enable_thinking=False, base_url=base_url, **kwargs
            )

            # 创建Agent实例
            agent = Agent(model=model, markdown=True)

            logger.info(f"Created VLLM agent with model: {model_id} at {base_url}")
            return agent

        except Exception as e:
            logger.error(f"Failed to create VLLM agent: {e}")
            raise

    @staticmethod
    def create_agent(model_type: str, **kwargs) -> Agent:
        """根据类型创建代理

        Args:
            model_type: 模型类型 ("dashscope" | "vllm")
            **kwargs: 模型配置参数

        Returns:
            Agent: agno.Agent实例

        Raises:
            ValueError: 不支持的模型类型
        """
        model_type = model_type.lower()

        if model_type == "dashscope":
            return ModelFactory.create_dashscope_agent(**kwargs)
        elif model_type == "vllm":
            return ModelFactory.create_vllm_agent(**kwargs)
        else:
            raise ValueError(
                f"Unsupported model type: {model_type}. "
                f"Supported types: dashscope, vllm"
            )

    @staticmethod
    def create_agent_from_config(config: ModelConfig) -> Agent:
        """从配置创建代理

        Args:
            config: 模型配置对象

        Returns:
            Agent: agno.Agent实例
        """
        kwargs = {
            "model_id": config.model_id,
            "temperature": config.temperature,
        }

        if config.max_tokens:
            kwargs["max_tokens"] = config.max_tokens

        if config.model_type == "vllm" and config.base_url:
            kwargs["base_url"] = config.base_url

        return ModelFactory.create_agent(config.model_type, **kwargs)


class ModelManager:
    """模型管理器，处理模型切换和配置"""

    def __init__(self, config: Optional[Config] = None):
        """初始化模型管理器

        Args:
            config: 配置对象，如果为None则使用默认配置
        """
        if config is None:
            from tai.core.config import get_config

            config = get_config()

        self.config = config
        self.current_agent: Optional[Agent] = None
        self._model_cache: Dict[str, Agent] = {}

        # 初始化默认代理
        self._initialize_agent()

    def _initialize_agent(self) -> None:
        """初始化默认代理"""
        try:
            self.current_agent = ModelFactory.create_agent_from_config(
                self.config.model
            )
            logger.info(f"Initialized default agent: {self.config.model.model_type}")
        except Exception as e:
            logger.error(f"Failed to initialize default agent: {e}")
            # 不抛出异常，允许后续手动设置

    def switch_model(
        self, model_type: str, model_id: Optional[str] = None, **kwargs
    ) -> None:
        """切换模型

        Args:
            model_type: 新的模型类型
            model_id: 模型ID，如果为None则使用配置中的默认值
            **kwargs: 模型配置参数
        """
        try:
            # 构建缓存键
            cache_key = f"{model_type}:{model_id or 'default'}"

            # 检查缓存
            if cache_key in self._model_cache:
                self.current_agent = self._model_cache[cache_key]
                logger.info(f"Switched to cached model: {cache_key}")
                return

            # 创建新的代理
            if model_id is None:
                model_id = self.config.model.model_id

            agent = ModelFactory.create_agent(model_type, model_id=model_id, **kwargs)

            # 更新当前代理和缓存
            self.current_agent = agent
            self._model_cache[cache_key] = agent

            logger.info(f"Switched to new model: {cache_key}")

        except Exception as e:
            logger.error(f"Failed to switch model: {e}")
            raise

    def get_agent(self) -> Agent:
        """获取当前代理实例

        Returns:
            Agent: 当前的agno.Agent实例

        Raises:
            RuntimeError: 当没有可用的代理时
        """
        if self.current_agent is None:
            # 尝试重新初始化
            self._initialize_agent()

            if self.current_agent is None:
                raise RuntimeError(
                    "No agent available. Please check your configuration and API keys."
                )

        return self.current_agent

    def get_model_info(self) -> Dict[str, Any]:
        """获取当前模型信息

        Returns:
            Dict: 模型信息字典
        """
        if self.current_agent is None:
            return {"status": "no_agent"}

        try:
            model = self.current_agent.model
            return {
                "status": "active",
                "model_type": type(model).__name__.lower(),
                "model_id": getattr(model, "id", "unknown"),
                "base_url": getattr(model, "base_url", None),
            }
        except Exception as e:
            logger.error(f"Failed to get model info: {e}")
            return {"status": "error", "error": str(e)}

    def clear_cache(self) -> None:
        """清空模型缓存"""
        self._model_cache.clear()
        logger.info("Model cache cleared")

    def list_cached_models(self) -> list:
        """列出缓存的模型

        Returns:
            list: 缓存的模型键列表
        """
        return list(self._model_cache.keys())


def create_default_manager() -> ModelManager:
    """创建默认的模型管理器

    Returns:
        ModelManager: 模型管理器实例
    """
    return ModelManager()


# 全局模型管理器实例
_global_manager: Optional[ModelManager] = None


def get_model_manager() -> ModelManager:
    """获取全局模型管理器实例

    Returns:
        ModelManager: 全局模型管理器实例
    """
    global _global_manager
    if _global_manager is None:
        _global_manager = create_default_manager()
    return _global_manager


def set_model_manager(manager: ModelManager) -> None:
    """设置全局模型管理器实例

    Args:
        manager: 模型管理器实例
    """
    global _global_manager
    _global_manager = manager
