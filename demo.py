"""
快速启动脚本 - 演示爬虫系统的主要功能
"""

import sys
from pathlib import Path
import json

# 添加项目路径
sys.path.insert(0, str(Path(__file__).parent))

from main import PenetrationCrawler
from utils.logger import setup_logger


def demo_single_url():
    """演示单URL爬取"""
    print("\n" + "="*60)
    print("🕷️  演示1: 单URL爬取")
    print("="*60)
    
    crawler = PenetrationCrawler()
    
    # 测试URL
    test_url = "https://httpbin.org/html"
    
    print(f"正在爬取: {test_url}")
    
    result = crawler.crawl_single_url(
        url=test_url,
        crawler_type='http',
        attempt_vip_bypass=True,
        save_data=True
    )
    
    if result['success']:
        content = result['extracted_content']
        print(f"✅ 爬取成功!")
        print(f"📄 标题: {content.title}")
        print(f"📝 内容长度: {len(content.content)} 字符")
        print(f"🔒 VIP内容: {'是' if content.is_vip else '否'}")
        print(f"🎯 置信度: {content.confidence_score:.2f}")
        
        if content.vip_indicators:
            print(f"🔍 VIP指示器: {', '.join(content.vip_indicators)}")
    else:
        print(f"❌ 爬取失败: {result.get('error', '未知错误')}")
    
    crawler.cleanup()


def demo_batch_crawl():
    """演示批量爬取"""
    print("\n" + "="*60)
    print("🚀 演示2: 批量URL爬取")
    print("="*60)
    
    crawler = PenetrationCrawler()
    
    # 测试URL列表
    test_urls = [
        "https://httpbin.org/json",
        "https://httpbin.org/html",
        "https://httpbin.org/user-agent",
        "https://httpbin.org/headers"
    ]
    
    print(f"正在批量爬取 {len(test_urls)} 个URL...")
    
    results = crawler.crawl_multiple_urls(
        urls=test_urls,
        crawler_type='async',  # 使用异步爬虫提高效率
        max_workers=4
    )
    
    success_count = len([r for r in results if r['success']])
    print(f"✅ 批量爬取完成: {success_count}/{len(test_urls)} 成功")
    
    for i, result in enumerate(results, 1):
        status = "✅" if result['success'] else "❌"
        print(f"  {i}. {status} {result['url']}")
    
    crawler.cleanup()


def demo_domain_scan():
    """演示域名扫描"""
    print("\n" + "="*60)
    print("🎯 演示3: 域名扫描")
    print("="*60)
    
    crawler = PenetrationCrawler()
    
    target_domain = "httpbin.org"
    print(f"正在扫描目标域名: {target_domain}")
    
    # 自定义扫描路径
    scan_paths = [
        '/',
        '/json',
        '/html',
        '/headers',
        '/user-agent',
        '/ip',
        '/admin',  # 可能不存在
        '/login',  # 可能不存在
    ]
    
    scan_result = crawler.scan_target_domain(
        domain=target_domain,
        paths=scan_paths,
        attempt_auth_bypass=False,
        attempt_vip_bypass=True
    )
    
    print(f"🎯 扫描结果:")
    print(f"  📊 总URL数: {scan_result['total_urls']}")
    print(f"  ✅ 成功爬取: {scan_result['successful_crawls']}")
    print(f"  🔒 VIP内容: {scan_result['vip_content_found']}")
    print(f"  🔑 认证绕过: {scan_result['auth_bypassed']}")
    
    # 显示分析结果
    analysis = scan_result['analysis']
    if analysis['admin_panels']:
        print(f"  🛡️  管理面板: {len(analysis['admin_panels'])}")
    if analysis['api_endpoints']:
        print(f"  🔌 API端点: {len(analysis['api_endpoints'])}")
    if analysis['vip_content_urls']:
        print(f"  💎 VIP内容URL: {len(analysis['vip_content_urls'])}")
    
    crawler.cleanup()


def demo_vip_detection():
    """演示VIP内容检测"""
    print("\n" + "="*60)
    print("💎 演示4: VIP内容检测")
    print("="*60)
    
    from modules.content_extractor import ContentExtractor
    
    extractor = ContentExtractor()
    
    # 模拟包含VIP内容的HTML
    vip_html = """
    <html>
    <head>
        <title>专享文章 - VIP会员专用</title>
    </head>
    <body>
        <h1>这是一篇VIP专享文章</h1>
        <div class="content">
            <p>普通内容可以查看...</p>
        </div>
        <div class="vip-content premium-section">
            <div class="paywall">
                <h3>🔒 VIP专享内容</h3>
                <p>此内容需要VIP会员权限才能查看</p>
                <button class="subscribe-btn">升级为VIP会员 - ¥99/月</button>
            </div>
        </div>
        <div class="member-only">
            <p>会员专享的详细分析...</p>
        </div>
    </body>
    </html>
    """
    
    print("正在分析包含VIP内容的页面...")
    
    content = extractor.extract_content(vip_html, "https://example.com/vip-article")
    
    print(f"📄 页面标题: {content.title}")
    print(f"🔒 检测为VIP内容: {'是' if content.is_vip else '否'}")
    print(f"🎯 置信度: {content.confidence_score:.2f}")
    print(f"🔍 VIP指示器:")
    
    for indicator in content.vip_indicators:
        print(f"  - {indicator}")
    
    # 分析内容质量
    from modules.content_extractor import ContentAnalyzer
    analyzer = ContentAnalyzer()
    quality = analyzer.analyze_content_quality(content)
    
    print(f"📊 内容质量分析:")
    print(f"  - 内容长度: {quality['content_length']} 字符")
    print(f"  - 单词数: {quality['word_count']}")
    print(f"  - 完整性评分: {quality['completeness_score']:.2f}")


def demo_anti_detection():
    """演示反检测功能"""
    print("\n" + "="*60)
    print("🛡️  演示5: 反检测功能")
    print("="*60)
    
    from modules.anti_detection import AntiDetectionManager
    from utils.config_loader import ConfigLoader
    
    config = ConfigLoader()
    anti_detection = AntiDetectionManager(config)
    
    print("🔄 User-Agent轮换演示:")
    for i in range(3):
        ua = anti_detection.get_user_agent()
        print(f"  {i+1}. {ua[:50]}...")
    
    print("\n🌐 请求头生成演示:")
    headers = anti_detection.get_headers()
    for key, value in headers.items():
        if len(value) > 50:
            value = value[:50] + "..."
        print(f"  {key}: {value}")
    
    print("\n⏱️  人类行为模拟演示:")
    import time
    start_time = time.time()
    anti_detection.simulate_human_behavior()
    elapsed = time.time() - start_time
    print(f"  延时时间: {elapsed:.3f}秒")
    
    print("\n📦 绕过检测配置:")
    config = anti_detection.get_detection_bypass_config()
    print(f"  - 超时设置: {config['timeout']}秒")
    print(f"  - 允许重定向: {config['allow_redirects']}")
    print(f"  - 代理配置: {'已配置' if config['proxies'] else '未配置'}")


def demo_data_export():
    """演示数据导出功能"""
    print("\n" + "="*60)
    print("📤 演示6: 数据导出功能")
    print("="*60)
    
    crawler = PenetrationCrawler()
    
    # 先爬取一些数据
    test_urls = [
        "https://httpbin.org/json",
        "https://httpbin.org/html"
    ]
    
    print("正在爬取测试数据...")
    results = crawler.crawl_multiple_urls(test_urls, crawler_type='http')
    success_count = len([r for r in results if r['success']])
    print(f"✅ 爬取完成: {success_count} 条数据")
    
    # 导出为JSON
    print("\n📄 导出为JSON格式...")
    export_success = crawler.export_results('json', 'demo_export.json')
    if export_success:
        print("✅ JSON导出成功: demo_export.json")
        
        # 显示导出文件的基本信息
        try:
            with open('demo_export.json', 'r', encoding='utf-8') as f:
                data = json.load(f)
                print(f"  📊 导出记录数: {len(data)}")
        except:
            pass
    
    # 获取存储统计信息
    storage_info = crawler.data_manager.get_storage_info()
    print(f"\n📊 存储统计:")
    print(f"  - 存储类型: {storage_info['storage_type']}")
    print(f"  - 缓存大小: {storage_info['cache_size']}")
    print(f"  - 总URL数: {storage_info['total_urls']}")
    
    crawler.cleanup()


def main():
    """主演示函数"""
    print("🕷️  渗透测试爬虫系统演示")
    print("=" * 60)
    print("本演示将展示爬虫系统的主要功能模块")
    print()
    
    try:
        # 运行各个演示
        demo_single_url()
        demo_batch_crawl()
        demo_domain_scan()
        demo_vip_detection()
        demo_anti_detection()
        demo_data_export()
        
        print("\n" + "="*60)
        print("🎉 所有演示完成!")
        print("="*60)
        
        print("\n📖 下一步:")
        print("1. 查看配置文件: config/config.yaml")
        print("2. 运行测试套件: python tests/test_all.py")
        print("3. 使用命令行工具: python main.py --help")
        print("4. 查看导出的数据: demo_export.json")
        
        print("\n⚠️  重要提醒:")
        print("- 本工具仅用于授权的渗透测试")
        print("- 请遵守相关法律法规")
        print("- 不要用于恶意攻击")
        
    except KeyboardInterrupt:
        print("\n\n⚠️  演示被用户中断")
    except Exception as e:
        print(f"\n\n❌ 演示过程中发生错误: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()