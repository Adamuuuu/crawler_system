"""
VIP内容识别和提取器
智能识别VIP/付费内容并进行数据提取
"""

import re
import json
import hashlib
from typing import Dict, List, Optional, Any, Tuple, Union
from urllib.parse import urljoin, urlparse
from dataclasses import dataclass, asdict
import threading
from concurrent.futures import ThreadPoolExecutor

from bs4 import BeautifulSoup, Tag, NavigableString
import requests
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

from ..utils.logger import setup_logger
from ..utils.config_loader import ConfigLoader


@dataclass
class ExtractedContent:
    """提取的内容数据类"""
    title: str = ""
    content: str = ""
    author: str = ""
    publish_date: str = ""
    tags: List[str] = None
    images: List[str] = None
    links: List[str] = None
    metadata: Dict[str, Any] = None
    is_vip: bool = False
    vip_indicators: List[str] = None
    confidence_score: float = 0.0
    extraction_method: str = ""
    source_url: str = ""
    
    def __post_init__(self):
        if self.tags is None:
            self.tags = []
        if self.images is None:
            self.images = []
        if self.links is None:
            self.links = []
        if self.metadata is None:
            self.metadata = {}
        if self.vip_indicators is None:
            self.vip_indicators = []


class VipIndicatorDetector:
    """VIP内容指示器检测器"""
    
    def __init__(self, config: ConfigLoader = None):
        self.config = config or ConfigLoader()
        self.logger = setup_logger(self.__class__.__name__)
        
        # VIP指示词库
        self.vip_keywords = self.config.get('extraction.vip_indicators', [
            'vip', 'premium', 'member', 'paid', 'subscription',
            '付费', '会员', '订阅', '专属', '高级', '收费', 
            '解锁', '购买', '升级', '限制', '权限'
        ])
        
        # CSS选择器模式
        self.vip_css_patterns = [
            '.vip', '.premium', '.member-only', '.paid-content',
            '.locked', '.subscribe', '.paywall', '.restricted'
        ]
        
        # 文本模式
        self.vip_text_patterns = [
            r'需要.*?会员',
            r'付费.*?内容',
            r'vip.*?专享',
            r'订阅.*?查看',
            r'unlock.*?premium',
            r'member.*?only'
        ]
        
        # 价格模式
        self.price_patterns = [
            r'[\$¥€£]\s*\d+',
            r'\d+\s*元',
            r'\d+\s*dollars?',
            r'price:?\s*\d+'
        ]
    
    def detect_vip_indicators(self, html: str, url: str = "") -> List[str]:
        """检测VIP内容指示器"""
        indicators = []
        
        try:
            soup = BeautifulSoup(html, 'html.parser')
            text_content = soup.get_text().lower()
            
            # 1. 关键词检测
            for keyword in self.vip_keywords:
                if keyword.lower() in text_content:
                    indicators.append(f"keyword:{keyword}")
            
            # 2. CSS选择器检测
            for pattern in self.vip_css_patterns:
                elements = soup.select(pattern)
                if elements:
                    indicators.append(f"css:{pattern}")
            
            # 3. 文本模式检测
            for pattern in self.vip_text_patterns:
                matches = re.findall(pattern, text_content, re.IGNORECASE)
                if matches:
                    indicators.append(f"text_pattern:{pattern}")
            
            # 4. 价格检测
            for pattern in self.price_patterns:
                matches = re.findall(pattern, text_content, re.IGNORECASE)
                if matches:
                    indicators.append(f"price:{matches[0]}")
            
            # 5. 特殊元素检测
            special_indicators = self._detect_special_elements(soup)
            indicators.extend(special_indicators)
            
            return list(set(indicators))  # 去重
            
        except Exception as e:
            self.logger.error(f"VIP指示器检测失败: {e}")
            return []
    
    def _detect_special_elements(self, soup: BeautifulSoup) -> List[str]:
        """检测特殊元素"""
        indicators = []
        
        # 检测模糊内容
        blurred_elements = soup.find_all(attrs={'style': re.compile(r'blur|opacity.*0\.[0-4]')})
        if blurred_elements:
            indicators.append("special:blurred_content")
        
        # 检测登录/注册按钮
        auth_buttons = soup.find_all(['button', 'a'], text=re.compile(r'登录|注册|login|register|sign', re.IGNORECASE))
        if auth_buttons:
            indicators.append("special:auth_required")
        
        # 检测订阅/购买按钮
        purchase_buttons = soup.find_all(['button', 'a'], text=re.compile(r'订阅|购买|subscribe|buy|upgrade', re.IGNORECASE))
        if purchase_buttons:
            indicators.append("special:purchase_required")
        
        # 检测倒计时元素
        countdown_elements = soup.find_all(attrs={'class': re.compile(r'countdown|timer')})
        if countdown_elements:
            indicators.append("special:countdown")
        
        return indicators
    
    def calculate_vip_confidence(self, indicators: List[str]) -> float:
        """计算VIP内容置信度"""
        if not indicators:
            return 0.0
        
        # 不同类型指示器的权重
        weights = {
            'keyword': 0.3,
            'css': 0.4,
            'text_pattern': 0.5,
            'price': 0.8,
            'special': 0.6
        }
        
        total_score = 0.0
        max_score = 0.0
        
        for indicator in indicators:
            indicator_type = indicator.split(':')[0]
            weight = weights.get(indicator_type, 0.2)
            total_score += weight
            max_score += 1.0
        
        # 归一化分数
        confidence = min(total_score / max(max_score, 1.0), 1.0) if max_score > 0 else 0.0
        
        return confidence


class ContentExtractor:
    """内容提取器"""
    
    def __init__(self, config: ConfigLoader = None):
        self.config = config or ConfigLoader()
        self.logger = setup_logger(self.__class__.__name__)
        self.vip_detector = VipIndicatorDetector(config)
        
        # 内容选择器配置
        self.title_selectors = self.config.get('extraction.title_selectors', [
            'h1', 'h2', '.title', '#title', '.article-title', '.post-title'
        ])
        
        self.content_selectors = self.config.get('extraction.content_selectors', [
            '.content', '.article', '#main', '.post', '.entry-content', 
            'article', 'main', '.post-content', '.article-body'
        ])
        
        self.author_selectors = [
            '.author', '.writer', '.by-author', '.article-author',
            '[rel="author"]', '.post-author'
        ]
        
        self.date_selectors = [
            '.date', '.publish-date', '.created-at', '.timestamp',
            'time', '.article-date', '.post-date'
        ]
    
    def extract_content(self, html: str, url: str = "") -> ExtractedContent:
        """提取页面内容"""
        try:
            soup = BeautifulSoup(html, 'html.parser')
            
            # 创建内容对象
            content = ExtractedContent(source_url=url)
            
            # 检测VIP指示器
            vip_indicators = self.vip_detector.detect_vip_indicators(html, url)
            content.vip_indicators = vip_indicators
            content.is_vip = len(vip_indicators) > 0
            content.confidence_score = self.vip_detector.calculate_vip_confidence(vip_indicators)
            
            # 提取标题
            content.title = self._extract_title(soup)
            
            # 提取正文内容
            content.content = self._extract_main_content(soup)
            
            # 提取作者
            content.author = self._extract_author(soup)
            
            # 提取发布日期
            content.publish_date = self._extract_date(soup)
            
            # 提取标签
            content.tags = self._extract_tags(soup)
            
            # 提取图片
            content.images = self._extract_images(soup, url)
            
            # 提取链接
            content.links = self._extract_links(soup, url)
            
            # 提取元数据
            content.metadata = self._extract_metadata(soup)
            
            content.extraction_method = "beautifulsoup"
            
            self.logger.info(f"内容提取完成: {url[:50]}...")
            
            return content
            
        except Exception as e:
            self.logger.error(f"内容提取失败: {e}")
            return ExtractedContent(source_url=url, extraction_method="failed")
    
    def _extract_title(self, soup: BeautifulSoup) -> str:
        """提取标题"""
        # 尝试多个选择器
        for selector in self.title_selectors:
            elements = soup.select(selector)
            if elements:
                title = elements[0].get_text(strip=True)
                if title and len(title) > 5:  # 过滤太短的标题
                    return title
        
        # 如果没找到，使用页面title
        title_tag = soup.find('title')
        if title_tag:
            return title_tag.get_text(strip=True)
        
        return ""
    
    def _extract_main_content(self, soup: BeautifulSoup) -> str:
        """提取主要内容"""
        # 移除不需要的元素
        for element in soup(['script', 'style', 'nav', 'header', 'footer', 'aside']):
            element.decompose()
        
        # 尝试内容选择器
        for selector in self.content_selectors:
            elements = soup.select(selector)
            if elements:
                content_text = elements[0].get_text(separator='\n', strip=True)
                if content_text and len(content_text) > 100:  # 过滤太短的内容
                    return content_text
        
        # 如果没找到特定内容区域，尝试提取body中的文本
        body = soup.find('body')
        if body:
            return body.get_text(separator='\n', strip=True)
        
        return soup.get_text(separator='\n', strip=True)
    
    def _extract_author(self, soup: BeautifulSoup) -> str:
        """提取作者"""
        for selector in self.author_selectors:
            elements = soup.select(selector)
            if elements:
                author = elements[0].get_text(strip=True)
                if author:
                    return author
        
        # 尝试从meta标签提取
        meta_author = soup.find('meta', attrs={'name': 'author'})
        if meta_author:
            return meta_author.get('content', '')
        
        return ""
    
    def _extract_date(self, soup: BeautifulSoup) -> str:
        """提取发布日期"""
        for selector in self.date_selectors:
            elements = soup.select(selector)
            if elements:
                date_text = elements[0].get_text(strip=True)
                if date_text:
                    # 尝试从datetime属性获取
                    datetime_attr = elements[0].get('datetime')
                    if datetime_attr:
                        return datetime_attr
                    return date_text
        
        # 尝试从meta标签提取
        meta_date = soup.find('meta', attrs={'property': 'article:published_time'})
        if meta_date:
            return meta_date.get('content', '')
        
        return ""
    
    def _extract_tags(self, soup: BeautifulSoup) -> List[str]:
        """提取标签"""
        tags = []
        
        # 尝试常见的标签选择器
        tag_selectors = ['.tags a', '.tag', '.category', '.label', '.keyword']
        
        for selector in tag_selectors:
            elements = soup.select(selector)
            for element in elements:
                tag_text = element.get_text(strip=True)
                if tag_text and tag_text not in tags:
                    tags.append(tag_text)
        
        # 尝试从meta标签提取
        meta_keywords = soup.find('meta', attrs={'name': 'keywords'})
        if meta_keywords:
            keywords = meta_keywords.get('content', '').split(',')
            for keyword in keywords:
                keyword = keyword.strip()
                if keyword and keyword not in tags:
                    tags.append(keyword)
        
        return tags[:10]  # 限制标签数量
    
    def _extract_images(self, soup: BeautifulSoup, base_url: str) -> List[str]:
        """提取图片"""
        images = []
        
        # 查找所有图片
        img_tags = soup.find_all('img')
        
        for img in img_tags:
            src = img.get('src') or img.get('data-src') or img.get('data-original')
            if src:
                # 处理相对URL
                if src.startswith('//'):
                    src = 'https:' + src
                elif src.startswith('/'):
                    parsed_url = urlparse(base_url)
                    src = f"{parsed_url.scheme}://{parsed_url.netloc}{src}"
                elif not src.startswith('http'):
                    src = urljoin(base_url, src)
                
                if src not in images:
                    images.append(src)
        
        return images
    
    def _extract_links(self, soup: BeautifulSoup, base_url: str) -> List[str]:
        """提取链接"""
        links = []
        
        # 查找所有链接
        a_tags = soup.find_all('a', href=True)
        
        for a in a_tags:
            href = a.get('href')
            if href:
                # 处理相对URL
                if href.startswith('//'):
                    href = 'https:' + href
                elif href.startswith('/'):
                    parsed_url = urlparse(base_url)
                    href = f"{parsed_url.scheme}://{parsed_url.netloc}{href}"
                elif not href.startswith('http') and not href.startswith('mailto:'):
                    href = urljoin(base_url, href)
                
                if href.startswith('http') and href not in links:
                    links.append(href)
        
        return links
    
    def _extract_metadata(self, soup: BeautifulSoup) -> Dict[str, Any]:
        """提取元数据"""
        metadata = {}
        
        # 提取meta标签
        meta_tags = soup.find_all('meta')
        for meta in meta_tags:
            name = meta.get('name') or meta.get('property')
            content = meta.get('content')
            if name and content:
                metadata[name] = content
        
        # 提取结构化数据 (JSON-LD)
        json_ld_scripts = soup.find_all('script', type='application/ld+json')
        for script in json_ld_scripts:
            try:
                data = json.loads(script.string)
                metadata['json_ld'] = data
                break
            except:
                continue
        
        return metadata


class VipContentBypass:
    """VIP内容绕过器"""
    
    def __init__(self, session_manager, content_extractor: ContentExtractor):
        self.session_manager = session_manager
        self.content_extractor = content_extractor
        self.logger = setup_logger(self.__class__.__name__)
    
    def bypass_paywall(self, url: str, domain: str = 'default') -> Optional[ExtractedContent]:
        """绕过付费墙获取内容"""
        session = self.session_manager.get_session(domain)
        
        # 尝试多种绕过方法
        bypass_methods = [
            self._try_cache_version,
            self._try_mobile_version,
            self._try_amp_version,
            self._try_reader_mode,
            self._try_javascript_bypass
        ]
        
        for method in bypass_methods:
            try:
                result = method(url, session)
                if result and result.content:
                    self.logger.info(f"绕过成功，使用方法: {method.__name__}")
                    return result
            except Exception as e:
                self.logger.debug(f"绕过方法失败 {method.__name__}: {e}")
                continue
        
        return None
    
    def _try_cache_version(self, url: str, session: requests.Session) -> Optional[ExtractedContent]:
        """尝试缓存版本"""
        cache_urls = [
            f"https://webcache.googleusercontent.com/search?q=cache:{url}",
            f"https://archive.org/web/{url}",
            f"https://web.archive.org/web/{url}"
        ]
        
        for cache_url in cache_urls:
            try:
                response = session.get(cache_url, timeout=30)
                if response.status_code == 200:
                    return self.content_extractor.extract_content(response.text, url)
            except:
                continue
        
        return None
    
    def _try_mobile_version(self, url: str, session: requests.Session) -> Optional[ExtractedContent]:
        """尝试移动版本"""
        mobile_headers = {
            'User-Agent': 'Mozilla/5.0 (iPhone; CPU iPhone OS 14_0 like Mac OS X) AppleWebKit/605.1.15'
        }
        
        try:
            response = session.get(url, headers=mobile_headers, timeout=30)
            if response.status_code == 200:
                return self.content_extractor.extract_content(response.text, url)
        except:
            pass
        
        return None
    
    def _try_amp_version(self, url: str, session: requests.Session) -> Optional[ExtractedContent]:
        """尝试AMP版本"""
        amp_url = url.replace('www.', 'amp.').replace('http://', 'https://amp.')
        
        try:
            response = session.get(amp_url, timeout=30)
            if response.status_code == 200:
                return self.content_extractor.extract_content(response.text, url)
        except:
            pass
        
        return None
    
    def _try_reader_mode(self, url: str, session: requests.Session) -> Optional[ExtractedContent]:
        """尝试阅读模式参数"""
        reader_params = ['?reader=1', '?view=reader', '?mode=reader']
        
        for param in reader_params:
            try:
                reader_url = url + param
                response = session.get(reader_url, timeout=30)
                if response.status_code == 200:
                    return self.content_extractor.extract_content(response.text, url)
            except:
                continue
        
        return None
    
    def _try_javascript_bypass(self, url: str, session: requests.Session) -> Optional[ExtractedContent]:
        """尝试JavaScript绕过"""
        # 这里可以使用Selenium来执行JavaScript绕过
        # 暂时返回None，具体实现需要根据目标网站调整
        return None


class ContentAnalyzer:
    """内容分析器"""
    
    def __init__(self):
        self.logger = setup_logger(self.__class__.__name__)
    
    def analyze_content_quality(self, content: ExtractedContent) -> Dict[str, Any]:
        """分析内容质量"""
        analysis = {
            'content_length': len(content.content),
            'word_count': len(content.content.split()),
            'has_images': len(content.images) > 0,
            'has_links': len(content.links) > 0,
            'has_metadata': len(content.metadata) > 0,
            'completeness_score': 0.0
        }
        
        # 计算完整性分数
        score = 0.0
        if content.title:
            score += 0.2
        if content.content and len(content.content) > 100:
            score += 0.4
        if content.author:
            score += 0.1
        if content.publish_date:
            score += 0.1
        if content.images:
            score += 0.1
        if content.metadata:
            score += 0.1
        
        analysis['completeness_score'] = score
        
        return analysis
    
    def detect_content_changes(self, old_content: ExtractedContent, new_content: ExtractedContent) -> Dict[str, Any]:
        """检测内容变化"""
        changes = {
            'title_changed': old_content.title != new_content.title,
            'content_changed': old_content.content != new_content.content,
            'vip_status_changed': old_content.is_vip != new_content.is_vip,
            'content_length_diff': len(new_content.content) - len(old_content.content),
            'similarity_score': self._calculate_similarity(old_content.content, new_content.content)
        }
        
        return changes
    
    def _calculate_similarity(self, text1: str, text2: str) -> float:
        """计算文本相似度"""
        if not text1 or not text2:
            return 0.0
        
        # 简单的Jaccard相似度
        set1 = set(text1.lower().split())
        set2 = set(text2.lower().split())
        
        intersection = len(set1.intersection(set2))
        union = len(set1.union(set2))
        
        return intersection / union if union > 0 else 0.0


# 使用示例
if __name__ == "__main__":
    # 创建内容提取器
    extractor = ContentExtractor()
    
    # 示例HTML
    html = """
    <html>
    <head>
        <title>测试文章 - VIP专享</title>
        <meta name="author" content="测试作者">
    </head>
    <body>
        <h1>这是一篇VIP文章</h1>
        <div class="vip-content">
            <p>这是付费内容，需要会员才能查看...</p>
            <div class="paywall">
                <button>升级为VIP会员</button>
            </div>
        </div>
    </body>
    </html>
    """
    
    # 提取内容
    content = extractor.extract_content(html, "https://example.com/article")
    
    print(f"标题: {content.title}")
    print(f"是否VIP内容: {content.is_vip}")
    print(f"VIP指示器: {content.vip_indicators}")
    print(f"置信度: {content.confidence_score}")
    print(f"内容长度: {len(content.content)}")
    
    # 分析内容质量
    analyzer = ContentAnalyzer()
    quality = analyzer.analyze_content_quality(content)
    print(f"内容质量分析: {quality}")