#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
FastAPI主应用入口
企业微信消息转发系统
"""

import logging
import sys
from pathlib import Path
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
import uvicorn

# 添加项目根目录到Python路径
sys.path.append(str(Path(__file__).parent.parent))

from src.api.routes import router
from src.core.config import settings, validate_config
from src.models.schemas import ErrorResponse

# 创建日志目录
if settings.log_file:
    log_dir = Path(settings.log_file).parent
    log_dir.mkdir(parents=True, exist_ok=True)

# 配置日志
handlers = [logging.StreamHandler()]
if settings.log_file:
    handlers.append(logging.FileHandler(settings.log_file))

logging.basicConfig(
    level=getattr(logging, settings.log_level.upper()),
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=handlers
)

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    应用生命周期管理
    """
    # 启动时执行
    logger.info(f"启动 {settings.app_name} v{settings.app_version}")
    
    try:
        # 验证配置
        validate_config()
        logger.info("配置验证成功")
    except Exception as e:
        logger.error(f"配置验证失败: {e}")
        raise
    
    # 初始化其他资源（如数据库连接等）
    logger.info("系统初始化完成")
    
    yield
    
    # 关闭时执行
    logger.info("正在关闭应用...")
    # 清理资源
    logger.info("应用已关闭")


# 创建FastAPI应用
app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description="基于FastAPI的企业微信消息转发系统，支持与N8N工作流集成",
    lifespan=lifespan,
    debug=settings.debug
)

# 配置CORS
if settings.enable_cors:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    logger.info(f"CORS已启用，允许的源: {settings.cors_origins}")


# 全局异常处理
@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    """
    全局异常处理器
    
    Args:
        request: 请求对象
        exc: 异常对象
        
    Returns:
        错误响应
    """
    logger.error(f"未处理的异常: {exc}", exc_info=True)
    
    error_response = ErrorResponse(
        code=500,
        message="服务器内部错误",
        detail=str(exc) if settings.debug else "请联系管理员",
        request_id=request.headers.get("X-Request-ID")
    )
    
    return JSONResponse(
        status_code=500,
        content=error_response.dict()
    )


# 请求日志中间件
@app.middleware("http")
async def log_requests(request: Request, call_next):
    """
    记录所有请求的中间件
    
    Args:
        request: 请求对象
        call_next: 下一个中间件或路由处理函数
        
    Returns:
        响应对象
    """
    # 记录请求信息
    logger.info(f"收到请求: {request.method} {request.url.path}")
    
    # 处理请求
    response = await call_next(request)
    
    # 记录响应信息
    logger.info(f"响应状态: {response.status_code}")
    
    return response


# 注册路由
app.include_router(router, tags=["API"])

# 添加首页路由
@app.get("/", tags=["Home"])
async def home():
    """
    首页
    
    Returns:
        欢迎信息
    """
    return {
        "name": settings.app_name,
        "version": settings.app_version,
        "status": "running",
        "docs": "/docs",
        "redoc": "/redoc"
    }


def run():
    """
    运行应用
    """
    logger.info(f"正在启动服务器: {settings.host}:{settings.port}")
    
    uvicorn.run(
        "src.main:app",
        host=settings.host,
        port=settings.port,
        reload=settings.debug,
        log_level=settings.log_level.lower()
    )


if __name__ == "__main__":
    run()