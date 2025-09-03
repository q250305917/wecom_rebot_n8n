#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
数据模型定义
定义请求和响应的数据结构
"""

from pydantic import BaseModel, Field
from typing import Optional, Dict, Any, List
from datetime import datetime


class WeChatVerifyRequest(BaseModel):
    """企业微信URL验证请求模型"""
    msg_signature: str = Field(..., description="消息签名")
    timestamp: str = Field(..., description="时间戳")
    nonce: str = Field(..., description="随机数")
    echostr: str = Field(..., description="加密的随机字符串")


class WeChatMessageRequest(BaseModel):
    """企业微信消息请求模型"""
    msg_signature: str = Field(..., description="消息签名")
    timestamp: str = Field(..., description="时间戳")
    nonce: str = Field(..., description="随机数")


class WeChatMessage(BaseModel):
    """企业微信消息内容模型"""
    to_user_name: Optional[str] = Field(None, description="接收方")
    from_user_name: Optional[str] = Field(None, description="发送方")
    create_time: Optional[int] = Field(None, description="创建时间")
    msg_type: Optional[str] = Field(None, description="消息类型")
    content: Optional[str] = Field(None, description="消息内容")
    msg_id: Optional[str] = Field(None, description="消息ID")
    agent_id: Optional[str] = Field(None, description="应用ID")
    
    # 群聊相关字段
    chat_id: Optional[str] = Field(None, description="群聊ID")
    chat_type: Optional[str] = Field(None, description="聊天类型")
    
    # 事件相关字段
    event: Optional[str] = Field(None, description="事件类型")
    event_key: Optional[str] = Field(None, description="事件KEY")
    
    # 图片消息
    pic_url: Optional[str] = Field(None, description="图片链接")
    media_id: Optional[str] = Field(None, description="媒体ID")
    
    # 语音消息
    format: Optional[str] = Field(None, description="语音格式")
    
    # 视频消息
    thumb_media_id: Optional[str] = Field(None, description="视频消息缩略图的媒体ID")
    
    # 位置消息
    location_x: Optional[float] = Field(None, description="地理位置纬度")
    location_y: Optional[float] = Field(None, description="地理位置经度")
    scale: Optional[int] = Field(None, description="地图缩放大小")
    label: Optional[str] = Field(None, description="地理位置信息")
    
    # 链接消息
    title: Optional[str] = Field(None, description="消息标题")
    description: Optional[str] = Field(None, description="消息描述")
    url: Optional[str] = Field(None, description="消息链接")
    
    # 原始XML数据
    raw_xml: Optional[str] = Field(None, description="原始XML数据")


class N8NWebhookPayload(BaseModel):
    """N8N Webhook请求载荷"""
    message: WeChatMessage = Field(..., description="微信消息")
    metadata: Dict[str, Any] = Field(default_factory=dict, description="元数据")
    timestamp: str = Field(default_factory=lambda: datetime.now().isoformat(), description="时间戳")
    source: str = Field(default="wework", description="消息来源")
    raw_data: Optional[Dict[str, str]] = Field(None, description="原始解密数据")  # 新增字段


class N8NCallbackRequest(BaseModel):
    """N8N回调请求模型"""
    success: bool = Field(..., description="处理是否成功")
    message_id: Optional[str] = Field(None, description="原始消息ID")
    result: Optional[Dict[str, Any]] = Field(None, description="处理结果")
    error: Optional[str] = Field(None, description="错误信息")
    response_type: str = Field(default="text", description="响应类型: text/markdown/image/file")
    response_content: str = Field(..., description="响应内容")
    to_user: Optional[str] = Field(None, description="接收用户")
    metadata: Optional[Dict[str, Any]] = Field(None, description="附加元数据")


class WeChatTextResponse(BaseModel):
    """企业微信文本响应模型"""
    to_user: str = Field(..., description="接收用户")
    content: str = Field(..., description="文本内容")
    msg_type: str = Field(default="text", description="消息类型")


class WeChatMarkdownResponse(BaseModel):
    """企业微信Markdown响应模型"""
    to_user: str = Field(..., description="接收用户") 
    content: str = Field(..., description="Markdown内容")
    msg_type: str = Field(default="markdown", description="消息类型")


class WeChatImageResponse(BaseModel):
    """企业微信图片响应模型"""
    to_user: str = Field(..., description="接收用户")
    media_id: str = Field(..., description="图片媒体ID")
    msg_type: str = Field(default="image", description="消息类型")


class WeChatFileResponse(BaseModel):
    """企业微信文件响应模型"""
    to_user: str = Field(..., description="接收用户")
    media_id: str = Field(..., description="文件媒体ID")
    msg_type: str = Field(default="file", description="消息类型")


class APIResponse(BaseModel):
    """统一API响应模型"""
    code: int = Field(default=0, description="状态码，0表示成功")
    message: str = Field(default="success", description="响应消息")
    data: Optional[Any] = Field(None, description="响应数据")
    timestamp: datetime = Field(default_factory=datetime.now, description="响应时间")


class HealthCheckResponse(BaseModel):
    """健康检查响应模型"""
    status: str = Field(default="healthy", description="服务状态")
    version: str = Field(..., description="版本号")
    uptime: float = Field(..., description="运行时间（秒）")
    timestamp: datetime = Field(default_factory=datetime.now, description="检查时间")
    services: Dict[str, bool] = Field(default_factory=dict, description="各服务状态")


class ErrorResponse(BaseModel):
    """错误响应模型"""
    code: int = Field(..., description="错误码")
    message: str = Field(..., description="错误消息")
    detail: Optional[str] = Field(None, description="错误详情")
    timestamp: datetime = Field(default_factory=datetime.now, description="错误时间")
    request_id: Optional[str] = Field(None, description="请求ID")


class MessageQueueItem(BaseModel):
    """消息队列项"""
    id: str = Field(..., description="消息ID")
    type: str = Field(..., description="消息类型")
    payload: Dict[str, Any] = Field(..., description="消息载荷")
    retry_count: int = Field(default=0, description="重试次数")
    created_at: datetime = Field(default_factory=datetime.now, description="创建时间")
    processed_at: Optional[datetime] = Field(None, description="处理时间")
    status: str = Field(default="pending", description="状态: pending/processing/success/failed")