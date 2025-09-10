"""
数据存储和管理系统
支持多种存储方式：文件、数据库、内存缓存
"""

import os
import json
import sqlite3
import pickle
import csv
import hashlib
import time
from typing import Dict, List, Optional, Any, Union
from pathlib import Path
from dataclasses import asdict
from datetime import datetime, timedelta
from abc import ABC, abstractmethod
import threading
from concurrent.futures import ThreadPoolExecutor

import pandas as pd
from sqlalchemy import create_engine, Column, Integer, String, Text, DateTime, Float, Boolean
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, Session
from sqlalchemy.pool import StaticPool

from ..utils.logger import setup_logger
from ..utils.config_loader import ConfigLoader
from ..modules.content_extractor import ExtractedContent


# SQLAlchemy模型定义
Base = declarative_base()


class CrawledData(Base):
    """爬取数据模型"""
    __tablename__ = 'crawled_data'
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    url = Column(String(500), unique=True, nullable=False, index=True)
    url_hash = Column(String(64), unique=True, nullable=False, index=True)
    title = Column(Text)
    content = Column(Text)
    author = Column(String(200))
    publish_date = Column(String(50))
    tags = Column(Text)  # JSON格式存储
    images = Column(Text)  # JSON格式存储
    links = Column(Text)  # JSON格式存储
    metadata = Column(Text)  # JSON格式存储
    is_vip = Column(Boolean, default=False, index=True)
    vip_indicators = Column(Text)  # JSON格式存储
    confidence_score = Column(Float, default=0.0)
    extraction_method = Column(String(50))
    crawl_time = Column(DateTime, default=datetime.utcnow, index=True)
    update_time = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    status = Column(String(20), default='success', index=True)  # success, failed, partial


class CrawlTask(Base):
    """爬取任务模型"""
    __tablename__ = 'crawl_tasks'
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    url = Column(String(500), nullable=False)
    task_type = Column(String(50), default='content')  # content, vip_bypass, auth_test
    priority = Column(Integer, default=0, index=True)
    status = Column(String(20), default='pending', index=True)  # pending, running, completed, failed
    created_time = Column(DateTime, default=datetime.utcnow, index=True)
    start_time = Column(DateTime)
    end_time = Column(DateTime)
    error_message = Column(Text)
    retry_count = Column(Integer, default=0)
    max_retries = Column(Integer, default=3)


class StorageInterface(ABC):
    """存储接口抽象基类"""
    
    @abstractmethod
    def save(self, data: ExtractedContent) -> bool:
        """保存数据"""
        pass
    
    @abstractmethod
    def load(self, url: str) -> Optional[ExtractedContent]:
        """加载数据"""
        pass
    
    @abstractmethod
    def exists(self, url: str) -> bool:
        """检查数据是否存在"""
        pass
    
    @abstractmethod
    def delete(self, url: str) -> bool:
        """删除数据"""
        pass
    
    @abstractmethod
    def list_all(self) -> List[str]:
        """列出所有URL"""
        pass
    
    @abstractmethod
    def search(self, query: str) -> List[ExtractedContent]:
        """搜索数据"""
        pass


class FileStorage(StorageInterface):
    """文件存储"""
    
    def __init__(self, storage_dir: str = "data", file_format: str = "json"):
        self.storage_dir = Path(storage_dir)
        self.file_format = file_format.lower()
        self.storage_dir.mkdir(parents=True, exist_ok=True)
        self.logger = setup_logger(self.__class__.__name__)
        self.lock = threading.Lock()
        
        # 创建子目录
        (self.storage_dir / "content").mkdir(exist_ok=True)
        (self.storage_dir / "vip").mkdir(exist_ok=True)
        (self.storage_dir / "failed").mkdir(exist_ok=True)
    
    def _get_file_path(self, url: str, is_vip: bool = False, is_failed: bool = False) -> Path:
        """获取文件路径"""
        url_hash = hashlib.md5(url.encode()).hexdigest()
        
        if is_failed:
            subdir = "failed"
        elif is_vip:
            subdir = "vip"
        else:
            subdir = "content"
        
        filename = f"{url_hash}.{self.file_format}"
        return self.storage_dir / subdir / filename
    
    def save(self, data: ExtractedContent) -> bool:
        """保存数据到文件"""
        try:
            with self.lock:
                file_path = self._get_file_path(data.source_url, data.is_vip)
                
                if self.file_format == "json":
                    with open(file_path, 'w', encoding='utf-8') as f:
                        json.dump(asdict(data), f, ensure_ascii=False, indent=2, default=str)
                
                elif self.file_format == "pickle":
                    with open(file_path, 'wb') as f:
                        pickle.dump(data, f)
                
                elif self.file_format == "csv":
                    self._save_to_csv(data, file_path)
                
                else:
                    raise ValueError(f"不支持的文件格式: {self.file_format}")
                
                self.logger.debug(f"数据已保存: {file_path}")
                return True
                
        except Exception as e:
            self.logger.error(f"保存数据失败: {e}")
            return False
    
    def _save_to_csv(self, data: ExtractedContent, file_path: Path):
        """保存为CSV格式"""
        # 将复杂字段转换为JSON字符串
        row_data = asdict(data)
        for key in ['tags', 'images', 'links', 'metadata', 'vip_indicators']:
            if row_data[key]:
                row_data[key] = json.dumps(row_data[key], ensure_ascii=False)
        
        # 检查文件是否存在，如果不存在则写入表头
        file_exists = file_path.exists()
        
        with open(file_path, 'a', encoding='utf-8', newline='') as f:
            writer = csv.DictWriter(f, fieldnames=row_data.keys())
            if not file_exists:
                writer.writeheader()
            writer.writerow(row_data)
    
    def load(self, url: str) -> Optional[ExtractedContent]:
        """从文件加载数据"""
        try:
            # 尝试从不同目录加载
            for is_vip in [False, True]:
                file_path = self._get_file_path(url, is_vip)
                if file_path.exists():
                    return self._load_from_file(file_path)
            
            return None
            
        except Exception as e:
            self.logger.error(f"加载数据失败: {e}")
            return None
    
    def _load_from_file(self, file_path: Path) -> Optional[ExtractedContent]:
        """从文件加载数据"""
        try:
            if self.file_format == "json":
                with open(file_path, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    return ExtractedContent(**data)
            
            elif self.file_format == "pickle":
                with open(file_path, 'rb') as f:
                    return pickle.load(f)
            
            else:
                raise ValueError(f"加载不支持的文件格式: {self.file_format}")
                
        except Exception as e:
            self.logger.error(f"从文件加载数据失败: {e}")
            return None
    
    def exists(self, url: str) -> bool:
        """检查文件是否存在"""
        for is_vip in [False, True]:
            file_path = self._get_file_path(url, is_vip)
            if file_path.exists():
                return True
        return False
    
    def delete(self, url: str) -> bool:
        """删除文件"""
        try:
            deleted = False
            for is_vip in [False, True]:
                file_path = self._get_file_path(url, is_vip)
                if file_path.exists():
                    file_path.unlink()
                    deleted = True
            return deleted
        except Exception as e:
            self.logger.error(f"删除文件失败: {e}")
            return False
    
    def list_all(self) -> List[str]:
        """列出所有已保存的URL"""
        urls = []
        try:
            for subdir in ["content", "vip"]:
                dir_path = self.storage_dir / subdir
                if dir_path.exists():
                    for file_path in dir_path.glob(f"*.{self.file_format}"):
                        data = self._load_from_file(file_path)
                        if data and data.source_url:
                            urls.append(data.source_url)
        except Exception as e:
            self.logger.error(f"列出文件失败: {e}")
        
        return urls
    
    def search(self, query: str) -> List[ExtractedContent]:
        """搜索数据"""
        results = []
        query_lower = query.lower()
        
        try:
            for subdir in ["content", "vip"]:
                dir_path = self.storage_dir / subdir
                if dir_path.exists():
                    for file_path in dir_path.glob(f"*.{self.file_format}"):
                        data = self._load_from_file(file_path)
                        if data and self._matches_query(data, query_lower):
                            results.append(data)
        except Exception as e:
            self.logger.error(f"搜索数据失败: {e}")
        
        return results
    
    def _matches_query(self, data: ExtractedContent, query: str) -> bool:
        """检查数据是否匹配查询"""
        searchable_text = f"{data.title} {data.content} {data.author} {' '.join(data.tags)}".lower()
        return query in searchable_text


class DatabaseStorage(StorageInterface):
    """数据库存储"""
    
    def __init__(self, database_url: str = None, config: ConfigLoader = None):
        self.config = config or ConfigLoader()
        self.logger = setup_logger(self.__class__.__name__)
        
        # 获取数据库配置
        if not database_url:
            db_config = self.config.get('storage.database', {})
            db_type = db_config.get('type', 'sqlite')
            
            if db_type == 'sqlite':
                db_path = Path("data") / "crawler_data.db"
                db_path.parent.mkdir(exist_ok=True)
                database_url = f"sqlite:///{db_path}"
            else:
                # 其他数据库类型的URL构建
                host = db_config.get('host', 'localhost')
                port = db_config.get('port', 3306)
                username = db_config.get('username', '')
                password = db_config.get('password', '')
                database = db_config.get('database', 'crawler_data')
                
                if db_type == 'mysql':
                    database_url = f"mysql+pymysql://{username}:{password}@{host}:{port}/{database}"
                elif db_type == 'postgresql':
                    database_url = f"postgresql://{username}:{password}@{host}:{port}/{database}"
        
        # 创建数据库引擎
        if 'sqlite' in database_url:
            self.engine = create_engine(
                database_url,
                poolclass=StaticPool,
                connect_args={'check_same_thread': False}
            )
        else:
            self.engine = create_engine(database_url, pool_pre_ping=True)
        
        # 创建表
        Base.metadata.create_all(self.engine)
        
        # 创建会话工厂
        self.SessionLocal = sessionmaker(bind=self.engine)
        
        self.logger.info(f"数据库存储初始化完成: {database_url}")
    
    def _get_db_session(self) -> Session:
        """获取数据库会话"""
        return self.SessionLocal()
    
    def _url_to_hash(self, url: str) -> str:
        """URL转哈希"""
        return hashlib.md5(url.encode()).hexdigest()
    
    def save(self, data: ExtractedContent) -> bool:
        """保存数据到数据库"""
        session = self._get_db_session()
        try:
            url_hash = self._url_to_hash(data.source_url)
            
            # 检查是否已存在
            existing = session.query(CrawledData).filter_by(url_hash=url_hash).first()
            
            if existing:
                # 更新现有记录
                existing.title = data.title
                existing.content = data.content
                existing.author = data.author
                existing.publish_date = data.publish_date
                existing.tags = json.dumps(data.tags, ensure_ascii=False)
                existing.images = json.dumps(data.images, ensure_ascii=False)
                existing.links = json.dumps(data.links, ensure_ascii=False)
                existing.metadata = json.dumps(data.metadata, ensure_ascii=False)
                existing.is_vip = data.is_vip
                existing.vip_indicators = json.dumps(data.vip_indicators, ensure_ascii=False)
                existing.confidence_score = data.confidence_score
                existing.extraction_method = data.extraction_method
                existing.update_time = datetime.utcnow()
                existing.status = 'success' if data.content else 'partial'
            else:
                # 创建新记录
                new_record = CrawledData(
                    url=data.source_url,
                    url_hash=url_hash,
                    title=data.title,
                    content=data.content,
                    author=data.author,
                    publish_date=data.publish_date,
                    tags=json.dumps(data.tags, ensure_ascii=False),
                    images=json.dumps(data.images, ensure_ascii=False),
                    links=json.dumps(data.links, ensure_ascii=False),
                    metadata=json.dumps(data.metadata, ensure_ascii=False),
                    is_vip=data.is_vip,
                    vip_indicators=json.dumps(data.vip_indicators, ensure_ascii=False),
                    confidence_score=data.confidence_score,
                    extraction_method=data.extraction_method,
                    status='success' if data.content else 'partial'
                )
                session.add(new_record)
            
            session.commit()
            self.logger.debug(f"数据已保存到数据库: {data.source_url[:50]}...")
            return True
            
        except Exception as e:
            session.rollback()
            self.logger.error(f"保存数据到数据库失败: {e}")
            return False
        finally:
            session.close()
    
    def load(self, url: str) -> Optional[ExtractedContent]:
        """从数据库加载数据"""
        session = self._get_db_session()
        try:
            url_hash = self._url_to_hash(url)
            record = session.query(CrawledData).filter_by(url_hash=url_hash).first()
            
            if record:
                return self._record_to_content(record)
            return None
            
        except Exception as e:
            self.logger.error(f"从数据库加载数据失败: {e}")
            return None
        finally:
            session.close()
    
    def _record_to_content(self, record: CrawledData) -> ExtractedContent:
        """数据库记录转换为ExtractedContent"""
        return ExtractedContent(
            title=record.title or "",
            content=record.content or "",
            author=record.author or "",
            publish_date=record.publish_date or "",
            tags=json.loads(record.tags) if record.tags else [],
            images=json.loads(record.images) if record.images else [],
            links=json.loads(record.links) if record.links else [],
            metadata=json.loads(record.metadata) if record.metadata else {},
            is_vip=record.is_vip or False,
            vip_indicators=json.loads(record.vip_indicators) if record.vip_indicators else [],
            confidence_score=record.confidence_score or 0.0,
            extraction_method=record.extraction_method or "",
            source_url=record.url
        )
    
    def exists(self, url: str) -> bool:
        """检查数据是否存在"""
        session = self._get_db_session()
        try:
            url_hash = self._url_to_hash(url)
            count = session.query(CrawledData).filter_by(url_hash=url_hash).count()
            return count > 0
        except Exception as e:
            self.logger.error(f"检查数据存在性失败: {e}")
            return False
        finally:
            session.close()
    
    def delete(self, url: str) -> bool:
        """删除数据"""
        session = self._get_db_session()
        try:
            url_hash = self._url_to_hash(url)
            deleted = session.query(CrawledData).filter_by(url_hash=url_hash).delete()
            session.commit()
            return deleted > 0
        except Exception as e:
            session.rollback()
            self.logger.error(f"删除数据失败: {e}")
            return False
        finally:
            session.close()
    
    def list_all(self) -> List[str]:
        """列出所有URL"""
        session = self._get_db_session()
        try:
            urls = session.query(CrawledData.url).all()
            return [url[0] for url in urls]
        except Exception as e:
            self.logger.error(f"列出所有URL失败: {e}")
            return []
        finally:
            session.close()
    
    def search(self, query: str) -> List[ExtractedContent]:
        """搜索数据"""
        session = self._get_db_session()
        try:
            # 简单的文本搜索
            records = session.query(CrawledData).filter(
                (CrawledData.title.contains(query)) |
                (CrawledData.content.contains(query)) |
                (CrawledData.author.contains(query))
            ).all()
            
            return [self._record_to_content(record) for record in records]
            
        except Exception as e:
            self.logger.error(f"搜索数据失败: {e}")
            return []
        finally:
            session.close()
    
    def get_statistics(self) -> Dict[str, Any]:
        """获取统计信息"""
        session = self._get_db_session()
        try:
            total_count = session.query(CrawledData).count()
            vip_count = session.query(CrawledData).filter_by(is_vip=True).count()
            success_count = session.query(CrawledData).filter_by(status='success').count()
            
            return {
                'total_count': total_count,
                'vip_count': vip_count,
                'success_count': success_count,
                'success_rate': success_count / max(total_count, 1) * 100
            }
        except Exception as e:
            self.logger.error(f"获取统计信息失败: {e}")
            return {}
        finally:
            session.close()


class DataManager:
    """数据管理器 - 统一管理多种存储方式"""
    
    def __init__(self, config: ConfigLoader = None):
        self.config = config or ConfigLoader()
        self.logger = setup_logger(self.__class__.__name__)
        
        # 获取存储配置
        storage_type = self.config.get('storage.type', 'file')
        
        # 初始化存储引擎
        if storage_type == 'file':
            file_format = self.config.get('storage.file_format', 'json')
            self.storage = FileStorage(file_format=file_format)
        elif storage_type == 'database':
            self.storage = DatabaseStorage(config=config)
        elif storage_type == 'mixed':
            # 混合存储：文件+数据库
            self.file_storage = FileStorage()
            self.db_storage = DatabaseStorage(config=config)
            self.storage = self.db_storage  # 主存储使用数据库
        else:
            raise ValueError(f"不支持的存储类型: {storage_type}")
        
        # 内存缓存
        self.cache = {}
        self.cache_ttl = 3600  # 1小时缓存TTL
        self.cache_lock = threading.Lock()
        
        self.logger.info(f"数据管理器初始化完成，存储类型: {storage_type}")
    
    def save_content(self, content: ExtractedContent) -> bool:
        """保存内容"""
        try:
            # 保存到主存储
            success = self.storage.save(content)
            
            # 如果是混合存储，同时保存到文件
            if hasattr(self, 'file_storage'):
                self.file_storage.save(content)
            
            # 更新缓存
            if success:
                with self.cache_lock:
                    cache_key = self._get_cache_key(content.source_url)
                    self.cache[cache_key] = {
                        'data': content,
                        'timestamp': time.time()
                    }
            
            return success
            
        except Exception as e:
            self.logger.error(f"保存内容失败: {e}")
            return False
    
    def load_content(self, url: str, use_cache: bool = True) -> Optional[ExtractedContent]:
        """加载内容"""
        try:
            # 先检查缓存
            if use_cache:
                cached_content = self._get_from_cache(url)
                if cached_content:
                    return cached_content
            
            # 从存储加载
            content = self.storage.load(url)
            
            # 更新缓存
            if content and use_cache:
                with self.cache_lock:
                    cache_key = self._get_cache_key(url)
                    self.cache[cache_key] = {
                        'data': content,
                        'timestamp': time.time()
                    }
            
            return content
            
        except Exception as e:
            self.logger.error(f"加载内容失败: {e}")
            return None
    
    def _get_cache_key(self, url: str) -> str:
        """获取缓存键"""
        return hashlib.md5(url.encode()).hexdigest()
    
    def _get_from_cache(self, url: str) -> Optional[ExtractedContent]:
        """从缓存获取内容"""
        with self.cache_lock:
            cache_key = self._get_cache_key(url)
            if cache_key in self.cache:
                cache_item = self.cache[cache_key]
                # 检查是否过期
                if time.time() - cache_item['timestamp'] < self.cache_ttl:
                    return cache_item['data']
                else:
                    # 移除过期缓存
                    del self.cache[cache_key]
        
        return None
    
    def clear_cache(self):
        """清除缓存"""
        with self.cache_lock:
            self.cache.clear()
        self.logger.info("缓存已清除")
    
    def export_data(self, format: str = 'json', output_file: str = None) -> bool:
        """导出数据"""
        try:
            urls = self.storage.list_all()
            data_list = []
            
            for url in urls:
                content = self.storage.load(url)
                if content:
                    data_list.append(asdict(content))
            
            if not output_file:
                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                output_file = f"exported_data_{timestamp}.{format}"
            
            if format.lower() == 'json':
                with open(output_file, 'w', encoding='utf-8') as f:
                    json.dump(data_list, f, ensure_ascii=False, indent=2, default=str)
            
            elif format.lower() == 'csv':
                if data_list:
                    df = pd.DataFrame(data_list)
                    df.to_csv(output_file, index=False, encoding='utf-8')
            
            elif format.lower() == 'excel':
                if data_list:
                    df = pd.DataFrame(data_list)
                    df.to_excel(output_file, index=False)
            
            else:
                raise ValueError(f"不支持的导出格式: {format}")
            
            self.logger.info(f"数据已导出: {output_file}")
            return True
            
        except Exception as e:
            self.logger.error(f"导出数据失败: {e}")
            return False
    
    def import_data(self, input_file: str) -> bool:
        """导入数据"""
        try:
            file_ext = Path(input_file).suffix.lower()
            
            if file_ext == '.json':
                with open(input_file, 'r', encoding='utf-8') as f:
                    data_list = json.load(f)
            
            elif file_ext == '.csv':
                df = pd.read_csv(input_file)
                data_list = df.to_dict('records')
            
            elif file_ext in ['.xlsx', '.xls']:
                df = pd.read_excel(input_file)
                data_list = df.to_dict('records')
            
            else:
                raise ValueError(f"不支持的导入格式: {file_ext}")
            
            # 导入数据
            success_count = 0
            for data_dict in data_list:
                try:
                    content = ExtractedContent(**data_dict)
                    if self.save_content(content):
                        success_count += 1
                except Exception as e:
                    self.logger.warning(f"导入单条数据失败: {e}")
                    continue
            
            self.logger.info(f"数据导入完成: {success_count}/{len(data_list)}")
            return True
            
        except Exception as e:
            self.logger.error(f"导入数据失败: {e}")
            return False
    
    def get_storage_info(self) -> Dict[str, Any]:
        """获取存储信息"""
        info = {
            'storage_type': type(self.storage).__name__,
            'cache_size': len(self.cache),
            'total_urls': len(self.storage.list_all())
        }
        
        # 如果是数据库存储，添加统计信息
        if isinstance(self.storage, DatabaseStorage):
            info.update(self.storage.get_statistics())
        
        return info


# 使用示例
if __name__ == "__main__":
    from ..modules.content_extractor import ExtractedContent
    
    # 创建数据管理器
    data_manager = DataManager()
    
    # 创建测试数据
    test_content = ExtractedContent(
        title="测试文章",
        content="这是一篇测试文章的内容...",
        author="测试作者",
        is_vip=True,
        vip_indicators=["vip", "付费"],
        confidence_score=0.8,
        source_url="https://example.com/test-article"
    )
    
    # 保存数据
    success = data_manager.save_content(test_content)
    print(f"保存结果: {success}")
    
    # 加载数据
    loaded_content = data_manager.load_content(test_content.source_url)
    if loaded_content:
        print(f"加载成功: {loaded_content.title}")
    
    # 获取存储信息
    storage_info = data_manager.get_storage_info()
    print(f"存储信息: {storage_info}")
    
    # 导出数据
    export_success = data_manager.export_data('json', 'test_export.json')
    print(f"导出结果: {export_success}")