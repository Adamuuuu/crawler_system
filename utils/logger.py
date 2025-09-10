"""
日志管理器 - 统一的日志记录功能
"""

import os
import logging
import logging.handlers
from pathlib import Path
from typing import Optional
from datetime import datetime


def setup_logger(
    name: str = "CrawlerSystem",
    level: str = "INFO",
    file_enabled: bool = True,
    console_enabled: bool = True,
    log_dir: str = None,
    max_size: str = "10MB",
    backup_count: int = 5
) -> logging.Logger:
    """
    设置并返回配置好的日志记录器
    
    Args:
        name: 日志记录器名称
        level: 日志级别 (DEBUG, INFO, WARNING, ERROR, CRITICAL)
        file_enabled: 是否启用文件日志
        console_enabled: 是否启用控制台日志
        log_dir: 日志文件目录
        max_size: 最大文件大小
        backup_count: 备份文件数量
    
    Returns:
        配置好的日志记录器
    """
    # 创建日志记录器
    logger = logging.getLogger(name)
    logger.setLevel(getattr(logging, level.upper()))
    
    # 如果已经有处理器，先清除
    if logger.handlers:
        logger.handlers.clear()
    
    # 日志格式
    formatter = logging.Formatter(
        fmt='%(asctime)s - %(name)s - %(levelname)s - %(filename)s:%(lineno)d - %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )
    
    # 控制台处理器
    if console_enabled:
        console_handler = logging.StreamHandler()
        console_handler.setLevel(logging.DEBUG)
        console_handler.setFormatter(formatter)
        logger.addHandler(console_handler)
    
    # 文件处理器
    if file_enabled:
        # 确定日志目录
        if not log_dir:
            current_dir = Path(__file__).parent.parent
            log_dir = current_dir / "logs"
        
        log_dir = Path(log_dir)
        log_dir.mkdir(exist_ok=True)
        
        # 解析文件大小
        size_bytes = _parse_size(max_size)
        
        # 创建按大小轮转的文件处理器
        log_file = log_dir / f"{name}_{datetime.now().strftime('%Y%m%d')}.log"
        file_handler = logging.handlers.RotatingFileHandler(
            filename=log_file,
            maxBytes=size_bytes,
            backupCount=backup_count,
            encoding='utf-8'
        )
        file_handler.setLevel(logging.DEBUG)
        file_handler.setFormatter(formatter)
        logger.addHandler(file_handler)
        
        # 创建错误日志文件处理器
        error_log_file = log_dir / f"{name}_error_{datetime.now().strftime('%Y%m%d')}.log"
        error_handler = logging.handlers.RotatingFileHandler(
            filename=error_log_file,
            maxBytes=size_bytes,
            backupCount=backup_count,
            encoding='utf-8'
        )
        error_handler.setLevel(logging.ERROR)
        error_handler.setFormatter(formatter)
        logger.addHandler(error_handler)
    
    return logger


def _parse_size(size_str: str) -> int:
    """
    解析文件大小字符串为字节数
    
    Args:
        size_str: 大小字符串，如 "10MB", "1GB", "500KB"
    
    Returns:
        字节数
    """
    size_str = size_str.upper().strip()
    
    # 单位映射
    units = {
        'B': 1,
        'KB': 1024,
        'MB': 1024 * 1024,
        'GB': 1024 * 1024 * 1024,
        'TB': 1024 * 1024 * 1024 * 1024
    }
    
    # 提取数字和单位
    import re
    match = re.match(r'^(\d+(?:\.\d+)?)\s*([A-Z]*B?)$', size_str)
    if not match:
        # 默认为字节
        try:
            return int(size_str)
        except ValueError:
            return 10 * 1024 * 1024  # 默认10MB
    
    number, unit = match.groups()
    
    # 如果没有单位，默认为字节
    if not unit:
        unit = 'B'
    
    # 转换为字节
    return int(float(number) * units.get(unit, 1))


class LoggerManager:
    """日志管理器类"""
    
    _loggers = {}
    
    @classmethod
    def get_logger(
        cls,
        name: str,
        level: str = "INFO",
        file_enabled: bool = True,
        console_enabled: bool = True,
        **kwargs
    ) -> logging.Logger:
        """
        获取或创建日志记录器
        
        Args:
            name: 日志记录器名称
            level: 日志级别
            file_enabled: 是否启用文件日志
            console_enabled: 是否启用控制台日志
            **kwargs: 其他参数
        
        Returns:
            日志记录器
        """
        if name not in cls._loggers:
            cls._loggers[name] = setup_logger(
                name=name,
                level=level,
                file_enabled=file_enabled,
                console_enabled=console_enabled,
                **kwargs
            )
        return cls._loggers[name]
    
    @classmethod
    def set_level(cls, name: str, level: str):
        """设置指定日志记录器的级别"""
        if name in cls._loggers:
            cls._loggers[name].setLevel(getattr(logging, level.upper()))
    
    @classmethod
    def set_all_level(cls, level: str):
        """设置所有日志记录器的级别"""
        for logger in cls._loggers.values():
            logger.setLevel(getattr(logging, level.upper()))
    
    @classmethod
    def clear_loggers(cls):
        """清除所有日志记录器"""
        for logger in cls._loggers.values():
            for handler in logger.handlers[:]:
                handler.close()
                logger.removeHandler(handler)
        cls._loggers.clear()


class PerformanceLogger:
    """性能日志记录器"""
    
    def __init__(self, logger: logging.Logger):
        self.logger = logger
        self.start_time = None
        self.operation_name = None
    
    def start(self, operation_name: str):
        """开始记录操作"""
        self.operation_name = operation_name
        self.start_time = datetime.now()
        self.logger.debug(f"开始执行: {operation_name}")
    
    def end(self, success: bool = True, details: str = None):
        """结束记录操作"""
        if self.start_time is None:
            return
        
        duration = (datetime.now() - self.start_time).total_seconds()
        status = "成功" if success else "失败"
        
        message = f"操作完成: {self.operation_name} - {status} - 耗时: {duration:.3f}秒"
        if details:
            message += f" - {details}"
        
        if success:
            self.logger.info(message)
        else:
            self.logger.error(message)
        
        # 重置状态
        self.start_time = None
        self.operation_name = None
    
    def __enter__(self):
        """上下文管理器入口"""
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        """上下文管理器出口"""
        success = exc_type is None
        details = str(exc_val) if exc_val else None
        self.end(success, details)


def performance_log(operation_name: str, logger: logging.Logger = None):
    """
    性能日志装饰器
    
    Args:
        operation_name: 操作名称
        logger: 日志记录器，如果为None则使用默认记录器
    
    Returns:
        装饰器函数
    """
    if logger is None:
        logger = LoggerManager.get_logger("Performance")
    
    def decorator(func):
        def wrapper(*args, **kwargs):
            perf_logger = PerformanceLogger(logger)
            perf_logger.start(operation_name)
            
            try:
                result = func(*args, **kwargs)
                perf_logger.end(True)
                return result
            except Exception as e:
                perf_logger.end(False, str(e))
                raise
        
        return wrapper
    return decorator


# 使用示例
if __name__ == "__main__":
    # 基本日志使用
    logger = setup_logger("TestLogger", level="DEBUG")
    
    logger.debug("这是调试信息")
    logger.info("这是普通信息")
    logger.warning("这是警告信息")
    logger.error("这是错误信息")
    logger.critical("这是严重错误信息")
    
    # 使用日志管理器
    crawler_logger = LoggerManager.get_logger("CrawlerEngine")
    crawler_logger.info("爬虫引擎启动")
    
    # 使用性能日志记录器
    perf_logger = PerformanceLogger(crawler_logger)
    perf_logger.start("测试操作")
    
    import time
    time.sleep(1)  # 模拟操作
    
    perf_logger.end(True, "操作完成")
    
    # 使用性能日志装饰器
    @performance_log("复杂计算", crawler_logger)
    def complex_calculation():
        time.sleep(0.5)
        return "计算结果"
    
    result = complex_calculation()
    print(f"结果: {result}")
    
    # 使用上下文管理器
    with PerformanceLogger(crawler_logger) as perf:
        perf.start("上下文操作")
        time.sleep(0.2)
        # 自动调用 end()