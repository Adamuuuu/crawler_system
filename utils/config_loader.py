"""
配置加载器 - 统一管理配置文件
"""

import os
import yaml
import json
from typing import Any, Dict, Optional
from pathlib import Path


class ConfigLoader:
    """配置文件加载器"""
    
    def __init__(self, config_path: str = None):
        """初始化配置加载器"""
        self.config_data = {}
        self.config_path = self._get_config_path(config_path)
        self.load_config()
    
    def _get_config_path(self, config_path: str = None) -> str:
        """获取配置文件路径"""
        if config_path and os.path.exists(config_path):
            return config_path
        
        # 默认配置文件位置
        current_dir = Path(__file__).parent.parent
        default_config = current_dir / "config" / "config.yaml"
        
        if default_config.exists():
            return str(default_config)
        
        # 如果没有找到配置文件，使用默认配置
        return None
    
    def load_config(self):
        """加载配置文件"""
        if not self.config_path:
            self.config_data = self._get_default_config()
            return
        
        try:
            with open(self.config_path, 'r', encoding='utf-8') as f:
                if self.config_path.endswith('.yaml') or self.config_path.endswith('.yml'):
                    self.config_data = yaml.safe_load(f) or {}
                elif self.config_path.endswith('.json'):
                    self.config_data = json.load(f) or {}
                else:
                    raise ValueError(f"不支持的配置文件格式: {self.config_path}")
        except Exception as e:
            print(f"加载配置文件失败: {e}")
            self.config_data = self._get_default_config()
    
    def _get_default_config(self) -> Dict:
        """获取默认配置"""
        return {
            'crawler': {
                'name': 'PenetrationCrawler',
                'version': '1.0.0',
                'max_workers': 10,
                'timeout': 30,
                'retry_times': 3,
                'delay_range': [1, 3]
            },
            'anti_detection': {
                'rotate_user_agents': True,
                'use_proxy': False,
                'random_headers': True,
                'simulate_human': True,
                'javascript_support': True
            },
            'proxy': {
                'enabled': False,
                'type': 'http',
                'pool_size': 50,
                'test_url': 'http://httpbin.org/ip'
            },
            'session': {
                'cookie_jar_enabled': True,
                'session_timeout': 1800,
                'keep_alive': True,
                'max_redirects': 10
            },
            'storage': {
                'type': 'file',
                'file_format': 'json',
                'database': {
                    'type': 'sqlite',
                    'host': 'localhost',
                    'port': 3306,
                    'username': '',
                    'password': '',
                    'database': 'crawler_data'
                }
            },
            'logging': {
                'level': 'INFO',
                'file_enabled': True,
                'console_enabled': True,
                'max_size': '10MB',
                'backup_count': 5
            },
            'targets': {
                'default': {
                    'base_url': '',
                    'login_url': '',
                    'vip_patterns': [],
                    'headers': {},
                    'cookies': {}
                }
            },
            'extraction': {
                'title_selectors': ['h1', 'h2', '.title', '#title'],
                'content_selectors': ['.content', '.article', '#main', '.post'],
                'vip_indicators': ['vip', 'premium', 'member', '付费', '会员']
            },
            'security': {
                'max_requests_per_second': 5,
                'respect_robots_txt': False,
                'user_agent_rotation': True,
                'ip_rotation': False
            }
        }
    
    def get(self, key: str, default: Any = None) -> Any:
        """获取配置值（支持点号分隔的嵌套键）"""
        keys = key.split('.')
        value = self.config_data
        
        try:
            for k in keys:
                value = value[k]
            return value
        except (KeyError, TypeError):
            return default
    
    def set(self, key: str, value: Any):
        """设置配置值（支持点号分隔的嵌套键）"""
        keys = key.split('.')
        config = self.config_data
        
        # 导航到最后一个键的父级
        for k in keys[:-1]:
            if k not in config:
                config[k] = {}
            config = config[k]
        
        # 设置值
        config[keys[-1]] = value
    
    def update(self, new_config: Dict):
        """更新配置"""
        self._deep_update(self.config_data, new_config)
    
    def _deep_update(self, base_dict: Dict, update_dict: Dict):
        """深度更新字典"""
        for key, value in update_dict.items():
            if key in base_dict and isinstance(base_dict[key], dict) and isinstance(value, dict):
                self._deep_update(base_dict[key], value)
            else:
                base_dict[key] = value
    
    def save_config(self, path: str = None):
        """保存配置到文件"""
        save_path = path or self.config_path
        if not save_path:
            raise ValueError("没有指定保存路径")
        
        try:
            with open(save_path, 'w', encoding='utf-8') as f:
                if save_path.endswith('.yaml') or save_path.endswith('.yml'):
                    yaml.dump(self.config_data, f, default_flow_style=False, allow_unicode=True)
                elif save_path.endswith('.json'):
                    json.dump(self.config_data, f, ensure_ascii=False, indent=2)
                else:
                    raise ValueError(f"不支持的配置文件格式: {save_path}")
        except Exception as e:
            raise Exception(f"保存配置文件失败: {e}")
    
    def reload(self):
        """重新加载配置文件"""
        self.load_config()
    
    def get_all(self) -> Dict:
        """获取所有配置"""
        return self.config_data.copy()
    
    def __str__(self) -> str:
        """字符串表示"""
        return f"ConfigLoader(path={self.config_path})"
    
    def __repr__(self) -> str:
        """详细字符串表示"""
        return f"ConfigLoader(path={self.config_path}, keys={list(self.config_data.keys())})"


# 使用示例
if __name__ == "__main__":
    # 创建配置加载器
    config = ConfigLoader()
    
    # 获取配置值
    print(f"爬虫名称: {config.get('crawler.name')}")
    print(f"最大工作线程: {config.get('crawler.max_workers')}")
    print(f"超时时间: {config.get('crawler.timeout')}")
    
    # 设置配置值
    config.set('crawler.max_workers', 20)
    print(f"更新后的最大工作线程: {config.get('crawler.max_workers')}")
    
    # 获取不存在的配置（返回默认值）
    print(f"不存在的配置: {config.get('some.nonexistent.key', 'default_value')}")
    
    # 打印所有配置
    print("\n所有配置:")
    import pprint
    pprint.pprint(config.get_all())