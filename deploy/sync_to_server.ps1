# 代码同步脚本 - Windows 到 Linux 服务器

# PowerShell 版本
param(
    [Parameter(Mandatory=$true)]
    [string]$ServerIP,
    
    [Parameter(Mandatory=$true)]
    [string]$Username,
    
    [string]$KeyPath = "",
    
    [string]$ProjectPath = "."
)

Write-Host "🚀 开始同步代码到服务器..." -ForegroundColor Green

# 检查是否安装了 rsync (通过 WSL 或 Git Bash)
$rsyncAvailable = $false

# 尝试使用 WSL 的 rsync
try {
    wsl rsync --version > $null 2>&1
    $rsyncAvailable = $true
    $rsyncCmd = "wsl rsync"
    Write-Host "✅ 找到 WSL rsync" -ForegroundColor Green
} catch {
    # 尝试使用 Git Bash 的 rsync
    try {
        & "C:\Program Files\Git\usr\bin\rsync.exe" --version > $null 2>&1
        $rsyncAvailable = $true
        $rsyncCmd = "C:\Program Files\Git\usr\bin\rsync.exe"
        Write-Host "✅ 找到 Git Bash rsync" -ForegroundColor Green
    } catch {
        Write-Host "❌ 未找到 rsync，将使用 SCP 方式" -ForegroundColor Yellow
    }
}

# 构建 SSH 连接参数
$sshParams = ""
if ($KeyPath -ne "") {
    $sshParams = "-i `"$KeyPath`""
}

$serverAddress = "$Username@$ServerIP"
$remotePath = "~/penetration-crawler/"

if ($rsyncAvailable) {
    # 使用 rsync 同步（推荐）
    Write-Host "📦 使用 rsync 同步代码..." -ForegroundColor Blue
    
    $excludeFile = Join-Path $ProjectPath ".rsyncignore"
    
    # 创建排除文件
    @"
__pycache__/
*.pyc
*.pyo
*.pyd
.Python
env/
venv/
.venv/
.env
.git/
.pytest_cache/
.coverage
htmlcov/
.tox/
.cache
nosetests.xml
coverage.xml
*.log
logs/
data/
*.db
*.sqlite
.DS_Store
Thumbs.db
node_modules/
"@ | Out-File -FilePath $excludeFile -Encoding UTF8

    # 执行 rsync 同步
    $rsyncCommand = "$rsyncCmd -avz --progress --delete --exclude-from=`"$excludeFile`" `"$ProjectPath/`" $serverAddress`:$remotePath"
    
    if ($KeyPath -ne "") {
        $rsyncCommand = "$rsyncCmd -avz --progress --delete -e `"ssh $sshParams`" --exclude-from=`"$excludeFile`" `"$ProjectPath/`" $serverAddress`:$remotePath"
    }
    
    Write-Host "执行命令: $rsyncCommand" -ForegroundColor Gray
    Invoke-Expression $rsyncCommand
    
} else {
    # 使用 SCP 方式（备选）
    Write-Host "📦 使用 SCP 同步代码..." -ForegroundColor Blue
    
    # 创建临时压缩包
    $tempZip = Join-Path $env:TEMP "crawler_system.zip"
    
    # 压缩项目文件（排除不必要的文件）
    Add-Type -AssemblyName System.IO.Compression.FileSystem
    
    if (Test-Path $tempZip) { Remove-Item $tempZip -Force }
    
    Write-Host "📦 创建压缩包..." -ForegroundColor Blue
    Compress-Archive -Path "$ProjectPath\*" -DestinationPath $tempZip -Force
    
    # 上传到服务器
    Write-Host "📤 上传到服务器..." -ForegroundColor Blue
    
    if ($KeyPath -ne "") {
        scp -i "$KeyPath" "$tempZip" "$serverAddress`:~/crawler_system.zip"
    } else {
        scp "$tempZip" "$serverAddress`:~/crawler_system.zip"
    }
    
    # 在服务器上解压
    Write-Host "📦 在服务器上解压..." -ForegroundColor Blue
    
    $sshCommand = @"
mkdir -p ~/penetration-crawler && 
cd ~/penetration-crawler && 
unzip -o ~/crawler_system.zip && 
rm ~/crawler_system.zip &&
chmod +x deploy/setup_server.sh
"@
    
    if ($KeyPath -ne "") {
        ssh -i "$KeyPath" "$serverAddress" "$sshCommand"
    } else {
        ssh "$serverAddress" "$sshCommand"
    }
    
    # 清理临时文件
    Remove-Item $tempZip -Force
}

Write-Host "✅ 代码同步完成！" -ForegroundColor Green
Write-Host ""
Write-Host "📖 下一步操作:" -ForegroundColor Yellow
Write-Host "1. 连接到服务器: ssh $sshParams $serverAddress" -ForegroundColor White
Write-Host "2. 进入项目目录: cd ~/penetration-crawler" -ForegroundColor White
Write-Host "3. 运行部署脚本: chmod +x deploy/setup_server.sh && ./deploy/setup_server.sh" -ForegroundColor White
Write-Host "4. 激活环境: source venv/bin/activate" -ForegroundColor White
Write-Host "5. 运行演示: python demo.py" -ForegroundColor White