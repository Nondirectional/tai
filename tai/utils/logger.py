"""
日志管理模块

提供统一的日志配置和管理功能。
支持控制台输出和文件输出，可配置日志级别和格式。
"""

import logging
import logging.handlers
from pathlib import Path
from typing import Optional, Dict, Any
from tai.core.config import LoggingConfig


# 全局日志配置
_loggers: Dict[str, logging.Logger] = {}
_configured = False


def configure_logging(config: Optional[LoggingConfig] = None) -> None:
    """配置全局日志设置
    
    Args:
        config: 日志配置对象，如果为None则使用默认配置
    """
    global _configured
    
    if config is None:
        config = LoggingConfig()
    
    # 设置根日志级别
    logging.getLogger().setLevel(getattr(logging, config.level))
    
    # 创建格式化器
    formatter = logging.Formatter(config.format)
    
    # 移除现有的处理器
    root_logger = logging.getLogger()
    for handler in root_logger.handlers[:]:
        root_logger.removeHandler(handler)
    
    # 配置文件处理器（如果指定了文件路径）
    if config.file_path:
        file_path = Path(config.file_path).expanduser()
        file_path.parent.mkdir(parents=True, exist_ok=True)
        
        # 使用RotatingFileHandler支持日志轮转
        file_handler = logging.handlers.RotatingFileHandler(
            filename=file_path,
            maxBytes=config.max_file_size,
            backupCount=config.backup_count,
            encoding='utf-8'
        )
        file_handler.setLevel(getattr(logging, config.level))
        file_handler.setFormatter(formatter)
        root_logger.addHandler(file_handler)
    
    # 设置第三方库的日志级别
    logging.getLogger("urllib3").setLevel(logging.WARNING)
    logging.getLogger("requests").setLevel(logging.WARNING)
    logging.getLogger("httpx").setLevel(logging.WARNING)
    
    _configured = True


def get_logger(name: str) -> logging.Logger:
    """获取指定名称的日志器
    
    Args:
        name: 日志器名称，通常使用 __name__
        
    Returns:
        logging.Logger: 日志器实例
    """
    global _configured, _loggers
    
    # 如果还没有配置过日志，使用默认配置
    if not _configured:
        configure_logging()
    
    # 检查缓存
    if name in _loggers:
        return _loggers[name]
    
    # 创建新的日志器
    logger = logging.getLogger(name)
    _loggers[name] = logger
    
    return logger


def set_log_level(level: str) -> None:
    """设置全局日志级别
    
    Args:
        level: 日志级别 (DEBUG, INFO, WARNING, ERROR, CRITICAL)
    """
    level = level.upper()
    if level not in ['DEBUG', 'INFO', 'WARNING', 'ERROR', 'CRITICAL']:
        raise ValueError(f"Invalid log level: {level}")
    
    logging.getLogger().setLevel(getattr(logging, level))
    
    # 更新所有处理器的级别
    for handler in logging.getLogger().handlers:
        handler.setLevel(getattr(logging, level))


def add_file_handler(
    file_path: str,
    level: str = "INFO",
    format_string: Optional[str] = None,
    max_bytes: int = 10*1024*1024,
    backup_count: int = 5
) -> None:
    """添加文件日志处理器
    
    Args:
        file_path: 日志文件路径
        level: 日志级别
        format_string: 日志格式字符串
        max_bytes: 单个日志文件最大大小
        backup_count: 备份文件数量
    """
    if format_string is None:
        format_string = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
    
    file_path = Path(file_path).expanduser()
    file_path.parent.mkdir(parents=True, exist_ok=True)
    
    formatter = logging.Formatter(format_string)
    
    file_handler = logging.handlers.RotatingFileHandler(
        filename=file_path,
        maxBytes=max_bytes,
        backupCount=backup_count,
        encoding='utf-8'
    )
    file_handler.setLevel(getattr(logging, level.upper()))
    file_handler.setFormatter(formatter)
    
    logging.getLogger().addHandler(file_handler)


def remove_all_handlers() -> None:
    """移除所有日志处理器"""
    root_logger = logging.getLogger()
    for handler in root_logger.handlers[:]:
        root_logger.removeHandler(handler)


def log_function_call(func):
    """装饰器：记录函数调用
    
    Args:
        func: 要装饰的函数
        
    Returns:
        装饰后的函数
    """
    def wrapper(*args, **kwargs):
        logger = get_logger(func.__module__)
        logger.debug(f"Calling {func.__name__} with args={args}, kwargs={kwargs}")
        
        try:
            result = func(*args, **kwargs)
            logger.debug(f"{func.__name__} returned: {result}")
            return result
        except Exception as e:
            logger.error(f"{func.__name__} raised {type(e).__name__}: {e}")
            raise
    
    return wrapper


def log_exception(logger: logging.Logger, message: str = "An error occurred") -> None:
    """记录异常信息
    
    Args:
        logger: 日志器实例
        message: 错误消息
    """
    logger.exception(message)


class LoggerMixin:
    """日志器混入类
    
    为类提供日志功能，自动使用类名作为日志器名称。
    """
    
    @property
    def logger(self) -> logging.Logger:
        """获取当前类的日志器"""
        return get_logger(f"{self.__class__.__module__}.{self.__class__.__name__}")


# 便捷函数
def debug(message: str, *args, **kwargs) -> None:
    """记录DEBUG级别日志"""
    get_logger("tai").debug(message, *args, **kwargs)


def info(message: str, *args, **kwargs) -> None:
    """记录INFO级别日志"""
    get_logger("tai").info(message, *args, **kwargs)


def warning(message: str, *args, **kwargs) -> None:
    """记录WARNING级别日志"""
    get_logger("tai").warning(message, *args, **kwargs)


def error(message: str, *args, **kwargs) -> None:
    """记录ERROR级别日志"""
    get_logger("tai").error(message, *args, **kwargs)


def critical(message: str, *args, **kwargs) -> None:
    """记录CRITICAL级别日志"""
    get_logger("tai").critical(message, *args, **kwargs)


def exception(message: str = "An error occurred", *args, **kwargs) -> None:
    """记录异常信息"""
    get_logger("tai").exception(message, *args, **kwargs)