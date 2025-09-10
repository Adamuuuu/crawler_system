#!/bin/bash

# 渗透测试爬虫系统 - 服务器自动部署脚本
# 适用于 Ubuntu 20.04 LTS

echo "🚀 开始部署渗透测试爬虫系统..."

# 更新系统
echo "📦 更新系统包..."
sudo apt update && sudo apt upgrade -y

# 安装基础工具
echo "🔧 安装基础工具..."
sudo apt install -y curl wget git vim htop tree unzip

# 安装 Python 3.9 和 pip
echo "🐍 安装 Python 环境..."
sudo apt install -y python3.9 python3.9-venv python3.9-dev python3-pip

# 创建 Python 虚拟环境
echo "📁 创建项目目录和虚拟环境..."
mkdir -p ~/penetration-crawler
cd ~/penetration-crawler

python3.9 -m venv venv
source venv/bin/activate

# 克隆代码仓库（如果有的话）
if [ ! -z "$1" ]; then
    echo "📥 克隆代码仓库: $1"
    git clone $1 .
else
    echo "⚠️ 未提供仓库地址，请手动上传代码"
fi

# 安装 Python 依赖
if [ -f "requirements.txt" ]; then
    echo "📦 安装 Python 依赖..."
    pip install --upgrade pip
    pip install -r requirements.txt
else
    echo "📦 安装基础 Python 包..."
    pip install requests beautifulsoup4 selenium aiohttp pandas sqlalchemy pyyaml loguru
fi

# 安装 Chrome 和 ChromeDriver（用于 Selenium）
echo "🌐 安装 Chrome 浏览器..."
wget -q -O - https://dl.google.com/linux/linux_signing_key.pub | sudo apt-key add -
echo "deb [arch=amd64] http://dl.google.com/linux/chrome/deb/ stable main" | sudo tee /etc/apt/sources.list.d/google-chrome.list
sudo apt update
sudo apt install -y google-chrome-stable

# 安装 ChromeDriver
echo "🚗 安装 ChromeDriver..."
CHROME_VERSION=$(google-chrome --version | grep -oP '\d+\.\d+\.\d+')
CHROMEDRIVER_VERSION=$(curl -s "https://chromedriver.storage.googleapis.com/LATEST_RELEASE_${CHROME_VERSION%.*}")
wget -O /tmp/chromedriver.zip "https://chromedriver.storage.googleapis.com/${CHROMEDRIVER_VERSION}/chromedriver_linux64.zip"
sudo unzip /tmp/chromedriver.zip -d /usr/local/bin/
sudo chmod +x /usr/local/bin/chromedriver

# 创建必要的目录
echo "📁 创建项目目录结构..."
mkdir -p data logs config

# 设置环境变量
echo "🔧 配置环境变量..."
echo 'export PATH="/usr/local/bin:$PATH"' >> ~/.bashrc
echo 'export PYTHONPATH="${PYTHONPATH}:~/penetration-crawler"' >> ~/.bashrc

# 创建启动脚本
cat > run_crawler.sh << 'EOF'
#!/bin/bash
cd ~/penetration-crawler
source venv/bin/activate
python main.py "$@"
EOF

chmod +x run_crawler.sh

# 创建系统服务（可选）
cat > /tmp/crawler-system.service << 'EOF'
[Unit]
Description=Penetration Testing Crawler System
After=network.target

[Service]
Type=simple
User=ubuntu
WorkingDirectory=/home/ubuntu/penetration-crawler
Environment=PATH=/home/ubuntu/penetration-crawler/venv/bin
ExecStart=/home/ubuntu/penetration-crawler/venv/bin/python main.py --domain example.com
Restart=always

[Install]
WantedBy=multi-user.target
EOF

echo "📋 系统服务文件已创建在 /tmp/crawler-system.service"
echo "如需启用服务，请运行："
echo "sudo mv /tmp/crawler-system.service /etc/systemd/system/"
echo "sudo systemctl enable crawler-system"
echo "sudo systemctl start crawler-system"

# 安装其他有用的工具
echo "🛠️ 安装其他工具..."
pip install jupyter notebook  # 用于数据分析
sudo apt install -y nginx     # 如需要 Web 界面

# 配置防火墙
echo "🔥 配置防火墙..."
sudo ufw allow ssh
sudo ufw allow 8080  # 如果要暴露 Web 服务
sudo ufw --force enable

echo "✅ 部署完成！"
echo ""
echo "📖 使用说明："
echo "1. 激活虚拟环境: source ~/penetration-crawler/venv/bin/activate"
echo "2. 运行演示: python demo.py"
echo "3. 运行测试: python tests/test_all.py"
echo "4. 查看帮助: python main.py --help"
echo "5. 快速启动: ./run_crawler.sh --domain target.com"
echo ""
echo "📁 项目目录: ~/penetration-crawler"
echo "📄 日志目录: ~/penetration-crawler/logs"
echo "💾 数据目录: ~/penetration-crawler/data"
echo ""
echo "⚠️ 请确保在授权的测试环境中使用！"