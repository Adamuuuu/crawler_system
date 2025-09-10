"""
渗透测试爬虫系统主程序
集成所有模块，提供统一的爬虫接口
"""

import asyncio
import argparse
import sys
from pathlib import Path
from typing import Dict, List, Optional
import time

# 添加项目根目录到Python路径
sys.path.insert(0, str(Path(__file__).parent))

from utils.config_loader import ConfigLoader
from utils.logger import setup_logger, LoggerManager
from core.crawler_engine import CrawlerFactory, CrawlResult
from modules.anti_detection import AntiDetectionManager
from modules.session_manager import SessionManager, AuthenticationBypass
from modules.content_extractor import ContentExtractor, VipContentBypass
from modules.data_storage import DataManager


class PenetrationCrawler:
    """渗透测试爬虫主类"""
    
    def __init__(self, config_path: str = None):
        """初始化爬虫系统"""
        self.config = ConfigLoader(config_path)
        self.logger = setup_logger("PenetrationCrawler", 
                                  level=self.config.get('logging.level', 'INFO'))
        
        # 初始化各个模块
        self.anti_detection = AntiDetectionManager(self.config)
        self.session_manager = SessionManager(self.config)
        self.auth_bypass = AuthenticationBypass(self.session_manager)
        self.content_extractor = ContentExtractor(self.config)
        self.vip_bypass = VipContentBypass(self.session_manager, self.content_extractor)
        self.data_manager = DataManager(self.config)
        
        # 爬虫统计信息
        self.stats = {
            'urls_crawled': 0,
            'vip_content_found': 0,
            'auth_bypassed': 0,
            'successful_extractions': 0,
            'failed_extractions': 0,
            'start_time': None,
            'end_time': None
        }
        
        self.logger.info("渗透测试爬虫系统初始化完成")
    
    def crawl_single_url(self, 
                        url: str, 
                        crawler_type: str = 'http',
                        attempt_auth_bypass: bool = False,
                        attempt_vip_bypass: bool = False,
                        save_data: bool = True) -> Dict:
        """爬取单个URL"""
        
        self.logger.info(f"开始爬取: {url}")
        result = {
            'url': url,
            'success': False,
            'extracted_content': None,
            'vip_bypassed': False,
            'auth_bypassed': False,
            'error': None
        }
        
        try:
            # 检查是否已经爬取过
            if self.data_manager.storage.exists(url):
                self.logger.info(f"URL已存在于存储中: {url}")
                result['extracted_content'] = self.data_manager.load_content(url)
                result['success'] = True
                return result
            
            # 创建爬虫
            crawler = CrawlerFactory.create_crawler(crawler_type, self.config.config_path)
            crawler.start()
            
            # 尝试认证绕过
            if attempt_auth_bypass:
                auth_result = self._attempt_authentication(url)
                if auth_result['success']:
                    result['auth_bypassed'] = True
                    self.stats['auth_bypassed'] += 1
            
            # 执行爬取
            crawl_result = crawler.crawl(url)
            
            if crawl_result.status_code == 200:
                # 提取内容
                extracted_content = self.content_extractor.extract_content(
                    crawl_result.html, url
                )
                
                # 尝试VIP内容绕过
                if attempt_vip_bypass and extracted_content.is_vip:
                    self.logger.info(f"检测到VIP内容，尝试绕过: {url}")
                    bypassed_content = self.vip_bypass.bypass_paywall(url)
                    if bypassed_content and bypassed_content.content:
                        extracted_content = bypassed_content
                        result['vip_bypassed'] = True
                
                # 保存数据
                if save_data and extracted_content:
                    save_success = self.data_manager.save_content(extracted_content)
                    if save_success:
                        self.logger.info(f"数据已保存: {url}")
                
                result['extracted_content'] = extracted_content
                result['success'] = True
                self.stats['successful_extractions'] += 1
                
                if extracted_content.is_vip:
                    self.stats['vip_content_found'] += 1
                
            else:
                result['error'] = f"HTTP错误: {crawl_result.status_code}"
                self.stats['failed_extractions'] += 1
            
            crawler.stop()
            self.stats['urls_crawled'] += 1
            
        except Exception as e:
            self.logger.error(f"爬取失败 {url}: {str(e)}")
            result['error'] = str(e)
            self.stats['failed_extractions'] += 1
        
        return result
    
    def crawl_multiple_urls(self, 
                           urls: List[str],
                           crawler_type: str = 'async',
                           attempt_auth_bypass: bool = False,
                           attempt_vip_bypass: bool = False,
                           max_workers: int = 10) -> List[Dict]:
        """批量爬取URL"""
        
        self.logger.info(f"开始批量爬取 {len(urls)} 个URL")
        self.stats['start_time'] = time.time()
        
        if crawler_type == 'async':
            return asyncio.run(self._crawl_async(
                urls, attempt_auth_bypass, attempt_vip_bypass, max_workers
            ))
        else:
            return self._crawl_sync(
                urls, crawler_type, attempt_auth_bypass, attempt_vip_bypass
            )
    
    async def _crawl_async(self, 
                          urls: List[str],
                          attempt_auth_bypass: bool,
                          attempt_vip_bypass: bool,
                          max_workers: int) -> List[Dict]:
        """异步批量爬取"""
        from concurrent.futures import ThreadPoolExecutor
        
        def crawl_single_wrapper(url):
            return self.crawl_single_url(
                url, 'http', attempt_auth_bypass, attempt_vip_bypass
            )
        
        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            tasks = [
                asyncio.get_event_loop().run_in_executor(executor, crawl_single_wrapper, url)
                for url in urls
            ]
            results = await asyncio.gather(*tasks, return_exceptions=True)
        
        # 处理异常结果
        processed_results = []
        for i, result in enumerate(results):
            if isinstance(result, Exception):
                processed_results.append({
                    'url': urls[i],
                    'success': False,
                    'error': str(result),
                    'extracted_content': None
                })
            else:
                processed_results.append(result)
        
        self.stats['end_time'] = time.time()
        self._print_final_stats()
        
        return processed_results
    
    def _crawl_sync(self, 
                   urls: List[str],
                   crawler_type: str,
                   attempt_auth_bypass: bool,
                   attempt_vip_bypass: bool) -> List[Dict]:
        """同步批量爬取"""
        results = []
        
        for url in urls:
            result = self.crawl_single_url(
                url, crawler_type, attempt_auth_bypass, attempt_vip_bypass
            )
            results.append(result)
        
        self.stats['end_time'] = time.time()
        self._print_final_stats()
        
        return results
    
    def _attempt_authentication(self, url: str) -> Dict:
        """尝试认证绕过"""
        try:
            # 这里需要根据具体网站实现认证逻辑
            # 示例：尝试通用登录
            login_result = self.auth_bypass.attempt_login(
                url=url,
                username="admin",  # 需要从配置或用户输入获取
                password="admin",  # 需要从配置或用户输入获取
            )
            return login_result
        except Exception as e:
            self.logger.error(f"认证绕过失败: {e}")
            return {'success': False, 'error': str(e)}
    
    def scan_target_domain(self, 
                          domain: str,
                          paths: List[str] = None,
                          attempt_auth_bypass: bool = True,
                          attempt_vip_bypass: bool = True) -> Dict:
        """扫描目标域名"""
        
        self.logger.info(f"开始扫描目标域名: {domain}")
        
        # 默认扫描路径
        if not paths:
            paths = [
                '/',
                '/admin',
                '/login',
                '/dashboard',
                '/api',
                '/vip',
                '/premium',
                '/member',
                '/user',
                '/content',
                '/articles'
            ]
        
        # 构建URL列表
        urls = []
        for path in paths:
            if not path.startswith('/'):
                path = '/' + path
            url = f"https://{domain}{path}"
            urls.append(url)
        
        # 批量爬取
        results = self.crawl_multiple_urls(
            urls, 
            crawler_type='async',
            attempt_auth_bypass=attempt_auth_bypass,
            attempt_vip_bypass=attempt_vip_bypass
        )
        
        # 分析结果
        analysis = self._analyze_scan_results(results)
        
        return {
            'domain': domain,
            'total_urls': len(urls),
            'successful_crawls': len([r for r in results if r['success']]),
            'vip_content_found': len([r for r in results if r.get('extracted_content', {}).get('is_vip', False)]),
            'auth_bypassed': len([r for r in results if r.get('auth_bypassed', False)]),
            'analysis': analysis,
            'results': results
        }
    
    def _analyze_scan_results(self, results: List[Dict]) -> Dict:
        """分析扫描结果"""
        analysis = {
            'interesting_endpoints': [],
            'potential_vulnerabilities': [],
            'vip_content_urls': [],
            'admin_panels': [],
            'api_endpoints': []
        }
        
        for result in results:
            if not result['success']:
                continue
            
            url = result['url']
            content = result.get('extracted_content')
            
            if not content:
                continue
            
            # 检查有趣的端点
            if any(keyword in url.lower() for keyword in ['admin', 'dashboard', 'panel']):
                analysis['admin_panels'].append(url)
            
            if '/api' in url.lower():
                analysis['api_endpoints'].append(url)
            
            # 检查VIP内容
            if content.is_vip:
                analysis['vip_content_urls'].append(url)
            
            # 检查潜在漏洞指示
            vulnerability_indicators = [
                'error', 'exception', 'debug', 'test', 'dev', 'staging'
            ]
            
            content_lower = content.content.lower()
            for indicator in vulnerability_indicators:
                if indicator in content_lower:
                    analysis['potential_vulnerabilities'].append({
                        'url': url,
                        'indicator': indicator,
                        'confidence': 'low'
                    })
                    break
        
        return analysis
    
    def _print_final_stats(self):
        """打印最终统计信息"""
        if self.stats['start_time'] and self.stats['end_time']:
            duration = self.stats['end_time'] - self.stats['start_time']
        else:
            duration = 0
        
        self.logger.info("="*50)
        self.logger.info("爬取任务完成统计:")
        self.logger.info(f"总耗时: {duration:.2f}秒")
        self.logger.info(f"爬取URL数: {self.stats['urls_crawled']}")
        self.logger.info(f"成功提取: {self.stats['successful_extractions']}")
        self.logger.info(f"失败提取: {self.stats['failed_extractions']}")
        self.logger.info(f"VIP内容发现: {self.stats['vip_content_found']}")
        self.logger.info(f"认证绕过成功: {self.stats['auth_bypassed']}")
        
        if self.stats['urls_crawled'] > 0:
            success_rate = (self.stats['successful_extractions'] / 
                          self.stats['urls_crawled']) * 100
            self.logger.info(f"成功率: {success_rate:.2f}%")
        
        self.logger.info("="*50)
    
    def export_results(self, format: str = 'json', filename: str = None):
        """导出爬取结果"""
        return self.data_manager.export_data(format, filename)
    
    def get_system_status(self) -> Dict:
        """获取系统状态"""
        return {
            'stats': self.stats,
            'storage_info': self.data_manager.get_storage_info(),
            'config_info': {
                'crawler_name': self.config.get('crawler.name'),
                'max_workers': self.config.get('crawler.max_workers'),
                'timeout': self.config.get('crawler.timeout')
            }
        }
    
    def cleanup(self):
        """清理资源"""
        self.session_manager.close_all_sessions()
        self.data_manager.clear_cache()
        self.logger.info("系统资源已清理")


def main():
    """主函数 - 命令行接口"""
    parser = argparse.ArgumentParser(description='渗透测试爬虫系统')
    parser.add_argument('--config', type=str, help='配置文件路径')
    parser.add_argument('--url', type=str, help='要爬取的单个URL')
    parser.add_argument('--urls-file', type=str, help='包含URL列表的文件')
    parser.add_argument('--domain', type=str, help='要扫描的域名')
    parser.add_argument('--crawler-type', choices=['http', 'async', 'browser'], 
                       default='async', help='爬虫类型')
    parser.add_argument('--auth-bypass', action='store_true', help='尝试认证绕过')
    parser.add_argument('--vip-bypass', action='store_true', help='尝试VIP内容绕过')
    parser.add_argument('--export', type=str, choices=['json', 'csv', 'excel'], 
                       help='导出格式')
    parser.add_argument('--output', type=str, help='输出文件名')
    parser.add_argument('--max-workers', type=int, default=10, help='最大并发数')
    
    args = parser.parse_args()
    
    # 创建爬虫实例
    crawler = PenetrationCrawler(args.config)
    
    try:
        if args.url:
            # 单URL爬取
            result = crawler.crawl_single_url(
                args.url,
                args.crawler_type,
                args.auth_bypass,
                args.vip_bypass
            )
            print(f"爬取结果: {result['success']}")
            if result['extracted_content']:
                print(f"标题: {result['extracted_content'].title}")
                print(f"VIP内容: {result['extracted_content'].is_vip}")
        
        elif args.urls_file:
            # 批量URL爬取
            with open(args.urls_file, 'r', encoding='utf-8') as f:
                urls = [line.strip() for line in f if line.strip()]
            
            results = crawler.crawl_multiple_urls(
                urls,
                args.crawler_type,
                args.auth_bypass,
                args.vip_bypass,
                args.max_workers
            )
            
            success_count = len([r for r in results if r['success']])
            print(f"批量爬取完成: {success_count}/{len(urls)}")
        
        elif args.domain:
            # 域名扫描
            scan_result = crawler.scan_target_domain(
                args.domain,
                attempt_auth_bypass=args.auth_bypass,
                attempt_vip_bypass=args.vip_bypass
            )
            
            print(f"域名扫描完成: {args.domain}")
            print(f"成功爬取: {scan_result['successful_crawls']}/{scan_result['total_urls']}")
            print(f"VIP内容发现: {scan_result['vip_content_found']}")
            print(f"管理员面板: {len(scan_result['analysis']['admin_panels'])}")
        
        else:
            parser.print_help()
            return
        
        # 导出结果
        if args.export:
            success = crawler.export_results(args.export, args.output)
            if success:
                print(f"结果已导出: {args.output or 'default filename'}")
    
    finally:
        crawler.cleanup()


if __name__ == "__main__":
    main()