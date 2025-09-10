"""
核心爬虫引擎
提供统一的爬虫接口和基础功能
"""

import asyncio
import time
import random
import json
from typing import Dict, List, Optional, Union, Callable
from dataclasses import dataclass
from urllib.parse import urljoin, urlparse
import logging

import requests
import aiohttp
from bs4 import BeautifulSoup
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

from ..utils.config_loader import ConfigLoader
from ..utils.logger import setup_logger
from ..modules.anti_detection import AntiDetectionManager
from ..modules.session_manager import SessionManager


@dataclass
class CrawlResult:
    """爬取结果数据类"""
    url: str
    status_code: int
    headers: Dict
    content: str
    html: str
    cookies: Dict
    response_time: float
    is_vip_content: bool = False
    extracted_data: Dict = None
    error: str = None


class BaseCrawler:
    """基础爬虫类"""
    
    def __init__(self, config_path: str = None):
        """初始化爬虫"""
        self.config = ConfigLoader(config_path)
        self.logger = setup_logger(
            name=self.__class__.__name__,
            level=self.config.get('logging.level', 'INFO')
        )
        
        # 初始化组件
        self.anti_detection = AntiDetectionManager(self.config)
        self.session_manager = SessionManager(self.config)
        
        # 爬虫状态
        self.is_running = False
        self.stats = {
            'total_requests': 0,
            'successful_requests': 0,
            'failed_requests': 0,
            'vip_content_found': 0,
            'start_time': None,
            'end_time': None
        }
        
    def start(self):
        """启动爬虫"""
        self.logger.info("启动爬虫引擎...")
        self.is_running = True
        self.stats['start_time'] = time.time()
        
    def stop(self):
        """停止爬虫"""
        self.logger.info("停止爬虫引擎...")
        self.is_running = False
        self.stats['end_time'] = time.time()
        self._print_stats()
        
    def _print_stats(self):
        """打印统计信息"""
        duration = self.stats['end_time'] - self.stats['start_time']
        success_rate = (self.stats['successful_requests'] / 
                       max(self.stats['total_requests'], 1)) * 100
        
        self.logger.info(f"爬虫统计信息:")
        self.logger.info(f"- 运行时间: {duration:.2f}秒")
        self.logger.info(f"- 总请求数: {self.stats['total_requests']}")
        self.logger.info(f"- 成功请求: {self.stats['successful_requests']}")
        self.logger.info(f"- 失败请求: {self.stats['failed_requests']}")
        self.logger.info(f"- 成功率: {success_rate:.2f}%")
        self.logger.info(f"- VIP内容发现: {self.stats['vip_content_found']}")
        
    def get_random_delay(self) -> float:
        """获取随机延时"""
        delay_range = self.config.get('crawler.delay_range', [1, 3])
        return random.uniform(delay_range[0], delay_range[1])


class HttpCrawler(BaseCrawler):
    """HTTP 爬虫 - 用于静态内容爬取"""
    
    def __init__(self, config_path: str = None):
        super().__init__(config_path)
        self.session = self.session_manager.create_session()
        
    def crawl(self, url: str, **kwargs) -> CrawlResult:
        """爬取单个URL"""
        start_time = time.time()
        self.stats['total_requests'] += 1
        
        try:
            # 反反爬虫处理
            headers = self.anti_detection.get_headers()
            proxies = self.anti_detection.get_proxy()
            
            # 合并用户自定义headers
            if 'headers' in kwargs:
                headers.update(kwargs['headers'])
                
            # 发起请求
            response = self.session.get(
                url,
                headers=headers,
                proxies=proxies,
                timeout=self.config.get('crawler.timeout', 30),
                **kwargs
            )
            
            # 解析响应
            soup = BeautifulSoup(response.text, 'html.parser')
            
            result = CrawlResult(
                url=url,
                status_code=response.status_code,
                headers=dict(response.headers),
                content=response.text,
                html=str(soup),
                cookies=dict(response.cookies),
                response_time=time.time() - start_time
            )
            
            self.stats['successful_requests'] += 1
            self.logger.debug(f"成功爬取: {url}")
            
            # 随机延时
            time.sleep(self.get_random_delay())
            
            return result
            
        except Exception as e:
            self.stats['failed_requests'] += 1
            self.logger.error(f"爬取失败 {url}: {str(e)}")
            
            return CrawlResult(
                url=url,
                status_code=0,
                headers={},
                content="",
                html="",
                cookies={},
                response_time=time.time() - start_time,
                error=str(e)
            )
    
    def crawl_multiple(self, urls: List[str], **kwargs) -> List[CrawlResult]:
        """批量爬取URL"""
        results = []
        for url in urls:
            if not self.is_running:
                break
            result = self.crawl(url, **kwargs)
            results.append(result)
        return results


class AsyncHttpCrawler(BaseCrawler):
    """异步HTTP爬虫 - 高效并发爬取"""
    
    def __init__(self, config_path: str = None):
        super().__init__(config_path)
        self.semaphore = asyncio.Semaphore(
            self.config.get('crawler.max_workers', 10)
        )
        
    async def crawl(self, url: str, session: aiohttp.ClientSession, **kwargs) -> CrawlResult:
        """异步爬取单个URL"""
        async with self.semaphore:
            start_time = time.time()
            self.stats['total_requests'] += 1
            
            try:
                # 反反爬虫处理
                headers = self.anti_detection.get_headers()
                
                # 合并用户自定义headers
                if 'headers' in kwargs:
                    headers.update(kwargs['headers'])
                
                # 发起异步请求
                async with session.get(
                    url,
                    headers=headers,
                    timeout=aiohttp.ClientTimeout(
                        total=self.config.get('crawler.timeout', 30)
                    ),
                    **kwargs
                ) as response:
                    content = await response.text()
                    
                    # 解析响应
                    soup = BeautifulSoup(content, 'html.parser')
                    
                    result = CrawlResult(
                        url=url,
                        status_code=response.status,
                        headers=dict(response.headers),
                        content=content,
                        html=str(soup),
                        cookies=dict(response.cookies) if response.cookies else {},
                        response_time=time.time() - start_time
                    )
                    
                    self.stats['successful_requests'] += 1
                    self.logger.debug(f"异步爬取成功: {url}")
                    
                    # 异步延时
                    await asyncio.sleep(self.get_random_delay())
                    
                    return result
                    
            except Exception as e:
                self.stats['failed_requests'] += 1
                self.logger.error(f"异步爬取失败 {url}: {str(e)}")
                
                return CrawlResult(
                    url=url,
                    status_code=0,
                    headers={},
                    content="",
                    html="",
                    cookies={},
                    response_time=time.time() - start_time,
                    error=str(e)
                )
    
    async def crawl_multiple(self, urls: List[str], **kwargs) -> List[CrawlResult]:
        """异步批量爬取URL"""
        async with aiohttp.ClientSession() as session:
            tasks = [
                self.crawl(url, session, **kwargs) 
                for url in urls if self.is_running
            ]
            results = await asyncio.gather(*tasks, return_exceptions=True)
            
            # 处理异常结果
            processed_results = []
            for i, result in enumerate(results):
                if isinstance(result, Exception):
                    processed_results.append(CrawlResult(
                        url=urls[i],
                        status_code=0,
                        headers={},
                        content="",
                        html="",
                        cookies={},
                        response_time=0,
                        error=str(result)
                    ))
                else:
                    processed_results.append(result)
                    
            return processed_results


class BrowserCrawler(BaseCrawler):
    """浏览器爬虫 - 用于动态内容和JavaScript渲染"""
    
    def __init__(self, config_path: str = None, headless: bool = True):
        super().__init__(config_path)
        self.headless = headless
        self.driver = None
        self._setup_driver()
        
    def _setup_driver(self):
        """设置浏览器驱动"""
        try:
            options = Options()
            
            if self.headless:
                options.add_argument('--headless')
                
            # 反检测配置
            options.add_argument('--no-sandbox')
            options.add_argument('--disable-dev-shm-usage')
            options.add_argument('--disable-blink-features=AutomationControlled')
            options.add_experimental_option("excludeSwitches", ["enable-automation"])
            options.add_experimental_option('useAutomationExtension', False)
            
            # 设置用户代理
            user_agent = self.anti_detection.get_user_agent()
            options.add_argument(f'--user-agent={user_agent}')
            
            self.driver = webdriver.Chrome(options=options)
            self.driver.execute_script(
                "Object.defineProperty(navigator, 'webdriver', {get: () => undefined})"
            )
            
            self.logger.info("浏览器驱动初始化成功")
            
        except Exception as e:
            self.logger.error(f"浏览器驱动初始化失败: {str(e)}")
            raise
    
    def crawl(self, url: str, wait_element: str = None, wait_time: int = 10) -> CrawlResult:
        """爬取动态页面"""
        start_time = time.time()
        self.stats['total_requests'] += 1
        
        try:
            # 访问页面
            self.driver.get(url)
            
            # 等待特定元素加载
            if wait_element:
                WebDriverWait(self.driver, wait_time).until(
                    EC.presence_of_element_located((By.CSS_SELECTOR, wait_element))
                )
            else:
                # 默认等待页面加载完成
                WebDriverWait(self.driver, wait_time).until(
                    EC.presence_of_element_located((By.TAG_NAME, "body"))
                )
            
            # 获取页面内容
            content = self.driver.page_source
            soup = BeautifulSoup(content, 'html.parser')
            
            # 获取cookies
            cookies = {cookie['name']: cookie['value'] 
                      for cookie in self.driver.get_cookies()}
            
            result = CrawlResult(
                url=url,
                status_code=200,  # Selenium不直接提供状态码
                headers={},
                content=content,
                html=str(soup),
                cookies=cookies,
                response_time=time.time() - start_time
            )
            
            self.stats['successful_requests'] += 1
            self.logger.debug(f"浏览器爬取成功: {url}")
            
            # 随机延时
            time.sleep(self.get_random_delay())
            
            return result
            
        except Exception as e:
            self.stats['failed_requests'] += 1
            self.logger.error(f"浏览器爬取失败 {url}: {str(e)}")
            
            return CrawlResult(
                url=url,
                status_code=0,
                headers={},
                content="",
                html="",
                cookies={},
                response_time=time.time() - start_time,
                error=str(e)
            )
    
    def execute_script(self, script: str):
        """执行JavaScript脚本"""
        try:
            return self.driver.execute_script(script)
        except Exception as e:
            self.logger.error(f"JavaScript执行失败: {str(e)}")
            return None
    
    def find_elements(self, selector: str):
        """查找页面元素"""
        try:
            return self.driver.find_elements(By.CSS_SELECTOR, selector)
        except Exception as e:
            self.logger.error(f"元素查找失败: {str(e)}")
            return []
    
    def close(self):
        """关闭浏览器"""
        if self.driver:
            self.driver.quit()
            self.logger.info("浏览器驱动已关闭")


class CrawlerFactory:
    """爬虫工厂类 - 统一创建不同类型的爬虫"""
    
    @staticmethod
    def create_crawler(crawler_type: str, config_path: str = None, **kwargs):
        """创建爬虫实例"""
        if crawler_type.lower() == 'http':
            return HttpCrawler(config_path)
        elif crawler_type.lower() == 'async':
            return AsyncHttpCrawler(config_path)
        elif crawler_type.lower() == 'browser':
            return BrowserCrawler(config_path, **kwargs)
        else:
            raise ValueError(f"不支持的爬虫类型: {crawler_type}")


# 使用示例
if __name__ == "__main__":
    # HTTP爬虫示例
    http_crawler = CrawlerFactory.create_crawler('http')
    http_crawler.start()
    
    result = http_crawler.crawl('https://httpbin.org/json')
    print(f"状态码: {result.status_code}")
    print(f"响应时间: {result.response_time:.2f}秒")
    
    http_crawler.stop()
    
    # 异步爬虫示例
    async def async_example():
        async_crawler = CrawlerFactory.create_crawler('async')
        async_crawler.start()
        
        urls = [
            'https://httpbin.org/json',
            'https://httpbin.org/user-agent',
            'https://httpbin.org/headers'
        ]
        
        results = await async_crawler.crawl_multiple(urls)
        for result in results:
            print(f"URL: {result.url}, 状态码: {result.status_code}")
        
        async_crawler.stop()
    
    # 运行异步示例
    # asyncio.run(async_example())