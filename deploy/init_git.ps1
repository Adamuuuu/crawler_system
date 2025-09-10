# 创建 Git 仓库和上传脚本

Write-Host "🚀 初始化 Git 仓库并推送到 GitHub..." -ForegroundColor Green

# 检查是否在正确的目录
if (-not (Test-Path "main.py")) {
    Write-Host "❌ 请在 crawler_system 目录下运行此脚本" -ForegroundColor Red
    exit 1
}

# 初始化 Git 仓库
Write-Host "📁 初始化 Git 仓库..." -ForegroundColor Blue
git init

# 创建 .gitignore 文件
Write-Host "📝 创建 .gitignore 文件..." -ForegroundColor Blue
@"
# Python
__pycache__/
*.py[cod]
*$py.class
*.so
.Python
build/
develop-eggs/
dist/
downloads/
eggs/
.eggs/
lib/
lib64/
parts/
sdist/
var/
wheels/
share/python-wheels/
*.egg-info/
.installed.cfg
*.egg
MANIFEST

# Virtual Environment
env/
venv/
.env
.venv
ENV/
env.bak/
venv.bak/

# IDE
.vscode/
.idea/
*.swp
*.swo
*~

# OS
.DS_Store
.DS_Store?
._*
.Spotlight-V100
.Trashes
ehthumbs.db
Thumbs.db

# Project specific
logs/
data/
*.db
*.sqlite
*.log
cache/
temp/
tmp/

# Sensitive files
config/local.yaml
config/production.yaml
*.key
*.pem
*.p12
.env.local
.env.production

# Test coverage
htmlcov/
.tox/
.coverage
.coverage.*
.cache
.pytest_cache/
nosetests.xml
coverage.xml
*.cover
*.py,cover
.hypothesis/

# Jupyter Notebook
.ipynb_checkpoints

# Chrome
chromedriver
chromedriver.exe

# Export files
*.json
*.csv
*.xlsx
demo_export.*
test_export.*
"@ | Out-File -FilePath ".gitignore" -Encoding UTF8

# 添加所有文件
Write-Host "📦 添加文件到 Git..." -ForegroundColor Blue
git add .

# 提交初始版本
Write-Host "💾 提交初始版本..." -ForegroundColor Blue
git commit -m "🚀 初始化渗透测试爬虫系统

🔧 核心功能:
- 多种爬虫引擎 (HTTP, 异步, 浏览器)
- 智能反检测系统
- VIP内容识别和绕过
- 会话管理和认证绕过
- 多种数据存储方式
- 完整的部署方案

📦 包含模块:
- core/: 核心爬虫引擎
- modules/: 功能模块 (反检测, 会话管理, 内容提取, 数据存储)
- utils/: 工具类 (配置, 日志)
- deploy/: 部署脚本和配置
- tests/: 测试套件

⚠️ 仅用于授权的渗透测试和安全评估"

# 设置主分支
git branch -M main

Write-Host "✅ Git 仓库初始化完成!" -ForegroundColor Green
Write-Host ""
Write-Host "📖 下一步操作:" -ForegroundColor Yellow
Write-Host "1. 在 GitHub 创建新仓库 (建议名称: penetration-crawler)" -ForegroundColor White
Write-Host "2. 复制仓库 URL" -ForegroundColor White
Write-Host "3. 运行以下命令推送代码:" -ForegroundColor White
Write-Host ""
Write-Host "   git remote add origin https://github.com/YOUR_USERNAME/penetration-crawler.git" -ForegroundColor Cyan
Write-Host "   git push -u origin main" -ForegroundColor Cyan
Write-Host ""
Write-Host "📋 或者使用 GitHub CLI (如果已安装):" -ForegroundColor Yellow
Write-Host "   gh repo create penetration-crawler --public --source=. --remote=origin --push" -ForegroundColor Cyan
Write-Host ""
Write-Host "🌐 推送完成后可以使用以下命令在服务器上克隆:" -ForegroundColor Yellow
Write-Host "   git clone https://github.com/YOUR_USERNAME/penetration-crawler.git" -ForegroundColor Cyan