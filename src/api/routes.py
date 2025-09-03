#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
API路由定义
定义所有的API端点
"""

import logging
from time import sleep

from fastapi import APIRouter, Query, HTTPException, Request, Response
import time

from src.models.schemas import (
    APIResponse,
    N8NCallbackRequest,
    HealthCheckResponse
)
from src.services.wework_service import WeWorkService
from src.core.config import settings

# 配置日志
logger = logging.getLogger(__name__)

# 创建路由器
router = APIRouter()

# 记录服务启动时间
service_start_time = time.time()


@router.get("/health", response_model=HealthCheckResponse)
async def health_check():
    """
    健康检查接口
    
    Returns:
        健康状态信息
    """
    uptime = time.time() - service_start_time
    
    # 检查各服务状态
    services_status = {
        "wework": True,  # 企业微信服务
        "n8n": True,     # N8N服务（可以实际ping一下）
    }
    
    return HealthCheckResponse(
        status="healthy",
        version=settings.app_version,
        uptime=uptime,
        services=services_status
    )


@router.get("/enWeChat/enWeChatManage/intelRobotCallback")
async def verify_wework_url(
    msg_signature: str = Query(..., description="消息签名"),
    timestamp: str = Query(..., description="时间戳"),
    nonce: str = Query(..., description="随机数"),
    echostr: str = Query(..., description="加密的随机字符串")
):
    """
    企业微信URL验证接口
    
    Args:
        msg_signature: 消息签名
        timestamp: 时间戳
        nonce: 随机数
        echostr: 加密的随机字符串
        
    Returns:
        解密后的echostr
    """
    logger.info(f"收到URL验证请求: msg_signature={msg_signature}, timestamp={timestamp}, nonce={nonce}")
    
    async with WeWorkService() as service:
        success, result = service.verify_url(msg_signature, timestamp, nonce, echostr)
        
        if success:
            logger.info("URL验证成功")
            # 企业微信要求直接返回解密后的echostr，不需要JSON封装
            return Response(content=result, media_type="text/plain")
        else:
            logger.error(f"URL验证失败: {result}")
            raise HTTPException(status_code=400, detail=result)


@router.post("/enWeChat/enWeChatManage/intelRobotCallback")
async def receive_wework_message(
    request: Request,
    msg_signature: str = Query(..., description="消息签名"),
    timestamp: str = Query(..., description="时间戳"),
    nonce: str = Query(..., description="随机数")
):
    """
    接收企业微信消息
    
    Args:
        request: HTTP请求对象
        msg_signature: 消息签名
        timestamp: 时间戳
        nonce: 随机数
        
    Returns:
        处理结果或加密的响应消息
    """
    try:
        # 获取请求体
        body = await request.body()
        post_data = body.decode('utf-8')
        
        logger.info(f"收到企业微信消息: msg_signature={msg_signature}, timestamp={timestamp}, nonce={nonce}")
        logger.debug(f"消息体: {post_data}")
        
        async with WeWorkService() as service:
            # 解密消息
            success, message, raw_data = service.decrypt_message(msg_signature, timestamp, nonce, post_data, include_raw_data=True)
            
            if not success:
                logger.error("消息解密失败")
                # 返回空响应，避免企业微信重试
                return Response(content="", media_type="text/plain")
            
            logger.info(f"解密后的原始数据为: {raw_data}")
            logger.info(f"解密消息成功: type={message.msg_type}, from={message.from_user_name}")

            # 转发到N8N处理（包含原始数据）
            forward_success, error_msg = await service.forward_to_n8n(message, raw_data)
            
            # 根据转发结果构建流式回复消息
            if not forward_success:
                logger.error(f"转发到N8N失败: {error_msg}")
                response_content = "⚠️ 消息转发失败，请稍后重试或联系管理员。"
            else:
                # N8N转发成功，返回确认消息
                logger.info("成功转发到N8N，返回流式确认消息")
                response_content = "🚀 您的消息已成功转发到AI工作流处理中，请稍候片刻等待执行结果..."
            
            # 构建智能机器人流式消息回复
            if message.msg_type in ['text', 'image', 'voice', 'video', 'location', 'link']:
                # 构建流式消息结构
                stream_response = service.build_stream_response(
                    content=response_content,
                    finish=True
                )
                
                # 将流式响应转换为JSON字符串
                import json
                response_json = json.dumps(stream_response, ensure_ascii=False)
                logger.info(f"流式消息JSON: {response_json}")
                
                # 使用JSON加密方式加密响应
                encrypt_success, encrypted_msg = service.encrypt_json_message(response_json, nonce, timestamp)
                
                if encrypt_success:
                    return Response(content=encrypted_msg, media_type="application/json")
                else:
                    logger.error("流式消息加密失败")
                    return Response(content="", media_type="text/plain")
            else:
                # 对于事件消息，返回空响应
                return Response(content="", media_type="text/plain")
                
    except Exception as e:
        logger.error(f"处理企业微信消息异常: {e}", exc_info=True)
        # 返回空响应，避免企业微信重试
        return Response(content="", media_type="text/plain")


@router.post("/webhook/n8n/callback", response_model=APIResponse)
async def n8n_callback(callback_data: N8NCallbackRequest):
    """
    N8N处理完成后的回调接口
    
    Args:
        callback_data: N8N回调数据
        
    Returns:
        处理结果
    """
    try:
        logger.info(f"收到N8N回调: success={callback_data.success}, message_id={callback_data.message_id}")
        
        async with WeWorkService() as service:
            # 根据响应类型构建消息
            if callback_data.response_type == "markdown":
                # 发送Markdown消息
                send_success, error_msg = await service.send_to_wework(
                    to_user=callback_data.to_user,
                    content=callback_data.response_content,
                    msg_type="markdown"
                )
            else:
                # 发送文本消息
                send_success, error_msg = await service.send_to_wework(
                    to_user=callback_data.to_user,
                    content=callback_data.response_content,
                    msg_type="text"
                )
            
            if send_success:
                return APIResponse(
                    code=0,
                    message="回调处理成功",
                    data={"message_id": callback_data.message_id}
                )
            else:
                return APIResponse(
                    code=1,
                    message=f"发送消息失败: {error_msg}",
                    data=None
                )
                
    except Exception as e:
        logger.error(f"处理N8N回调异常: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/", response_model=APIResponse)
async def root():
    """
    根路径
    
    Returns:
        欢迎信息
    """
    return APIResponse(
        code=0,
        message="WeWork Flow System is running",
        data={
            "version": settings.app_version,
            "endpoints": [
                "/health - 健康检查",
                "/enWeChat/enWeChatManage/intelRobotCallback - 企业微信回调",
                "/webhook/n8n/callback - N8N回调",
                "/docs - API文档"
            ]
        }
    )