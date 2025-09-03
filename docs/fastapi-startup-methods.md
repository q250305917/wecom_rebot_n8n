# FastAPI 应用启动方式完全指南

## 目录
- [开发环境启动方式](#开发环境启动方式)
- [生产环境启动方式](#生产环境启动方式)
- [进程管理工具](#进程管理工具)
- [容器化部署](#容器化部署)
- [临时运行方式](#临时运行方式)
- [自动化脚本](#自动化脚本)

---

## 开发环境启动方式

### 1. Python 直接运行
```bash
# 最简单的启动方式
python src/main.py

# 激活虚拟环境后运行
source venv/bin/activate  # Linux/Mac
venv\Scripts\activate     # Windows
python src/main.py
```

### 2. Uvicorn 命令行启动
```bash
# 基础启动
uvicorn src.main:app

# 指定端口和主机
uvicorn src.main:app --host 0.0.0.0 --port 8000

# 开启热重载（文件修改自动重启）
uvicorn src.main:app --reload

# 指定重载目录
uvicorn src.main:app --reload --reload-dir src

# 调试模式
uvicorn src.main:app --reload --log-level debug
```

### 3. FastAPI CLI（新版本支持）
```bash
# FastAPI 0.109.0+ 版本支持
fastapi dev src/main.py        # 开发模式，自动重载
fastapi run src/main.py        # 生产模式
```

### 4. Python 模块方式
```bash
# 作为模块运行 uvicorn
python -m uvicorn src.main:app --reload

# 使用 hypercorn
python -m hypercorn src.main:app --reload
```

---

## 生产环境启动方式

### 5. Gunicorn + Uvicorn Workers
```bash
# 多进程处理，推荐生产环境使用
gunicorn src.main:app -w 4 -k uvicorn.workers.UvicornWorker

# 完整配置示例
gunicorn src.main:app \
    --workers 4 \
    --worker-class uvicorn.workers.UvicornWorker \
    --bind 0.0.0.0:8000 \
    --access-logfile - \
    --error-logfile - \
    --log-level info

# 后台守护进程模式
gunicorn src.main:app \
    -w 4 \
    -k uvicorn.workers.UvicornWorker \
    --daemon \
    --pid /var/run/gunicorn.pid
```

### 6. Hypercorn（支持 HTTP/2）
```bash
# 基础启动
hypercorn src.main:app

# 指定配置
hypercorn src.main:app --bind 0.0.0.0:8000

# HTTP/2 支持
hypercorn src.main:app --bind 0.0.0.0:8000 --h2

# 配置文件方式
hypercorn --config hypercorn.toml src.main:app
```

### 7. Daphne（Django Channels 的 ASGI 服务器）
```bash
# 基础启动
daphne -b 0.0.0.0 -p 8000 src.main:app

# Unix socket
daphne -u /tmp/daphne.sock src.main:app

# 带 SSL
daphne -b 0.0.0.0 -p 8443 \
    --tls-cert /path/to/cert.pem \
    --tls-key /path/to/key.pem \
    src.main:app
```

### 8. Waitress（Windows 友好）
```python
# serve.py
from waitress import serve
from src.main import app

if __name__ == "__main__":
    serve(app, host='0.0.0.0', port=8000, threads=4)
```
```bash
# 运行
python serve.py
```

---

## 进程管理工具

### 9. Systemd 服务（Linux）
```ini
# /etc/systemd/system/fastapi.service
[Unit]
Description=FastAPI Application
After=network.target

[Service]
Type=simple
User=www-data
Group=www-data
WorkingDirectory=/path/to/project
Environment="PATH=/path/to/venv/bin"
ExecStart=/path/to/venv/bin/uvicorn src.main:app --host 0.0.0.0 --port 8000
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
```
```bash
# 管理命令
sudo systemctl daemon-reload
sudo systemctl start fastapi
sudo systemctl enable fastapi  # 开机自启
sudo systemctl status fastapi
```

### 10. Supervisor
```ini
# /etc/supervisor/conf.d/fastapi.conf
[program:fastapi]
command=/path/to/venv/bin/uvicorn src.main:app --host 0.0.0.0 --port 8000
directory=/path/to/project
user=www-data
autostart=true
autorestart=true
redirect_stderr=true
stdout_logfile=/var/log/fastapi/app.log
environment=PATH="/path/to/venv/bin",PYTHONPATH="/path/to/project"
```
```bash
# 管理命令
sudo supervisorctl reread
sudo supervisorctl update
sudo supervisorctl start fastapi
```

### 11. PM2（Node.js 进程管理器）
```bash
# 安装 PM2
npm install -g pm2

# 直接启动
pm2 start "uvicorn src.main:app --host 0.0.0.0 --port 8000" --name fastapi-app

# 使用配置文件 ecosystem.config.js
module.exports = {
  apps: [{
    name: 'fastapi-app',
    script: 'uvicorn',
    args: 'src.main:app --host 0.0.0.0 --port 8000',
    interpreter: '/path/to/venv/bin/python',
    cwd: '/path/to/project',
    instances: 4,
    exec_mode: 'cluster',
    env: {
      NODE_ENV: 'production'
    }
  }]
}

# 启动
pm2 start ecosystem.config.js
pm2 save        # 保存当前进程列表
pm2 startup     # 设置开机自启
```

### 12. Circus
```ini
# circus.ini
[circus]
check_delay = 5
endpoint = tcp://127.0.0.1:5555
pubsub_endpoint = tcp://127.0.0.1:5556

[watcher:fastapi]
cmd = uvicorn src.main:app --host 0.0.0.0 --port 8000
working_dir = /path/to/project
virtualenv = /path/to/venv
copy_env = True
numprocesses = 4
```
```bash
# 启动
circusd circus.ini
```

---

## 容器化部署

### 13. Docker
```dockerfile
# Dockerfile
FROM python:3.12-slim

WORKDIR /app

# 安装依赖
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# 复制应用代码
COPY . .

# 运行应用
CMD ["uvicorn", "src.main:app", "--host", "0.0.0.0", "--port", "8000"]

# 或使用 gunicorn（生产环境）
# CMD ["gunicorn", "src.main:app", "-w", "4", "-k", "uvicorn.workers.UvicornWorker", "--bind", "0.0.0.0:8000"]
```
```bash
# 构建和运行
docker build -t fastapi-app .
docker run -d -p 8000:8000 --name myapp fastapi-app

# 使用 docker-compose
```
```yaml
# docker-compose.yml
version: '3.8'

services:
  web:
    build: .
    ports:
      - "8000:8000"
    environment:
      - ENV=production
    volumes:
      - ./logs:/app/logs
    restart: unless-stopped
```

### 14. Kubernetes
```yaml
# deployment.yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: fastapi-app
spec:
  replicas: 3
  selector:
    matchLabels:
      app: fastapi
  template:
    metadata:
      labels:
        app: fastapi
    spec:
      containers:
      - name: app
        image: fastapi-app:latest
        ports:
        - containerPort: 8000
        env:
        - name: ENV
          value: "production"
        resources:
          requests:
            memory: "256Mi"
            cpu: "250m"
          limits:
            memory: "512Mi"
            cpu: "500m"
---
apiVersion: v1
kind: Service
metadata:
  name: fastapi-service
spec:
  selector:
    app: fastapi
  ports:
    - protocol: TCP
      port: 80
      targetPort: 8000
  type: LoadBalancer
```

---

## 临时运行方式

### 15. Nohup 后台运行
```bash
# 后台运行并输出日志
nohup uvicorn src.main:app --host 0.0.0.0 --port 8000 > app.log 2>&1 &

# 查看进程
ps aux | grep uvicorn

# 停止进程
kill $(ps aux | grep 'uvicorn src.main:app' | grep -v grep | awk '{print $2}')
```

### 16. Screen 会话
```bash
# 创建新会话
screen -S fastapi

# 在会话中启动应用
uvicorn src.main:app --reload

# 分离会话：Ctrl+A 然后按 D

# 列出所有会话
screen -ls

# 重新连接会话
screen -r fastapi

# 终止会话
screen -X -S fastapi quit
```

### 17. Tmux 会话
```bash
# 创建新会话
tmux new -s fastapi

# 启动应用
uvicorn src.main:app --reload

# 分离会话：Ctrl+B 然后按 D

# 列出会话
tmux ls

# 重新连接
tmux attach -t fastapi

# 终止会话
tmux kill-session -t fastapi
```

### 18. 使用 & 和 disown
```bash
# 后台运行
uvicorn src.main:app --host 0.0.0.0 --port 8000 &

# 脱离终端（关闭终端后继续运行）
disown

# 或者一行命令
uvicorn src.main:app --host 0.0.0.0 --port 8000 & disown
```

---

## 自动化脚本

### 19. Shell 脚本
```bash
#!/bin/bash
# start.sh

# 设置环境变量
export PYTHONPATH="${PYTHONPATH}:$(pwd)"
export ENV="production"

# 激活虚拟环境
source venv/bin/activate

# 创建日志目录
mkdir -p logs

# 检查端口是否被占用
if lsof -Pi :8000 -sTCP:LISTEN -t >/dev/null ; then
    echo "Port 8000 is already in use"
    exit 1
fi

# 启动应用
exec uvicorn src.main:app \
    --host 0.0.0.0 \
    --port 8000 \
    --workers 4 \
    --log-config logging.yaml
```

### 20. Makefile
```makefile
# Makefile
.PHONY: help run dev prod test clean

help:
	@echo "Available commands:"
	@echo "  make dev    - Run in development mode with reload"
	@echo "  make prod   - Run in production mode"
	@echo "  make test   - Run tests"
	@echo "  make clean  - Clean cache files"

dev:
	source venv/bin/activate && uvicorn src.main:app --reload --host 0.0.0.0 --port 8000

prod:
	source venv/bin/activate && gunicorn src.main:app \
		-w 4 \
		-k uvicorn.workers.UvicornWorker \
		--bind 0.0.0.0:8000 \
		--access-logfile logs/access.log \
		--error-logfile logs/error.log

test:
	source venv/bin/activate && pytest tests/

clean:
	find . -type d -name __pycache__ -exec rm -rf {} +
	find . -type f -name "*.pyc" -delete
```

### 21. Python 启动脚本
```python
#!/usr/bin/env python
# run.py
import uvicorn
import multiprocessing
from src.main import app

if __name__ == "__main__":
    # 获取 CPU 核心数
    workers = multiprocessing.cpu_count()
    
    # 配置选项
    config = uvicorn.Config(
        app=app,
        host="0.0.0.0",
        port=8000,
        reload=False,
        workers=workers,
        log_level="info",
        access_log=True
    )
    
    # 启动服务器
    server = uvicorn.Server(config)
    server.run()
```

### 22. Poetry 脚本
```toml
# pyproject.toml
[tool.poetry.scripts]
dev = "scripts:run_dev"
prod = "scripts:run_prod"
test = "pytest:main"

# scripts.py
def run_dev():
    import uvicorn
    uvicorn.run("src.main:app", host="0.0.0.0", port=8000, reload=True)

def run_prod():
    import uvicorn
    uvicorn.run("src.main:app", host="0.0.0.0", port=8000, workers=4)
```
```bash
# 运行
poetry run dev   # 开发模式
poetry run prod  # 生产模式
```

### 23. NGINX Unit 配置
```json
{
    "listeners": {
        "*:8000": {
            "pass": "applications/fastapi"
        }
    },
    "applications": {
        "fastapi": {
            "type": "python 3.12",
            "path": "/path/to/project",
            "home": "/path/to/venv",
            "module": "src.main",
            "callable": "app",
            "threads": 4,
            "processes": {
                "max": 4,
                "spare": 2,
                "idle_timeout": 20
            }
        }
    }
}
```

---

## 最佳实践建议

### 环境选择指南

| 环境 | 推荐方式 | 原因 |
|------|---------|------|
| **本地开发** | `uvicorn --reload` 或 `fastapi dev` | 支持热重载，便于调试 |
| **测试环境** | Docker 或 docker-compose | 环境一致性，易于部署 |
| **生产环境** | Gunicorn + Uvicorn Workers | 多进程处理，性能优异 |
| **Windows 生产** | Waitress 或 IIS | Windows 原生支持好 |
| **微服务** | Kubernetes | 易于扩展和管理 |
| **小型项目** | Systemd 或 Supervisor | 简单可靠 |

### 性能优化建议

1. **工作进程数**: 通常设置为 CPU 核心数的 2-4 倍
2. **连接池**: 使用连接池管理数据库连接
3. **异步处理**: 充分利用 FastAPI 的异步特性
4. **反向代理**: 在生产环境使用 Nginx 或 Apache 作为反向代理
5. **监控**: 集成 Prometheus、Grafana 等监控工具

### 安全建议

1. **HTTPS**: 生产环境必须使用 HTTPS
2. **防火墙**: 限制不必要的端口访问
3. **环境变量**: 敏感信息使用环境变量管理
4. **日志**: 合理配置日志级别和轮转策略
5. **更新**: 定期更新依赖包和系统补丁

---

## 常见问题排查

### 端口被占用
```bash
# 查看端口占用
lsof -i :8000  # Mac/Linux
netstat -ano | findstr :8000  # Windows

# 终止占用进程
kill -9 <PID>  # Mac/Linux
taskkill /PID <PID> /F  # Windows
```

### 权限问题
```bash
# 确保有执行权限
chmod +x start.sh

# 使用非特权端口（>1024）
uvicorn src.main:app --port 8080
```

### 模块导入错误
```bash
# 设置 PYTHONPATH
export PYTHONPATH="${PYTHONPATH}:$(pwd)"

# 或在启动命令中指定
PYTHONPATH=. uvicorn src.main:app
```

---

## 总结

选择合适的启动方式取决于：
- **开发阶段**: 开发、测试、生产
- **操作系统**: Linux、Windows、macOS
- **部署规模**: 单机、集群、云原生
- **团队熟悉度**: 选择团队熟悉的工具栈
- **特殊需求**: HTTP/2、WebSocket、SSL 等

记住：没有最好的方式，只有最适合的方式。