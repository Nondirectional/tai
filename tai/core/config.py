"""
配置管理模块

处理配置文件解析、环境变量读取、命令行参数处理等功能。
支持分层配置和配置验证。
"""

import os
import toml
from pathlib import Path
from typing import Dict, Any, Optional, Union, List
from pydantic import BaseModel, Field, validator
from dotenv import load_dotenv
from datetime import datetime

# 加载环境变量
load_dotenv()


class UserRule(BaseModel):
    """用户规则数据模型"""
    id: str = Field(..., description="规则唯一标识")
    content: str = Field(..., description="规则内容")
    created_at: datetime = Field(default_factory=datetime.now, description="创建时间")
    enabled: bool = Field(default=True, description="是否启用")
    
    class Config:
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }


class RulesConfig(BaseModel):
    """用户规则配置"""
    rules_file: str = Field(default="~/.tai/rules.json", description="规则文件路径")
    max_rules_count: int = Field(default=50, gt=0, description="最大规则数量")
    max_rule_length: int = Field(default=500, gt=0, description="单个规则最大长度")
    enable_rules_in_prompt: bool = Field(default=True, description="是否在prompt中启用规则")


class ModelConfig(BaseModel):
    """模型配置"""
    model_type: str = Field(default="dashscope", description="模型类型")
    model_id: str = Field(default="qwen-plus", description="模型ID")
    base_url: Optional[str] = Field(default=None, description="VLLM服务器地址")
    temperature: float = Field(default=0.7, ge=0.0, le=2.0, description="温度参数")
    max_tokens: Optional[int] = Field(default=None, gt=0, description="最大token数")
    
    @validator('model_type')
    def validate_model_type(cls, v):
        if v.lower() not in ['dashscope', 'vllm']:
            raise ValueError('model_type must be either "dashscope" or "vllm"')
        return v.lower()
    
    @validator('base_url')
    def validate_base_url(cls, v, values):
        if values.get('model_type') == 'vllm' and not v:
            raise ValueError('base_url is required for VLLM model')
        return v


class SecurityConfig(BaseModel):
    """安全配置"""
    enable_safety_check: bool = Field(default=True, description="启用安全检查")
    dangerous_commands: list = Field(
        default_factory=lambda: [
            "rm -rf", "sudo rm", "format", "del /f", "shutdown", "reboot",
            "dd if=", "mkfs", "fdisk", "parted", "chmod 777"
        ],
        description="危险命令列表"
    )
    require_confirmation: bool = Field(default=True, description="危险操作需要确认")
    max_command_length: int = Field(default=1000, gt=0, description="命令最大长度")


class LoggingConfig(BaseModel):
    """日志配置"""
    level: str = Field(default="INFO", description="日志级别")
    format: str = Field(
        default="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
        description="日志格式"
    )
    file_path: Optional[str] = Field(default="~/.tai/logs/tai.log", description="日志文件路径")
    max_file_size: int = Field(default=10*1024*1024, gt=0, description="日志文件最大大小")
    backup_count: int = Field(default=5, ge=0, description="日志文件备份数量")
    
    @validator('level')
    def validate_level(cls, v):
        valid_levels = ['DEBUG', 'INFO', 'WARNING', 'ERROR', 'CRITICAL']
        if v.upper() not in valid_levels:
            raise ValueError(f'level must be one of {valid_levels}')
        return v.upper()


class Config(BaseModel):
    """主配置类"""
    model: ModelConfig = Field(default_factory=ModelConfig, description="模型配置")
    security: SecurityConfig = Field(default_factory=SecurityConfig, description="安全配置")
    logging: LoggingConfig = Field(default_factory=LoggingConfig, description="日志配置")
    rules: RulesConfig = Field(default_factory=RulesConfig, description="用户规则配置")
    
    # API密钥配置
    dashscope_api_key: Optional[str] = Field(default=None, description="Dashscope API密钥")
    
    # 其他配置
    config_dir: str = Field(default="~/.tai", description="配置目录")
    history_file: str = Field(default="~/.tai/history.json", description="历史记录文件")
    max_history_size: int = Field(default=1000, gt=0, description="最大历史记录数")
    
    class Config:
        env_prefix = "TAI_"
        case_sensitive = False
    
    def __init__(self, **data):
        super().__init__(**data)
        # 从环境变量读取API密钥
        if not self.dashscope_api_key:
            self.dashscope_api_key = os.getenv("DASHSCOPE_API_KEY")
    
    @classmethod
    def load_from_file(cls, config_path: Union[str, Path]) -> "Config":
        """从配置文件加载配置"""
        config_path = Path(config_path).expanduser()
        
        if not config_path.exists():
            # 如果配置文件不存在，创建默认配置
            config = cls()
            config.save_to_file(config_path)
            return config
        
        try:
            with open(config_path, 'r', encoding='utf-8') as f:
                config_data = toml.load(f)
            return cls(**config_data)
        except Exception as e:
            raise ValueError(f"Failed to load config from {config_path}: {e}")
    
    def save_to_file(self, config_path: Union[str, Path]) -> None:
        """保存配置到文件"""
        config_path = Path(config_path).expanduser()
        config_path.parent.mkdir(parents=True, exist_ok=True)
        
        # 转换为字典，排除敏感信息
        config_dict = self.dict(exclude={'dashscope_api_key'})
        
        try:
            with open(config_path, 'w', encoding='utf-8') as f:
                toml.dump(config_dict, f)
        except Exception as e:
            raise ValueError(f"Failed to save config to {config_path}: {e}")
    
    def get_config_dir(self) -> Path:
        """获取配置目录路径"""
        return Path(self.config_dir).expanduser()
    
    def get_history_file(self) -> Path:
        """获取历史记录文件路径"""
        return Path(self.history_file).expanduser()
    
    def get_rules_file(self) -> Path:
        """获取用户规则文件路径"""
        return Path(self.rules.rules_file).expanduser()
    
    def ensure_config_dir(self) -> None:
        """确保配置目录存在"""
        config_dir = self.get_config_dir()
        config_dir.mkdir(parents=True, exist_ok=True)
    
    def validate_api_keys(self) -> Dict[str, bool]:
        """验证API密钥"""
        results = {}
        
        if self.model.model_type == "dashscope":
            results["dashscope"] = bool(self.dashscope_api_key)
        elif self.model.model_type == "vllm":
            results["vllm"] = bool(self.model.base_url)
        
        return results


def get_default_config() -> Config:
    """获取默认配置"""
    return Config()


def load_config(config_path: Optional[Union[str, Path]] = None) -> Config:
    """加载配置
    
    Args:
        config_path: 配置文件路径，如果为None则使用默认路径
        
    Returns:
        Config: 配置对象
    """
    if config_path is None:
        config_path = Path("~/.tai/config.toml").expanduser()
    
    return Config.load_from_file(config_path)


# 全局配置实例
_global_config: Optional[Config] = None


def get_config() -> Config:
    """获取全局配置实例"""
    global _global_config
    if _global_config is None:
        _global_config = load_config()
    return _global_config


def set_config(config: Config) -> None:
    """设置全局配置实例"""
    global _global_config
    _global_config = config