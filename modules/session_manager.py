"""
会话管理和认证绕过模块
提供会话保持、登录绕过、Cookie管理等功能
"""

import time
import json
import pickle
import base64
import hashlib
import re
from typing import Dict, List, Optional, Any, Callable
from urllib.parse import urljoin, urlparse, parse_qs
from pathlib import Path
import threading

import requests
from bs4 import BeautifulSoup
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, NoSuchElementException

from ..utils.logger import setup_logger


class CookieManager:
    """Cookie管理器"""
    
    def __init__(self, storage_path: str = None):
        self.storage_path = storage_path or "data/cookies"
        Path(self.storage_path).mkdir(parents=True, exist_ok=True)
        self.logger = setup_logger(self.__class__.__name__)
        self.lock = threading.Lock()
    
    def save_cookies(self, cookies: Dict, domain: str):
        """保存Cookies到文件"""
        try:
            with self.lock:
                cookie_file = Path(self.storage_path) / f"{domain}.json"
                with open(cookie_file, 'w', encoding='utf-8') as f:
                    json.dump(cookies, f, ensure_ascii=False, indent=2)
                self.logger.info(f"Cookies已保存: {domain}")
        except Exception as e:
            self.logger.error(f"保存Cookies失败: {e}")
    
    def load_cookies(self, domain: str) -> Dict:
        """从文件加载Cookies"""
        try:
            with self.lock:
                cookie_file = Path(self.storage_path) / f"{domain}.json"
                if cookie_file.exists():
                    with open(cookie_file, 'r', encoding='utf-8') as f:
                        cookies = json.load(f)
                        self.logger.info(f"Cookies已加载: {domain}")
                        return cookies
        except Exception as e:
            self.logger.error(f"加载Cookies失败: {e}")
        return {}
    
    def is_cookie_valid(self, cookie: Dict) -> bool:
        """检查Cookie是否有效"""
        if 'expires' in cookie:
            try:
                expires = float(cookie['expires'])
                return time.time() < expires
            except (ValueError, TypeError):
                pass
        return True
    
    def clean_expired_cookies(self, cookies: Dict) -> Dict:
        """清理过期的Cookies"""
        valid_cookies = {}
        for name, cookie in cookies.items():
            if isinstance(cookie, dict) and not self.is_cookie_valid(cookie):
                continue
            valid_cookies[name] = cookie
        return valid_cookies
    
    def merge_cookies(self, old_cookies: Dict, new_cookies: Dict) -> Dict:
        """合并Cookies"""
        merged = old_cookies.copy()
        merged.update(new_cookies)
        return self.clean_expired_cookies(merged)


class SessionManager:
    """会话管理器"""
    
    def __init__(self, config=None):
        self.config = config or {}
        self.logger = setup_logger(self.__class__.__name__)
        self.cookie_manager = CookieManager()
        self.sessions = {}
        self.lock = threading.Lock()
        
        # 会话配置
        self.session_timeout = self.config.get('session.session_timeout', 1800)
        self.keep_alive = self.config.get('session.keep_alive', True)
        self.max_redirects = self.config.get('session.max_redirects', 10)
    
    def create_session(self, domain: str = 'default') -> requests.Session:
        """创建新的会话"""
        with self.lock:
            session = requests.Session()
            
            # 设置基本配置
            session.max_redirects = self.max_redirects
            
            # 加载已保存的Cookies
            saved_cookies = self.cookie_manager.load_cookies(domain)
            if saved_cookies:
                for name, value in saved_cookies.items():
                    session.cookies.set(name, value)
            
            # 保存会话
            self.sessions[domain] = {
                'session': session,
                'created_time': time.time(),
                'last_used': time.time()
            }
            
            self.logger.info(f"会话已创建: {domain}")
            return session
    
    def get_session(self, domain: str = 'default') -> requests.Session:
        """获取会话"""
        with self.lock:
            if domain not in self.sessions:
                return self.create_session(domain)
            
            session_info = self.sessions[domain]
            
            # 检查会话是否过期
            if time.time() - session_info['last_used'] > self.session_timeout:
                self.logger.info(f"会话已过期，重新创建: {domain}")
                return self.create_session(domain)
            
            # 更新最后使用时间
            session_info['last_used'] = time.time()
            return session_info['session']
    
    def save_session_cookies(self, domain: str = 'default'):
        """保存会话的Cookies"""
        if domain in self.sessions:
            session = self.sessions[domain]['session']
            cookies = dict(session.cookies)
            self.cookie_manager.save_cookies(cookies, domain)
    
    def close_session(self, domain: str = 'default'):
        """关闭会话"""
        with self.lock:
            if domain in self.sessions:
                self.save_session_cookies(domain)
                self.sessions[domain]['session'].close()
                del self.sessions[domain]
                self.logger.info(f"会话已关闭: {domain}")
    
    def close_all_sessions(self):
        """关闭所有会话"""
        with self.lock:
            for domain in list(self.sessions.keys()):
                self.close_session(domain)


class AuthenticationBypass:
    """认证绕过器"""
    
    def __init__(self, session_manager: SessionManager):
        self.session_manager = session_manager
        self.logger = setup_logger(self.__class__.__name__)
        
        # 常用的登录表单字段名
        self.username_fields = [
            'username', 'user', 'email', 'login', 'account',
            'user_name', 'user_email', 'login_name', 'userid'
        ]
        
        self.password_fields = [
            'password', 'passwd', 'pass', 'pwd', 'user_password'
        ]
        
        # 常用的验证码字段名
        self.captcha_fields = [
            'captcha', 'code', 'verify', 'verification', 'authcode'
        ]
    
    def find_login_form(self, html: str, base_url: str) -> Optional[Dict]:
        """查找登录表单"""
        try:
            soup = BeautifulSoup(html, 'html.parser')
            forms = soup.find_all('form')
            
            for form in forms:
                form_data = self._analyze_form(form, base_url)
                if form_data and self._is_login_form(form_data):
                    return form_data
            
            return None
        except Exception as e:
            self.logger.error(f"查找登录表单失败: {e}")
            return None
    
    def _analyze_form(self, form, base_url: str) -> Optional[Dict]:
        """分析表单结构"""
        try:
            # 获取表单属性
            action = form.get('action', '')
            method = form.get('method', 'post').lower()
            
            # 处理相对URL
            if action:
                action = urljoin(base_url, action)
            else:
                action = base_url
            
            # 提取所有input字段
            inputs = form.find_all(['input', 'select', 'textarea'])
            fields = {}
            
            for input_elem in inputs:
                name = input_elem.get('name')
                if not name:
                    continue
                
                field_info = {
                    'type': input_elem.get('type', 'text'),
                    'value': input_elem.get('value', ''),
                    'required': input_elem.has_attr('required'),
                    'element': input_elem.name
                }
                
                fields[name] = field_info
            
            return {
                'action': action,
                'method': method,
                'fields': fields
            }
        except Exception as e:
            self.logger.error(f"分析表单失败: {e}")
            return None
    
    def _is_login_form(self, form_data: Dict) -> bool:
        """判断是否为登录表单"""
        fields = form_data.get('fields', {})
        field_names = [name.lower() for name in fields.keys()]
        
        # 检查是否包含用户名和密码字段
        has_username = any(field in field_names for field in self.username_fields)
        has_password = any(field in field_names for field in self.password_fields)
        
        return has_username and has_password
    
    def extract_login_fields(self, form_data: Dict) -> Dict:
        """提取登录字段信息"""
        fields = form_data.get('fields', {})
        login_fields = {
            'username_field': None,
            'password_field': None,
            'captcha_field': None,
            'csrf_token': None,
            'hidden_fields': {}
        }
        
        for field_name, field_info in fields.items():
            name_lower = field_name.lower()
            field_type = field_info.get('type', '').lower()
            
            # 用户名字段
            if not login_fields['username_field'] and name_lower in self.username_fields:
                login_fields['username_field'] = field_name
            
            # 密码字段
            elif field_type == 'password' or name_lower in self.password_fields:
                login_fields['password_field'] = field_name
            
            # 验证码字段
            elif name_lower in self.captcha_fields:
                login_fields['captcha_field'] = field_name
            
            # CSRF Token
            elif 'token' in name_lower or 'csrf' in name_lower:
                login_fields['csrf_token'] = {
                    'name': field_name,
                    'value': field_info.get('value', '')
                }
            
            # 隐藏字段
            elif field_type == 'hidden':
                login_fields['hidden_fields'][field_name] = field_info.get('value', '')
        
        return login_fields
    
    def attempt_login(self, 
                     url: str, 
                     username: str, 
                     password: str,
                     captcha_solver: Callable = None,
                     domain: str = 'default') -> Dict:
        """尝试登录"""
        session = self.session_manager.get_session(domain)
        
        try:
            # 获取登录页面
            response = session.get(url)
            response.raise_for_status()
            
            # 查找登录表单
            form_data = self.find_login_form(response.text, url)
            if not form_data:
                return {
                    'success': False,
                    'error': '未找到登录表单',
                    'response': response
                }
            
            # 提取登录字段
            login_fields = self.extract_login_fields(form_data)
            
            # 构建登录数据
            login_data = login_fields['hidden_fields'].copy()
            
            if login_fields['username_field']:
                login_data[login_fields['username_field']] = username
            
            if login_fields['password_field']:
                login_data[login_fields['password_field']] = password
            
            # 处理CSRF Token
            if login_fields['csrf_token']:
                login_data[login_fields['csrf_token']['name']] = login_fields['csrf_token']['value']
            
            # 处理验证码
            if login_fields['captcha_field'] and captcha_solver:
                try:
                    captcha_value = captcha_solver(response.text, session)
                    if captcha_value:
                        login_data[login_fields['captcha_field']] = captcha_value
                except Exception as e:
                    self.logger.warning(f"验证码处理失败: {e}")
            
            # 发送登录请求
            login_response = session.request(
                method=form_data['method'],
                url=form_data['action'],
                data=login_data,
                allow_redirects=True
            )
            
            # 判断登录是否成功
            success = self._check_login_success(login_response, username)
            
            if success:
                self.session_manager.save_session_cookies(domain)
                self.logger.info(f"登录成功: {username}")
            else:
                self.logger.warning(f"登录失败: {username}")
            
            return {
                'success': success,
                'response': login_response,
                'login_data': login_data,
                'form_data': form_data
            }
            
        except Exception as e:
            self.logger.error(f"登录过程失败: {e}")
            return {
                'success': False,
                'error': str(e),
                'response': None
            }
    
    def _check_login_success(self, response: requests.Response, username: str) -> bool:
        """检查登录是否成功"""
        # 检查状态码
        if response.status_code >= 400:
            return False
        
        # 检查URL变化（通常登录成功会重定向）
        if 'login' in response.url.lower():
            return False
        
        # 检查响应内容
        content_lower = response.text.lower()
        
        # 失败指示词
        fail_indicators = [
            'login failed', 'invalid', 'incorrect', 'error',
            '登录失败', '用户名或密码错误', '登录错误', '验证失败'
        ]
        
        for indicator in fail_indicators:
            if indicator in content_lower:
                return False
        
        # 成功指示词
        success_indicators = [
            'welcome', 'dashboard', 'profile', 'logout',
            '欢迎', '控制台', '个人中心', '退出', username.lower()
        ]
        
        for indicator in success_indicators:
            if indicator in content_lower:
                return True
        
        # 检查是否包含登录表单（如果还有登录表单，可能登录失败）
        if self.find_login_form(response.text, response.url):
            return False
        
        return True
    
    def get_jwt_token(self, response: requests.Response) -> Optional[str]:
        """从响应中提取JWT Token"""
        try:
            # 从响应头中查找
            for header_name in ['Authorization', 'X-Auth-Token', 'X-Token']:
                if header_name in response.headers:
                    token = response.headers[header_name]
                    if token.startswith('Bearer '):
                        return token[7:]
                    return token
            
            # 从响应内容中查找
            content = response.text
            
            # JSON响应
            try:
                data = response.json()
                token_fields = ['token', 'access_token', 'jwt', 'auth_token']
                for field in token_fields:
                    if field in data:
                        return data[field]
            except:
                pass
            
            # HTML中的隐藏字段或JavaScript变量
            patterns = [
                r'token["\']?\s*[:=]\s*["\']([^"\']+)',
                r'jwt["\']?\s*[:=]\s*["\']([^"\']+)',
                r'authToken["\']?\s*[:=]\s*["\']([^"\']+)'
            ]
            
            for pattern in patterns:
                match = re.search(pattern, content, re.IGNORECASE)
                if match:
                    return match.group(1)
            
            return None
        except Exception as e:
            self.logger.error(f"提取JWT Token失败: {e}")
            return None


class CaptchaSolver:
    """验证码解决器"""
    
    def __init__(self):
        self.logger = setup_logger(self.__class__.__name__)
    
    def solve_image_captcha(self, image_url: str, session: requests.Session) -> Optional[str]:
        """解决图片验证码"""
        try:
            # 下载验证码图片
            image_response = session.get(image_url)
            image_response.raise_for_status()
            
            # 这里可以集成OCR或第三方验证码识别服务
            # 示例：使用简单的OCR
            return self._ocr_recognition(image_response.content)
            
        except Exception as e:
            self.logger.error(f"图片验证码解决失败: {e}")
            return None
    
    def _ocr_recognition(self, image_data: bytes) -> Optional[str]:
        """OCR识别（需要安装pytesseract和PIL）"""
        try:
            from PIL import Image
            import pytesseract
            import io
            
            # 打开图片
            image = Image.open(io.BytesIO(image_data))
            
            # 预处理图片（可以添加更多处理逻辑）
            image = image.convert('L')  # 转为灰度
            
            # OCR识别
            text = pytesseract.image_to_string(image, config='--psm 8')
            return text.strip()
            
        except ImportError:
            self.logger.warning("OCR库未安装，无法识别验证码")
            return None
        except Exception as e:
            self.logger.error(f"OCR识别失败: {e}")
            return None
    
    def solve_slider_captcha(self, driver: webdriver.Chrome) -> bool:
        """解决滑块验证码"""
        try:
            # 查找滑块元素
            slider = driver.find_element(By.CLASS_NAME, "slider-btn")
            
            # 获取滑块和轨道的位置信息
            slider_location = slider.location
            track = driver.find_element(By.CLASS_NAME, "slider-track")
            track_size = track.size
            
            # 计算需要滑动的距离
            distance = track_size['width'] - slider_location['x']
            
            # 执行滑动
            from selenium.webdriver.common.action_chains import ActionChains
            ActionChains(driver).click_and_hold(slider).move_by_offset(distance, 0).release().perform()
            
            return True
            
        except Exception as e:
            self.logger.error(f"滑块验证码解决失败: {e}")
            return False


# 使用示例
if __name__ == "__main__":
    # 创建会话管理器
    session_manager = SessionManager()
    
    # 创建认证绕过器
    auth_bypass = AuthenticationBypass(session_manager)
    
    # 尝试登录
    result = auth_bypass.attempt_login(
        url="http://example.com/login",
        username="test_user",
        password="test_password",
        domain="example.com"
    )
    
    print(f"登录结果: {result['success']}")
    
    # 关闭会话
    session_manager.close_all_sessions()