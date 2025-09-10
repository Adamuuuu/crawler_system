# 🕷️ 渗透测试爬虫系统

一个专为授权渗透测试和网络安全评估设计的高级爬虫系统，支持VIP内容爬取、反反爬虫检测、认证绕过等功能。

## ⚠️ 免责声明

**本工具仅用于授权的安全测试和教育目的，使用者需确保符合当地法律法规。开发者不承担任何滥用责任。**

## 🚀 主要特性

### 🔧 核心功能
- ✅ **多种爬虫引擎**: HTTP、异步、浏览器模式
- ✅ **智能反检测**: User-Agent轮换、请求头伪造、人类行为模拟
- ✅ **会话管理**: Cookie持久化、会话保持、认证绕过
- ✅ **VIP内容检测**: 智能识别付费内容、置信度评分
- ✅ **数据存储**: 文件、数据库、混合存储支持
- ✅ **批量处理**: 异步并发、进度监控

### 🛡️ 安全特性
- 🔒 **认证绕过**: 自动登录表单检测和填充
- 🎭 **身份伪装**: 动态User-Agent和请求头
- 🚫 **反检测**: Cloudflare、验证码处理
- 🔄 **代理支持**: 代理池管理和轮换
- ⏱️ **频率控制**: 智能延时和流量控制

### 📊 数据处理
- 📄 **智能提取**: 标题、内容、作者、图片、链接
- 🔍 **内容分析**: VIP指示器检测、质量评估
- 💾 **多种存储**: JSON、CSV、Excel、数据库
- 📈 **统计分析**: 成功率、VIP内容统计

## 🏗️ 项目结构

```
crawler_system/
├── core/                   # 核心爬虫引擎
│   ├── crawler_engine.py  # 爬虫引擎实现
│   └── __init__.py
├── modules/                # 功能模块
│   ├── anti_detection.py  # 反检测模块
│   ├── session_manager.py # 会话管理
│   ├── content_extractor.py # 内容提取
│   ├── data_storage.py    # 数据存储
│   └── __init__.py
├── utils/                  # 工具类
│   ├── config_loader.py   # 配置加载器
│   ├── logger.py          # 日志管理
│   └── __init__.py
├── config/                 # 配置文件
│   └── config.yaml        # 主配置文件
├── tests/                  # 测试用例
│   ├── test_all.py        # 完整测试套件
│   └── __init__.py
├── data/                   # 数据目录
├── logs/                   # 日志目录
├── main.py                 # 主程序入口
├── demo.py                 # 演示脚本
├── requirements.txt        # 依赖包
└── README.md              # 项目说明
```

## 📦 安装和配置

### 1. 环境要求
- Python 3.8+
- Windows/Linux/macOS

### 2. 安装依赖
```bash
# 进入项目目录
cd crawler_system

# 安装Python依赖
pip install -r requirements.txt

# 安装浏览器驱动（可选，用于JavaScript渲染）
# Chrome驱动会自动下载，或手动下载ChromeDriver
```

### 3. 配置文件
编辑 `config/config.yaml` 自定义配置：

```yaml
# 爬虫基础配置
crawler:
  max_workers: 10        # 并发数
  timeout: 30           # 超时时间
  delay_range: [1, 3]   # 延时范围

# 反检测配置
anti_detection:
  rotate_user_agents: true    # UA轮换
  random_headers: true        # 随机请求头
  simulate_human: true        # 模拟人类行为

# 存储配置
storage:
  type: "file"              # file/database/mixed
  file_format: "json"       # json/csv/excel
```

## 🚀 快速开始

### 1. 运行演示
```bash
# 运行完整演示，了解所有功能
python demo.py
```

### 2. 命令行使用

#### 爬取单个URL
```bash
python main.py --url "https://example.com" --vip-bypass --auth-bypass
```

#### 批量爬取
```bash
# 创建URL列表文件
echo "https://example.com/page1" > urls.txt
echo "https://example.com/page2" >> urls.txt

# 批量爬取
python main.py --urls-file urls.txt --crawler-type async --max-workers 5
```

#### 域名扫描
```bash
# 扫描目标域名的常见路径
python main.py --domain "example.com" --auth-bypass --vip-bypass
```

#### 导出数据
```bash
# 导出为JSON格式
python main.py --domain "example.com" --export json --output results.json

# 导出为Excel格式
python main.py --domain "example.com" --export excel --output results.xlsx
```

### 3. Python代码使用

```python
from main import PenetrationCrawler

# 创建爬虫实例
crawler = PenetrationCrawler()

# 爬取单个URL
result = crawler.crawl_single_url(
    url="https://example.com",
    attempt_vip_bypass=True,
    attempt_auth_bypass=True
)

if result['success']:
    content = result['extracted_content']
    print(f"标题: {content.title}")
    print(f"VIP内容: {content.is_vip}")
    print(f"置信度: {content.confidence_score}")

# 批量爬取
urls = ["https://example.com/page1", "https://example.com/page2"]
results = crawler.crawl_multiple_urls(urls, crawler_type='async')

# 域名扫描
scan_result = crawler.scan_target_domain("example.com")
print(f"发现VIP内容: {scan_result['vip_content_found']}")

# 清理资源
crawler.cleanup()
```

## 🔧 高级功能

### 1. VIP内容绕过
系统自动检测VIP/付费内容并尝试绕过：

```python
from modules.content_extractor import VipContentBypass

# VIP内容绕过
bypass_result = vip_bypass.bypass_paywall("https://example.com/vip-article")
if bypass_result:
    print(f"绕过成功: {bypass_result.content}")
```

### 2. 认证绕过
自动检测登录表单并尝试认证：

```python
from modules.session_manager import AuthenticationBypass

# 认证绕过
auth_result = auth_bypass.attempt_login(
    url="https://example.com/login",
    username="admin",
    password="password"
)
```

### 3. 反检测配置
```python
from modules.anti_detection import AntiDetectionManager

# 获取反检测配置
config = anti_detection.get_detection_bypass_config()
response = requests.get(url, **config)
```

### 4. 数据分析
```python
from modules.content_extractor import ContentAnalyzer

# 内容质量分析
analyzer = ContentAnalyzer()
quality = analyzer.analyze_content_quality(extracted_content)
print(f"完整性评分: {quality['completeness_score']}")
```

## 🧪 测试和验证

### 运行测试套件
```bash
# 运行所有测试
python tests/test_all.py

# 单独测试某个模块
python -m unittest tests.test_all.TestContentExtractor
```

### 性能测试
测试套件包含性能对比测试，展示同步vs异步爬取的效果差异。

## 📊 监控和统计

### 实时统计
```python
# 获取系统状态
status = crawler.get_system_status()
print(f"爬取统计: {status['stats']}")
print(f"存储信息: {status['storage_info']}")
```

### 日志监控
系统自动记录详细日志：
- `logs/PenetrationCrawler_YYYYMMDD.log` - 主日志
- `logs/PenetrationCrawler_error_YYYYMMDD.log` - 错误日志

## 🔒 安全和合规

### 使用原则
1. **仅用于授权测试** - 确保获得明确的书面授权
2. **遵守robots.txt** - 可通过配置控制
3. **控制请求频率** - 避免对目标服务器造成压力
4. **数据保护** - 妥善处理爬取的敏感数据

### 法律合规
- 使用前确认当地法律法规
- 获得目标网站的明确授权
- 不要用于恶意攻击或数据窃取
- 及时删除不需要的敏感数据

## 🛠️ 故障排除

### 常见问题

#### 1. 安装依赖失败
```bash
# 使用国内镜像源
pip install -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple/
```

#### 2. 浏览器驱动问题
```bash
# 手动安装undetected-chromedriver
pip install undetected-chromedriver

# 或使用系统Chrome驱动
# 下载对应版本的ChromeDriver并放入PATH
```

#### 3. 权限问题
```bash
# 确保有足够权限创建文件和目录
chmod +x crawler_system/
```

#### 4. 网络连接问题
- 检查代理设置
- 确认目标网站可访问
- 调整超时时间配置

### 调试技巧

#### 启用详细日志
```yaml
# 在config.yaml中设置
logging:
  level: "DEBUG"
```

#### 使用调试模式
```python
# 在代码中启用详细输出
crawler = PenetrationCrawler()
crawler.logger.setLevel("DEBUG")
```

## 📈 性能优化

### 提升爬取速度
1. **使用异步爬虫**: `crawler_type='async'`
2. **调整并发数**: `max_workers=20`
3. **优化延时设置**: 减少`delay_range`
4. **启用缓存**: 避免重复爬取

### 内存优化
1. **定期清理缓存**: `crawler.data_manager.clear_cache()`
2. **使用文件存储**: 避免大量数据在内存中
3. **批量处理**: 分批处理大量URL

## 🤝 贡献指南

欢迎提交Issues和Pull Requests来改进项目：

1. Fork 项目
2. 创建功能分支 (`git checkout -b feature/AmazingFeature`)
3. 提交更改 (`git commit -m 'Add some AmazingFeature'`)
4. 推送到分支 (`git push origin feature/AmazingFeature`)
5. 创建 Pull Request

## 📝 更新日志

### v1.0.0 (2025-09-10)
- ✨ 初始版本发布
- 🔧 基础爬虫引擎
- 🛡️ 反检测功能
- 💎 VIP内容检测
- 🔐 认证绕过
- 📊 数据存储和分析

## 📄 许可证

本项目仅用于教育和授权的安全测试目的。使用者需确保遵守相关法律法规。

## 📞 联系方式

如有问题或建议，请通过以下方式联系：

- 提交 GitHub Issue
- 发送邮件至项目维护者

---

**⚠️ 再次提醒：本工具仅用于授权的渗透测试，请勿用于恶意攻击！**