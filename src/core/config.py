#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
配置管理模块
管理所有环境变量和配置参数
"""

from pydantic_settings import BaseSettings
from pydantic import Field, field_validator
from typing import Optional, List, Union
import json

class Settings(BaseSettings):
    """
    应用配置类
    所有配置项都从环境变量或.env文件读取
    环境变量优先级高于.env文件
    """
    
    # 应用基础配置
    app_name: str = Field(
        default="WeWork Flow System",
        description="应用名称"
    )
    app_version: str = Field(
        default="1.0.0",
        description="应用版本"
    )
    debug: bool = Field(
        default=False,
        description="调试模式"
    )
    
    # 服务器配置
    host: str = Field(
        default="0.0.0.0",
        description="服务器主机"
    )
    port: int = Field(
        default=8000,
        description="服务器端口"
    )
    
    # 企业微信配置
    wework_receive_id: Optional[str] = Field(
        default="",
        description="企业微信企业ID"
    )
    wework_bot_id: str = Field(
        default="",  # 从环境变量读取，如果没有配置会使用空字符串
        description="企业微信机器人ID"
    )
    wework_token: str = Field(
        default="",  # 从环境变量读取
        description="企业微信Token"
    )
    wework_encoding_aes_key: str = Field(
        default="",  # 从环境变量读取
        description="企业微信EncodingAESKey"
    )
    wework_callback_url: Optional[str] = Field(
        default="",
        description="企业微信回调URL"
    )
    
    # N8N Webhook配置
    n8n_webhook_url: str = Field(
        default="",  # 从环境变量读取
        description="N8N Webhook URL"
    )
    n8n_timeout: int = Field(
        default=30,
        description="N8N请求超时时间（秒）"
    )
    
    # 日志配置
    log_level: str = Field(
        default="INFO",
        description="日志级别"
    )
    log_file: Optional[str] = Field(
        default="logs/app.log",
        description="日志文件路径"
    )
    
    # 安全配置
    enable_cors: bool = Field(
        default=True,
        description="是否启用CORS"
    )
    cors_origins: Union[List[str], str] = Field(
        default=["*"],
        description="允许的CORS源"
    )
    
    # 数据库配置（可选）
    database_url: Optional[str] = Field(
        default=None,
        description="数据库连接URL"
    )
    
    # Redis配置（可选）
    redis_url: Optional[str] = Field(
        default=None,
        description="Redis连接URL"
    )
    redis_ttl: int = Field(
        default=3600,
        description="Redis缓存过期时间（秒）"
    )
    
    # 重试配置
    max_retries: int = Field(
        default=3,
        description="最大重试次数"
    )
    retry_delay: int = Field(
        default=1,
        description="重试延迟（秒）"
    )
    
    # 消息队列配置（可选）
    enable_message_queue: bool = Field(
        default=False,
        description="是否启用消息队列"
    )
    queue_type: str = Field(
        default="memory",
        description="队列类型：memory/redis/rabbitmq"
    )
    
    @field_validator('cors_origins', mode='before')
    @classmethod
    def parse_cors_origins(cls, v):
        """
        解析CORS源配置
        支持JSON字符串格式和逗号分隔格式
        """
        if isinstance(v, str):
            # 尝试解析JSON格式
            if v.startswith('['):
                try:
                    return json.loads(v)
                except json.JSONDecodeError:
                    pass
            # 逗号分隔格式
            if ',' in v:
                return [origin.strip() for origin in v.split(',')]
            # 单个源
            return [v] if v else ["*"]
        return v or ["*"]
    
    @field_validator('log_level')
    @classmethod
    def validate_log_level(cls, v):
        """验证日志级别"""
        valid_levels = ['DEBUG', 'INFO', 'WARNING', 'ERROR', 'CRITICAL']
        if v.upper() not in valid_levels:
            raise ValueError(f"无效的日志级别: {v}. 必须是: {', '.join(valid_levels)}")
        return v.upper()
    
    @field_validator('port')
    @classmethod
    def validate_port(cls, v):
        """验证端口号"""
        if not 1 <= v <= 65535:
            raise ValueError(f"端口号必须在1-65535之间，当前值: {v}")
        return v
    
    class Config:
        """Pydantic配置"""
        # 从.env文件加载配置
        env_file = ".env"
        env_file_encoding = "utf-8"
        
        # 环境变量设置
        case_sensitive = False  # 不区分大小写
        env_prefix = "APP_"  # 使用APP_前缀，这样会自动映射 APP_WEWORK_BOT_ID -> wework_bot_id
        
        # 允许字段通过环境变量设置
        validate_assignment = True
        
        # 额外的字段处理
        extra = "ignore"  # 忽略未定义的字段


# 创建全局配置实例
settings = Settings()


def get_settings() -> Settings:
    """
    获取配置实例
    
    Returns:
        配置实例
    """
    return settings


def update_settings(**kwargs):
    """
    动态更新配置
    
    Args:
        **kwargs: 要更新的配置项
    """
    global settings
    for key, value in kwargs.items():
        if hasattr(settings, key):
            setattr(settings, key, value)


# 配置验证
def validate_config():
    """
    验证配置是否完整有效
    
    Raises:
        ValueError: 配置无效时抛出异常
    """
    # 验证必要的配置项
    required_fields = [
        'wework_bot_id',
        'wework_token', 
        'wework_encoding_aes_key',
        'n8n_webhook_url'
    ]
    
    for field in required_fields:
        value = getattr(settings, field, None)
        if not value:
            raise ValueError(f"配置项 {field} 不能为空")
    
    # 验证日志级别
    valid_log_levels = ['DEBUG', 'INFO', 'WARNING', 'ERROR', 'CRITICAL']
    if settings.log_level.upper() not in valid_log_levels:
        raise ValueError(f"无效的日志级别: {settings.log_level}")
    
    print(f"配置验证通过 ✓")
    print(f"- 应用名称: {settings.app_name}")
    print(f"- 版本: {settings.app_version}")
    print(f"- 调试模式: {settings.debug}")
    print(f"- 服务地址: {settings.host}:{settings.port}")


if __name__ == "__main__":
    # 测试配置
    validate_config()
    print("\n当前配置:")
    for key, value in settings.model_dump().items():
        if 'key' in key.lower() or 'token' in key.lower():
            # 隐藏敏感信息
            value = value[:4] + "****" if value else None
        print(f"  {key}: {value}")