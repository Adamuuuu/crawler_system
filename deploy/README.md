# 🚀 部署指南

本目录包含了将渗透测试爬虫系统部署到云端服务器的各种方案和脚本。

## 📋 部署方案对比

| 方案 | 优点 | 缺点 | 适用场景 |
|------|------|------|----------|
| **直接部署** | 简单快速，完全控制 | 需要手动配置环境 | 小规模测试，学习使用 |
| **Docker部署** | 环境一致，易于迁移 | 需要学习Docker | 生产环境，团队协作 |
| **云服务商** | 稳定可靠，自动备份 | 成本较高 | 商业项目，长期使用 |

## 🔧 方案一：直接部署到 Linux 服务器

### 1. 准备服务器
推荐配置：
- **操作系统**: Ubuntu 20.04 LTS
- **CPU**: 2核心
- **内存**: 4GB
- **存储**: 40GB SSD
- **网络**: 5Mbps+

### 2. 同步代码
在 Windows 上运行 PowerShell：

```powershell
# 方式1: 使用同步脚本
.\deploy\sync_to_server.ps1 -ServerIP "your-server-ip" -Username "ubuntu" -KeyPath "path\to\your\key.pem"

# 方式2: 手动上传
scp -r crawler_system ubuntu@your-server-ip:~/
```

### 3. 服务器端部署
连接到服务器后：

```bash
# 进入项目目录
cd ~/penetration-crawler

# 运行自动部署脚本
chmod +x deploy/setup_server.sh
./deploy/setup_server.sh

# 激活虚拟环境
source venv/bin/activate

# 运行测试
python demo.py
```

## 🐳 方案二：Docker 容器化部署

### 1. 安装 Docker
```bash
# Ubuntu/Debian
curl -fsSL https://get.docker.com -o get-docker.sh
sudo sh get-docker.sh
sudo usermod -aG docker $USER

# 安装 Docker Compose
sudo curl -L "https://github.com/docker/compose/releases/download/v2.20.0/docker-compose-$(uname -s)-$(uname -m)" -o /usr/local/bin/docker-compose
sudo chmod +x /usr/local/bin/docker-compose
```

### 2. 构建和运行
```bash
# 克隆代码
git clone <your-repo-url>
cd penetration-crawler

# 构建镜像
docker build -f deploy/Dockerfile -t penetration-crawler .

# 运行容器
docker run -d \
  --name crawler-system \
  -v $(pwd)/data:/app/data \
  -v $(pwd)/logs:/app/logs \
  -p 8080:8080 \
  penetration-crawler

# 或使用 Docker Compose
docker-compose -f deploy/docker-compose.yml up -d
```

### 3. 管理容器
```bash
# 查看日志
docker logs crawler-system

# 进入容器
docker exec -it crawler-system bash

# 停止容器
docker stop crawler-system

# 重启服务
docker-compose -f deploy/docker-compose.yml restart
```

## ☁️ 方案三：云服务商部署

### 阿里云 ECS 部署
1. **创建 ECS 实例**
   - 选择 Ubuntu 20.04
   - 配置安全组（开放 22, 8080 端口）
   - 绑定弹性IP

2. **一键部署**
```bash
# 连接到ECS
ssh root@your-ecs-ip

# 下载部署脚本
wget https://raw.githubusercontent.com/your-repo/penetration-crawler/main/deploy/setup_server.sh
chmod +x setup_server.sh
./setup_server.sh https://github.com/your-repo/penetration-crawler.git
```

### 腾讯云 CVM 部署
```bash
# 类似阿里云，替换为腾讯云的实例IP
ssh ubuntu@your-cvm-ip
wget https://raw.githubusercontent.com/your-repo/penetration-crawler/main/deploy/setup_server.sh
chmod +x setup_server.sh
./setup_server.sh
```

### AWS EC2 部署
```bash
# 使用 .pem 密钥连接
ssh -i "your-key.pem" ubuntu@your-ec2-ip
curl -O https://raw.githubusercontent.com/your-repo/penetration-crawler/main/deploy/setup_server.sh
chmod +x setup_server.sh
./setup_server.sh
```

## 🔧 高级配置

### 1. 配置反向代理 (Nginx)
```nginx
# /etc/nginx/sites-available/crawler
server {
    listen 80;
    server_name your-domain.com;
    
    location / {
        proxy_pass http://localhost:8080;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    }
}
```

### 2. 配置 SSL 证书
```bash
# 使用 Let's Encrypt
sudo apt install certbot python3-certbot-nginx
sudo certbot --nginx -d your-domain.com
```

### 3. 配置系统服务
```bash
# 将爬虫配置为系统服务
sudo cp /tmp/crawler-system.service /etc/systemd/system/
sudo systemctl enable crawler-system
sudo systemctl start crawler-system
sudo systemctl status crawler-system
```

### 4. 配置日志轮转
```bash
# /etc/logrotate.d/crawler-system
/home/ubuntu/penetration-crawler/logs/*.log {
    daily
    missingok
    rotate 30
    compress
    delaycompress
    notifempty
    copytruncate
}
```

## 📊 监控和维护

### 1. 系统监控
```bash
# 安装监控工具
sudo apt install htop iotop nethogs

# 查看资源使用
htop                    # CPU和内存
iotop                   # 磁盘I/O
nethogs                 # 网络使用
du -sh logs/            # 日志大小
```

### 2. 性能优化
```bash
# 增加文件描述符限制
echo "* soft nofile 65536" >> /etc/security/limits.conf
echo "* hard nofile 65536" >> /etc/security/limits.conf

# 优化网络参数
echo "net.core.rmem_max = 134217728" >> /etc/sysctl.conf
echo "net.core.wmem_max = 134217728" >> /etc/sysctl.conf
sysctl -p
```

### 3. 定期维护
```bash
#!/bin/bash
# 定期维护脚本 (crontab: 0 2 * * 0)

# 清理旧日志
find ~/penetration-crawler/logs -name "*.log" -mtime +30 -delete

# 清理缓存
rm -rf ~/penetration-crawler/data/cache/*

# 更新系统
sudo apt update && sudo apt upgrade -y

# 重启服务
sudo systemctl restart crawler-system
```

## 🔒 安全配置

### 1. 防火墙配置
```bash
# 配置 UFW 防火墙
sudo ufw default deny incoming
sudo ufw default allow outgoing
sudo ufw allow ssh
sudo ufw allow 8080/tcp
sudo ufw enable
```

### 2. SSH 安全加固
```bash
# 编辑 SSH 配置
sudo vim /etc/ssh/sshd_config

# 建议修改：
# Port 2222                    # 更改SSH端口
# PermitRootLogin no           # 禁止root登录
# PasswordAuthentication no    # 禁用密码登录
# MaxAuthTries 3               # 限制登录尝试次数

sudo systemctl restart ssh
```

### 3. 系统安全
```bash
# 安装 fail2ban
sudo apt install fail2ban

# 配置自动封锁恶意IP
sudo cp /etc/fail2ban/jail.conf /etc/fail2ban/jail.local
sudo systemctl enable fail2ban
sudo systemctl start fail2ban
```

## 🚨 故障排除

### 常见问题解决

#### 1. 权限问题
```bash
# 修复文件权限
sudo chown -R ubuntu:ubuntu ~/penetration-crawler
chmod +x ~/penetration-crawler/run_crawler.sh
```

#### 2. 依赖安装失败
```bash
# 使用国内镜像源
pip install -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple/
```

#### 3. Chrome/ChromeDriver 问题
```bash
# 重新安装 Chrome 和 ChromeDriver
sudo apt remove google-chrome-stable
sudo apt autoremove
# 然后重新运行部署脚本
```

#### 4. 内存不足
```bash
# 创建交换文件
sudo fallocate -l 2G /swapfile
sudo chmod 600 /swapfile
sudo mkswap /swapfile
sudo swapon /swapfile
echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab
```

## 📞 技术支持

如遇到部署问题，请：

1. 检查服务器配置是否满足要求
2. 查看部署日志: `tail -f logs/setup.log`
3. 检查系统资源: `htop`, `df -h`
4. 查看服务状态: `systemctl status crawler-system`
5. 提交 Issue 到项目仓库

---

**⚠️ 重要提醒**: 
- 确保在授权的测试环境中部署
- 定期备份重要数据
- 遵守服务器提供商的使用条款
- 注意保护服务器安全