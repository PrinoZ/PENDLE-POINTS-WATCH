"""
工具函数模块
"""
import json
import logging
import os
from pathlib import Path
from typing import Any, Dict, Optional
from datetime import datetime
import yaml


def setup_logging(config: Dict[str, Any]) -> logging.Logger:
    """设置日志配置"""
    log_config = config.get("logging", {})
    log_level = log_config.get("level", "INFO")
    log_file = log_config.get("file_path", "logs/bot.log")
    
    # 创建日志目录
    log_path = Path(log_file)
    log_path.parent.mkdir(parents=True, exist_ok=True)
    
    # 配置日志格式
    log_format = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
    date_format = "%Y-%m-%d %H:%M:%S"
    
    # 配置日志处理器
    logging.basicConfig(
        level=getattr(logging, log_level.upper()),
        format=log_format,
        datefmt=date_format,
        handlers=[
            logging.FileHandler(log_file, encoding="utf-8"),
            logging.StreamHandler()
        ]
    )
    
    return logging.getLogger(__name__)


def load_config(config_path: str = "config/config.yaml") -> Dict[str, Any]:
    """加载配置文件"""
    config_file = Path(config_path)
    if not config_file.exists():
        raise FileNotFoundError(f"配置文件不存在: {config_path}")
    
    with open(config_file, "r", encoding="utf-8") as f:
        config = yaml.safe_load(f)
    
    return config


def ensure_directory(path: str):
    """确保目录存在"""
    Path(path).mkdir(parents=True, exist_ok=True)


def load_json_file(file_path: str) -> Optional[Dict[str, Any]]:
    """加载JSON文件"""
    path = Path(file_path)
    if not path.exists():
        return None
    
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def save_json_file(file_path: str, data: Dict[str, Any]):
    """保存JSON文件"""
    path = Path(file_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


def wei_to_eth(wei: int) -> float:
    """将wei转换为ETH"""
    return wei / 1e18


def eth_to_wei(eth: float) -> int:
    """将ETH转换为wei"""
    return int(eth * 1e18)


def format_time(timestamp: float) -> str:
    """格式化时间戳"""
    return datetime.fromtimestamp(timestamp).strftime("%Y-%m-%d %H:%M:%S")


def parse_time(time_str: str) -> datetime:
    """解析时间字符串（HH:MM格式）"""
    return datetime.strptime(time_str, "%H:%M")


def get_current_time_str() -> str:
    """获取当前时间字符串"""
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def validate_address(address: str) -> bool:
    """验证以太坊地址格式"""
    if not address:
        return False
    return address.startswith("0x") and len(address) == 42


def safe_float(value: Any, default: float = 0.0) -> float:
    """安全转换为float"""
    try:
        return float(value)
    except (ValueError, TypeError):
        return default


def safe_int(value: Any, default: int = 0) -> int:
    """安全转换为int"""
    try:
        return int(value)
    except (ValueError, TypeError):
        return default

