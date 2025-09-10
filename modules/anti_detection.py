"""
反反爬虫检测模块
提供各种反检测功能，包括User-Agent轮换、代理管理、请求头伪造等
"""

import random
import time
import json
import requests
from typing import Dict, List, Optional, Union
from urllib.parse import urlparse
import threading
from queue import Queue
import concurrent.futures

# 尝试导入第三方库
try:
    from fake_useragent import UserAgent
    FAKE_UA_AVAILABLE = True
except ImportError:
    FAKE_UA_AVAILABLE = False

try:
    import undetected_chromedriver as uc
    UNDETECTED_CHROME_AVAILABLE = True
except ImportError:
    UNDETECTED_CHROME_AVAILABLE = False


class UserAgentManager:
    """User-Agent 管理器"""
    
    def __init__(self):
        self.ua_pool = []
        self.current_index = 0
        self.lock = threading.Lock()
        self._init_user_agents()
    
    def _init_user_agents(self):
        """初始化User-Agent池"""
        # 内置的常用User-Agent
        builtin_uas = [
            # Chrome
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36",
            "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            
            # Firefox
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:120.0) Gecko/20100101 Firefox/120.0",
            "Mozilla/5.0 (Macintosh; Intel Mac OS X 10.15; rv:120.0) Gecko/20100101 Firefox/120.0",
            
            # Safari
            "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.1 Safari/605.1.15",
            
            # Edge
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36 Edg/120.0.0.0",
            
            # Mobile
            "Mozilla/5.0 (iPhone; CPU iPhone OS 17_1 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.1 Mobile/15E148 Safari/604.1",
            "Mozilla/5.0 (Linux; Android 13; SM-G998B) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Mobile Safari/537.36"
        ]
        
        self.ua_pool.extend(builtin_uas)
        
        # 如果安装了fake-useragent，添加更多User-Agent
        if FAKE_UA_AVAILABLE:
            try:
                ua = UserAgent()
                for _ in range(20):  # 添加20个随机UA
                    self.ua_pool.append(ua.random)
            except Exception:
                pass  # 如果fake-useragent获取失败，使用内置的
    
    def get_random_ua(self) -> str:
        """获取随机User-Agent"""
        with self.lock:
            return random.choice(self.ua_pool)
    
    def get_next_ua(self) -> str:
        """按顺序获取下一个User-Agent"""
        with self.lock:
            ua = self.ua_pool[self.current_index]
            self.current_index = (self.current_index + 1) % len(self.ua_pool)
            return ua
    
    def add_user_agent(self, ua: str):
        """添加自定义User-Agent"""
        with self.lock:
            if ua not in self.ua_pool:
                self.ua_pool.append(ua)


class ProxyManager:
    """代理管理器"""
    
    def __init__(self, config=None):
        self.proxy_pool = []
        self.working_proxies = []
        self.dead_proxies = []
        self.current_index = 0
        self.lock = threading.Lock()
        self.config = config or {}
        
        # 代理测试相关
        self.test_url = self.config.get('proxy.test_url', 'http://httpbin.org/ip')
        self.test_timeout = 10
        
    def add_proxy(self, proxy: Union[str, Dict]):
        """添加代理"""
        with self.lock:
            if isinstance(proxy, str):
                # 字符串格式：http://ip:port 或 ip:port
                proxy_dict = self._parse_proxy_string(proxy)
            else:
                proxy_dict = proxy
            
            if proxy_dict and proxy_dict not in self.proxy_pool:
                self.proxy_pool.append(proxy_dict)
    
    def _parse_proxy_string(self, proxy_str: str) -> Optional[Dict]:
        """解析代理字符串"""
        try:
            if '://' not in proxy_str:
                proxy_str = f'http://{proxy_str}'
            
            parsed = urlparse(proxy_str)
            return {
                'http': proxy_str,
                'https': proxy_str
            }
        except Exception:
            return None
    
    def load_proxies_from_file(self, file_path: str):
        """从文件加载代理列表"""
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                for line in f:
                    line = line.strip()
                    if line and not line.startswith('#'):
                        self.add_proxy(line)
        except Exception as e:
            print(f"加载代理文件失败: {e}")
    
    def load_proxies_from_api(self, api_url: str):
        """从API加载代理列表"""
        try:
            response = requests.get(api_url, timeout=30)
            response.raise_for_status()
            
            # 假设API返回JSON格式的代理列表
            proxies = response.json()
            if isinstance(proxies, list):
                for proxy in proxies:
                    self.add_proxy(proxy)
        except Exception as e:
            print(f"从API加载代理失败: {e}")
    
    def test_proxy(self, proxy: Dict) -> bool:
        """测试单个代理是否可用"""
        try:
            response = requests.get(
                self.test_url,
                proxies=proxy,
                timeout=self.test_timeout,
                headers={'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'}
            )
            return response.status_code == 200
        except Exception:
            return False
    
    def test_all_proxies(self, max_workers: int = 10):
        """并发测试所有代理"""
        if not self.proxy_pool:
            return
        
        with concurrent.futures.ThreadPoolExecutor(max_workers=max_workers) as executor:
            future_to_proxy = {
                executor.submit(self.test_proxy, proxy): proxy 
                for proxy in self.proxy_pool
            }
            
            for future in concurrent.futures.as_completed(future_to_proxy):
                proxy = future_to_proxy[future]
                try:
                    is_working = future.result()
                    with self.lock:
                        if is_working:
                            if proxy not in self.working_proxies:
                                self.working_proxies.append(proxy)
                        else:
                            if proxy not in self.dead_proxies:
                                self.dead_proxies.append(proxy)
                except Exception:
                    with self.lock:
                        if proxy not in self.dead_proxies:
                            self.dead_proxies.append(proxy)
        
        print(f"代理测试完成: 可用 {len(self.working_proxies)}, 不可用 {len(self.dead_proxies)}")
    
    def get_random_proxy(self) -> Optional[Dict]:
        """获取随机代理"""
        with self.lock:
            if not self.working_proxies:
                return None
            return random.choice(self.working_proxies)
    
    def get_next_proxy(self) -> Optional[Dict]:
        """按顺序获取下一个代理"""
        with self.lock:
            if not self.working_proxies:
                return None
            
            proxy = self.working_proxies[self.current_index]
            self.current_index = (self.current_index + 1) % len(self.working_proxies)
            return proxy
    
    def mark_proxy_dead(self, proxy: Dict):
        """标记代理为失效"""
        with self.lock:
            if proxy in self.working_proxies:
                self.working_proxies.remove(proxy)
                if proxy not in self.dead_proxies:
                    self.dead_proxies.append(proxy)


class HeadersManager:
    """请求头管理器"""
    
    def __init__(self):
        self.base_headers = {
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
            'Accept-Language': 'zh-CN,zh;q=0.9,en;q=0.8',
            'Accept-Encoding': 'gzip, deflate, br',
            'DNT': '1',
            'Connection': 'keep-alive',
            'Upgrade-Insecure-Requests': '1',
        }
        
        self.browser_headers = {
            'chrome': {
                'sec-ch-ua': '"Not_A Brand";v="8", "Chromium";v="120", "Google Chrome";v="120"',
                'sec-ch-ua-mobile': '?0',
                'sec-ch-ua-platform': '"Windows"',
                'Sec-Fetch-Dest': 'document',
                'Sec-Fetch-Mode': 'navigate',
                'Sec-Fetch-Site': 'none',
                'Sec-Fetch-User': '?1'
            },
            'firefox': {
                'Sec-Fetch-Dest': 'document',
                'Sec-Fetch-Mode': 'navigate',
                'Sec-Fetch-Site': 'none',
                'Sec-Fetch-User': '?1'
            }
        }
    
    def get_headers(self, browser: str = 'chrome', user_agent: str = None) -> Dict:
        """获取请求头"""
        headers = self.base_headers.copy()
        
        # 添加浏览器特定头部
        if browser in self.browser_headers:
            headers.update(self.browser_headers[browser])
        
        # 设置User-Agent
        if user_agent:
            headers['User-Agent'] = user_agent
        
        # 随机化一些头部
        headers.update(self._get_random_headers())
        
        return headers
    
    def _get_random_headers(self) -> Dict:
        """获取随机化的头部"""
        random_headers = {}
        
        # 随机Accept-Language
        languages = [
            'zh-CN,zh;q=0.9,en;q=0.8',
            'en-US,en;q=0.9',
            'zh-CN,zh;q=0.8,zh-TW;q=0.7,zh-HK;q=0.5,en-US;q=0.3,en;q=0.2'
        ]
        random_headers['Accept-Language'] = random.choice(languages)
        
        # 随机Cache-Control
        if random.random() < 0.5:
            cache_controls = ['no-cache', 'max-age=0', 'no-store']
            random_headers['Cache-Control'] = random.choice(cache_controls)
        
        return random_headers


class AntiDetectionManager:
    """反检测管理器 - 统一管理所有反检测功能"""
    
    def __init__(self, config=None):
        self.config = config or {}
        
        # 初始化各个管理器
        self.ua_manager = UserAgentManager()
        self.proxy_manager = ProxyManager(config)
        self.headers_manager = HeadersManager()
        
        # 配置选项
        self.rotate_user_agents = self.config.get('anti_detection.rotate_user_agents', True)
        self.use_proxy = self.config.get('anti_detection.use_proxy', False)
        self.random_headers = self.config.get('anti_detection.random_headers', True)
        self.simulate_human = self.config.get('anti_detection.simulate_human', True)
        
        # 人类行为模拟参数
        self.min_delay = 1
        self.max_delay = 3
        self.request_count = 0
        self.last_request_time = 0
        
        # 初始化代理（如果启用）
        if self.use_proxy:
            self._init_proxies()
    
    def _init_proxies(self):
        """初始化代理"""
        # 这里可以添加代理来源
        # 例如：从文件、API或配置中加载代理
        proxy_sources = self.config.get('proxy.sources', [])
        for source in proxy_sources:
            if source.get('type') == 'file':
                self.proxy_manager.load_proxies_from_file(source['path'])
            elif source.get('type') == 'api':
                self.proxy_manager.load_proxies_from_api(source['url'])
        
        # 测试代理可用性
        if self.proxy_manager.proxy_pool:
            self.proxy_manager.test_all_proxies()
    
    def get_user_agent(self) -> str:
        """获取User-Agent"""
        if self.rotate_user_agents:
            return self.ua_manager.get_random_ua()
        else:
            return self.ua_manager.ua_pool[0]  # 返回第一个
    
    def get_proxy(self) -> Optional[Dict]:
        """获取代理"""
        if self.use_proxy:
            return self.proxy_manager.get_random_proxy()
        return None
    
    def get_headers(self, user_agent: str = None) -> Dict:
        """获取完整的请求头"""
        if not user_agent:
            user_agent = self.get_user_agent()
        
        if self.random_headers:
            return self.headers_manager.get_headers(user_agent=user_agent)
        else:
            return {
                'User-Agent': user_agent,
                'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8'
            }
    
    def simulate_human_behavior(self):
        """模拟人类行为"""
        if not self.simulate_human:
            return
        
        self.request_count += 1
        current_time = time.time()
        
        # 控制请求频率
        if self.last_request_time > 0:
            elapsed = current_time - self.last_request_time
            min_interval = 1.0 / self.config.get('security.max_requests_per_second', 5)
            
            if elapsed < min_interval:
                sleep_time = min_interval - elapsed + random.uniform(0, 0.5)
                time.sleep(sleep_time)
        
        # 随机延时
        if self.request_count % random.randint(10, 20) == 0:
            # 每隔一段时间进行较长的休息
            time.sleep(random.uniform(2, 5))
        
        self.last_request_time = time.time()
    
    def handle_detection(self, response: requests.Response) -> bool:
        """处理检测结果，判断是否被反爬虫系统识别"""
        # 检查常见的反爬虫特征
        detection_indicators = [
            'cloudflare',
            'captcha',
            'verification',
            'access denied',
            'blocked',
            '验证码',
            '访问被拒绝',
            '机器人检测'
        ]
        
        response_text = response.text.lower()
        
        # 检查响应内容
        for indicator in detection_indicators:
            if indicator in response_text:
                return True
        
        # 检查状态码
        if response.status_code in [403, 429, 503]:
            return True
        
        # 检查响应头
        suspicious_headers = ['cf-ray', 'cf-cache-status']
        for header in suspicious_headers:
            if header in response.headers:
                return True
        
        return False
    
    def get_detection_bypass_config(self) -> Dict:
        """获取绕过检测的配置"""
        return {
            'headers': self.get_headers(),
            'proxies': self.get_proxy(),
            'timeout': self.config.get('crawler.timeout', 30),
            'allow_redirects': True,
            'verify': False  # 在某些情况下可能需要禁用SSL验证
        }
    
    def create_undetected_driver(self):
        """创建防检测的Chrome驱动"""
        if not UNDETECTED_CHROME_AVAILABLE:
            raise ImportError("需要安装 undetected-chromedriver: pip install undetected-chromedriver")
        
        options = uc.ChromeOptions()
        
        # 基本反检测选项
        options.add_argument('--no-first-run')
        options.add_argument('--no-service-autorun')
        options.add_argument('--no-default-browser-check')
        options.add_argument('--disable-blink-features=AutomationControlled')
        
        # 设置用户代理
        user_agent = self.get_user_agent()
        options.add_argument(f'--user-agent={user_agent}')
        
        # 创建驱动
        driver = uc.Chrome(options=options)
        
        # 执行反检测脚本
        driver.execute_script("""
            Object.defineProperty(navigator, 'webdriver', {
                get: () => undefined,
            });
            
            Object.defineProperty(navigator, 'plugins', {
                get: () => [1, 2, 3, 4, 5],
            });
            
            Object.defineProperty(navigator, 'languages', {
                get: () => ['zh-CN', 'zh', 'en'],
            });
            
            window.chrome = {
                runtime: {},
            };
        """)
        
        return driver


# 使用示例
if __name__ == "__main__":
    # 创建反检测管理器
    config = {
        'anti_detection': {
            'rotate_user_agents': True,
            'use_proxy': False,
            'random_headers': True,
            'simulate_human': True
        },
        'security': {
            'max_requests_per_second': 3
        }
    }
    
    anti_detection = AntiDetectionManager(config)
    
    # 获取反检测配置
    headers = anti_detection.get_headers()
    print("请求头:", headers)
    
    proxy = anti_detection.get_proxy()
    print("代理:", proxy)
    
    # 模拟人类行为
    anti_detection.simulate_human_behavior()
    
    # 测试请求
    import requests
    
    try:
        response = requests.get(
            'https://httpbin.org/headers',
            **anti_detection.get_detection_bypass_config()
        )
        
        print("响应状态码:", response.status_code)
        
        # 检查是否被检测
        is_detected = anti_detection.handle_detection(response)
        print("是否被检测:", is_detected)
        
    except Exception as e:
        print(f"请求失败: {e}")