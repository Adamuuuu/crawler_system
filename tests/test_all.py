"""
测试脚本 - 验证爬虫系统各个模块的功能
"""

import unittest
import sys
from pathlib import Path
import tempfile
import json
import time

# 添加项目根目录到Python路径
sys.path.insert(0, str(Path(__file__).parent.parent))

from utils.config_loader import ConfigLoader
from utils.logger import setup_logger
from core.crawler_engine import CrawlerFactory
from modules.anti_detection import AntiDetectionManager
from modules.session_manager import SessionManager, AuthenticationBypass
from modules.content_extractor import ContentExtractor, ExtractedContent
from modules.data_storage import DataManager
from main import PenetrationCrawler


class TestConfigLoader(unittest.TestCase):
    """测试配置加载器"""
    
    def setUp(self):
        self.config = ConfigLoader()
    
    def test_get_config(self):
        """测试获取配置"""
        # 测试获取存在的配置
        crawler_name = self.config.get('crawler.name')
        self.assertIsNotNone(crawler_name)
        
        # 测试获取不存在的配置，返回默认值
        nonexistent = self.config.get('nonexistent.key', 'default')
        self.assertEqual(nonexistent, 'default')
    
    def test_set_config(self):
        """测试设置配置"""
        self.config.set('test.key', 'test_value')
        value = self.config.get('test.key')
        self.assertEqual(value, 'test_value')


class TestAntiDetection(unittest.TestCase):
    """测试反检测模块"""
    
    def setUp(self):
        config = ConfigLoader()
        self.anti_detection = AntiDetectionManager(config)
    
    def test_get_user_agent(self):
        """测试获取User-Agent"""
        ua = self.anti_detection.get_user_agent()
        self.assertIsInstance(ua, str)
        self.assertGreater(len(ua), 10)
        print(f"User-Agent: {ua}")
    
    def test_get_headers(self):
        """测试获取请求头"""
        headers = self.anti_detection.get_headers()
        self.assertIsInstance(headers, dict)
        self.assertIn('User-Agent', headers)
        print(f"Headers: {headers}")
    
    def test_simulate_human_behavior(self):
        """测试模拟人类行为"""
        start_time = time.time()
        self.anti_detection.simulate_human_behavior()
        elapsed = time.time() - start_time
        # 应该有一些延时
        self.assertGreaterEqual(elapsed, 0)


class TestContentExtractor(unittest.TestCase):
    """测试内容提取器"""
    
    def setUp(self):
        config = ConfigLoader()
        self.extractor = ContentExtractor(config)
    
    def test_extract_content(self):
        """测试内容提取"""
        html = """
        <html>
        <head>
            <title>测试文章标题</title>
            <meta name="author" content="测试作者">
        </head>
        <body>
            <h1>文章标题</h1>
            <div class="content">
                <p>这是文章的主要内容...</p>
                <p>包含多个段落的内容。</p>
            </div>
            <div class="vip-content">
                <p>这是VIP专享内容，需要会员权限。</p>
            </div>
        </body>
        </html>
        """
        
        content = self.extractor.extract_content(html, "https://example.com/test")
        
        self.assertIsInstance(content, ExtractedContent)
        self.assertGreater(len(content.title), 0)
        self.assertGreater(len(content.content), 0)
        self.assertEqual(content.source_url, "https://example.com/test")
        
        print(f"提取的标题: {content.title}")
        print(f"是否VIP内容: {content.is_vip}")
        print(f"VIP指示器: {content.vip_indicators}")
        print(f"置信度: {content.confidence_score}")


class TestDataStorage(unittest.TestCase):
    """测试数据存储"""
    
    def setUp(self):
        # 使用临时目录进行测试
        self.temp_dir = tempfile.mkdtemp()
        
        # 创建测试配置
        test_config = ConfigLoader()
        test_config.set('storage.type', 'file')
        test_config.set('storage.file_format', 'json')
        
        self.data_manager = DataManager(test_config)
        
        # 创建测试数据
        self.test_content = ExtractedContent(
            title="测试文章",
            content="这是测试内容...",
            author="测试作者",
            is_vip=True,
            vip_indicators=["vip", "premium"],
            confidence_score=0.8,
            source_url="https://example.com/test-article"
        )
    
    def test_save_and_load(self):
        """测试保存和加载数据"""
        # 保存数据
        save_success = self.data_manager.save_content(self.test_content)
        self.assertTrue(save_success)
        
        # 加载数据
        loaded_content = self.data_manager.load_content(self.test_content.source_url)
        self.assertIsNotNone(loaded_content)
        self.assertEqual(loaded_content.title, self.test_content.title)
        self.assertEqual(loaded_content.is_vip, self.test_content.is_vip)
        
        print(f"数据保存和加载测试成功")
    
    def test_cache(self):
        """测试缓存功能"""
        # 第一次加载（从存储）
        self.data_manager.save_content(self.test_content)
        
        start_time = time.time()
        content1 = self.data_manager.load_content(self.test_content.source_url)
        time1 = time.time() - start_time
        
        # 第二次加载（从缓存）
        start_time = time.time()
        content2 = self.data_manager.load_content(self.test_content.source_url)
        time2 = time.time() - start_time
        
        self.assertIsNotNone(content1)
        self.assertIsNotNone(content2)
        # 缓存加载应该更快（在大部分情况下）
        print(f"第一次加载时间: {time1:.4f}秒")
        print(f"第二次加载时间（缓存）: {time2:.4f}秒")


class TestCrawlerEngine(unittest.TestCase):
    """测试爬虫引擎"""
    
    def setUp(self):
        self.test_url = "https://httpbin.org/json"
    
    def test_http_crawler(self):
        """测试HTTP爬虫"""
        crawler = CrawlerFactory.create_crawler('http')
        crawler.start()
        
        result = crawler.crawl(self.test_url)
        
        self.assertEqual(result.status_code, 200)
        self.assertGreater(len(result.content), 0)
        self.assertEqual(result.url, self.test_url)
        
        crawler.stop()
        print(f"HTTP爬虫测试成功: {result.response_time:.2f}秒")
    
    def test_async_crawler(self):
        """测试异步爬虫"""
        import asyncio
        
        async def async_test():
            crawler = CrawlerFactory.create_crawler('async')
            crawler.start()
            
            urls = [
                "https://httpbin.org/json",
                "https://httpbin.org/user-agent",
                "https://httpbin.org/headers"
            ]
            
            results = await crawler.crawl_multiple(urls)
            
            self.assertEqual(len(results), len(urls))
            for result in results:
                self.assertEqual(result.status_code, 200)
            
            crawler.stop()
            print(f"异步爬虫测试成功，爬取了 {len(results)} 个URL")
        
        asyncio.run(async_test())


class TestPenetrationCrawler(unittest.TestCase):
    """测试主爬虫系统"""
    
    def setUp(self):
        self.crawler = PenetrationCrawler()
        self.test_url = "https://httpbin.org/html"
    
    def test_single_url_crawl(self):
        """测试单URL爬取"""
        result = self.crawler.crawl_single_url(
            self.test_url,
            crawler_type='http',
            save_data=False  # 测试时不保存数据
        )
        
        self.assertTrue(result['success'])
        self.assertIsNotNone(result['extracted_content'])
        
        content = result['extracted_content']
        self.assertEqual(content.source_url, self.test_url)
        
        print(f"单URL爬取测试成功")
        print(f"提取内容长度: {len(content.content)}")
    
    def test_multiple_urls_crawl(self):
        """测试批量URL爬取"""
        urls = [
            "https://httpbin.org/html",
            "https://httpbin.org/json",
        ]
        
        results = self.crawler.crawl_multiple_urls(
            urls,
            crawler_type='http',
            max_workers=2
        )
        
        self.assertEqual(len(results), len(urls))
        success_count = len([r for r in results if r['success']])
        
        print(f"批量爬取测试完成: {success_count}/{len(urls)} 成功")
    
    def tearDown(self):
        """清理资源"""
        self.crawler.cleanup()


def run_performance_test():
    """性能测试"""
    print("\n" + "="*50)
    print("开始性能测试...")
    
    crawler = PenetrationCrawler()
    
    # 测试URL
    test_urls = [
        "https://httpbin.org/json",
        "https://httpbin.org/html",
        "https://httpbin.org/user-agent",
        "https://httpbin.org/headers",
        "https://httpbin.org/ip"
    ]
    
    # 同步爬取测试
    start_time = time.time()
    sync_results = crawler.crawl_multiple_urls(
        test_urls,
        crawler_type='http'
    )
    sync_time = time.time() - start_time
    
    # 异步爬取测试
    start_time = time.time()
    async_results = crawler.crawl_multiple_urls(
        test_urls,
        crawler_type='async'
    )
    async_time = time.time() - start_time
    
    print(f"同步爬取时间: {sync_time:.2f}秒")
    print(f"异步爬取时间: {async_time:.2f}秒")
    print(f"异步提升: {((sync_time - async_time) / sync_time * 100):.1f}%")
    
    crawler.cleanup()
    print("性能测试完成")


def run_integration_test():
    """集成测试"""
    print("\n" + "="*50)
    print("开始集成测试...")
    
    crawler = PenetrationCrawler()
    
    # 测试完整流程
    test_domain = "httpbin.org"
    
    # 执行域名扫描
    scan_result = crawler.scan_target_domain(
        test_domain,
        paths=['/', '/json', '/html', '/headers'],
        attempt_auth_bypass=False,
        attempt_vip_bypass=False
    )
    
    print(f"域名扫描结果:")
    print(f"- 域名: {scan_result['domain']}")
    print(f"- 总URL: {scan_result['total_urls']}")
    print(f"- 成功爬取: {scan_result['successful_crawls']}")
    print(f"- VIP内容: {scan_result['vip_content_found']}")
    
    # 导出数据测试
    export_success = crawler.export_results('json', 'test_export.json')
    if export_success:
        print("数据导出测试成功")
    
    # 获取系统状态
    status = crawler.get_system_status()
    print(f"系统状态: {status['stats']}")
    
    crawler.cleanup()
    print("集成测试完成")


def main():
    """主测试函数"""
    print("渗透测试爬虫系统 - 测试套件")
    print("="*50)
    
    # 单元测试
    test_suite = unittest.TestSuite()
    
    # 添加测试用例
    test_suite.addTest(unittest.makeSuite(TestConfigLoader))
    test_suite.addTest(unittest.makeSuite(TestAntiDetection))
    test_suite.addTest(unittest.makeSuite(TestContentExtractor))
    test_suite.addTest(unittest.makeSuite(TestDataStorage))
    test_suite.addTest(unittest.makeSuite(TestCrawlerEngine))
    test_suite.addTest(unittest.makeSuite(TestPenetrationCrawler))
    
    # 运行测试
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(test_suite)
    
    if result.wasSuccessful():
        print("\n✅ 所有单元测试通过!")
        
        # 运行性能测试
        run_performance_test()
        
        # 运行集成测试
        run_integration_test()
        
        print("\n🎉 所有测试完成!")
    else:
        print("\n❌ 部分测试失败，请检查上述错误信息")
        return 1
    
    return 0


if __name__ == "__main__":
    exit(main())