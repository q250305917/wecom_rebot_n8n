#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
企业微信服务模块
处理企业微信相关的业务逻辑
"""

import logging
import xml.etree.ElementTree as ET
from typing import Optional, Dict, Any, Tuple
import aiohttp
import json
import asyncio
from datetime import datetime

from src.utils.wx_crypto import WXBizMsgCrypt
from src.utils.wx_json_crypto import WXBizJsonMsgCrypt
from src.core.config import settings
from src.models.schemas import (
    WeChatMessage,
    N8NWebhookPayload,
    WeChatTextResponse,
    WeChatMarkdownResponse
)

# 配置日志
logger = logging.getLogger(__name__)


class WeWorkService:
    """企业微信服务类"""
    
    def __init__(self):
        """初始化企业微信服务"""
        # XML格式加解密器（兼容旧版本）
        self.crypto = WXBizMsgCrypt(
            settings.wework_token,
            settings.wework_encoding_aes_key,
            settings.wework_receive_id
        )
        
        # JSON格式加解密器（新版本推荐）
        self.json_crypto = WXBizJsonMsgCrypt(
            settings.wework_token,
            settings.wework_encoding_aes_key,
            settings.wework_receive_id
        )
        
        self.session = None
    
    async def __aenter__(self):
        """异步上下文管理器入口"""
        self.session = aiohttp.ClientSession()
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """异步上下文管理器出口"""
        if self.session:
            await self.session.close()
    
    def verify_url(self, msg_signature: str, timestamp: str, nonce: str, echostr: str) -> Tuple[bool, Optional[str]]:
        """
        验证企业微信URL
        
        Args:
            msg_signature: 消息签名
            timestamp: 时间戳
            nonce: 随机数
            echostr: 加密的随机字符串
            
        Returns:
            (是否成功, 解密后的echostr或错误信息)
        """
        try:
            ret, reply_echostr = self.crypto.verify_url(msg_signature, timestamp, nonce, echostr)
            if ret == 0:
                logger.info("URL验证成功")
                return True, reply_echostr
            else:
                logger.error(f"URL验证失败，错误码: {ret}")
                return False, f"验证失败，错误码: {ret}"
        except Exception as e:
            logger.error(f"URL验证异常: {e}")
            return False, str(e)
    
    def decrypt_message(self, msg_signature: str, timestamp: str, nonce: str, post_data: str, include_raw_data: bool = False) -> Tuple[bool, Optional[WeChatMessage], Optional[Dict[str, str]]]:
        """
        解密企业微信消息，支持JSON和XML格式
        
        Args:
            msg_signature: 消息签名
            timestamp: 时间戳
            nonce: 随机数
            post_data: 加密的消息体（JSON或XML格式）
            include_raw_data: 是否返回原始数据（加密前和解密后）
            
        Returns:
            (是否成功, 解密后的消息对象或None, 原始数据字典或None)
            原始数据字典包含：
            - encrypted_data: 加密的原始数据
            - decrypted_content: 解密后的内容
            - message_format: 消息格式 (json/xml)
        """
        try:
            # 判断消息格式
            post_data_stripped = post_data.strip()
            is_json_format = post_data_stripped.startswith('{')
            message_format = "json" if is_json_format else "xml"
            
            # 初始化原始数据字典
            raw_data = None
            if include_raw_data:
                raw_data = {
                    'encrypted_data': post_data,
                    'decrypted_content': '',
                    'message_format': message_format
                }
            
            # 根据格式选择相应的解密器
            decrypted_content = None
            if is_json_format:
                logger.debug("检测到JSON格式消息，使用JSON解密器")
                ret, content = self.json_crypto.decrypt_msg(post_data, msg_signature, timestamp, nonce)
                if ret != 0:
                    logger.error(f"JSON消息解密失败，错误码: {ret}")
                    return False, None, None
                decrypted_content = content
                # JSON解密后的内容本身就是XML或JSON格式的消息内容
                message = self._parse_message_content(content)
            else:
                logger.debug("检测到XML格式消息，使用XML解密器")
                ret, xml_content = self.crypto.decrypt_msg(msg_signature, timestamp, nonce, post_data)
                if ret != 0:
                    logger.error(f"XML消息解密失败，错误码: {ret}")
                    return False, None, None
                decrypted_content = xml_content
                # XML解密后的内容
                message = self._parse_message_content(xml_content)
            
            # 保存原始内容到消息对象
            message.raw_xml = decrypted_content
            
            # 更新原始数据字典
            if include_raw_data and raw_data:
                raw_data['decrypted_content'] = decrypted_content
            
            logger.info(f"成功解密消息: {message.msg_type} from {message.from_user_name}")
            return True, message, raw_data
            
        except Exception as e:
            logger.error(f"消息解密异常: {e}")
            return False, None, None
    
    def encrypt_message(self, content: str, nonce: str, timestamp: Optional[str] = None) -> Tuple[bool, Optional[str]]:
        """
        加密回复消息
        
        Args:
            content: 要加密的消息内容（XML格式）
            nonce: 随机数
            timestamp: 时间戳
            
        Returns:
            (是否成功, 加密后的消息或None)
        """
        try:
            ret, encrypt_msg = self.crypto.encrypt_msg(content, nonce, timestamp)
            if ret == 0:
                logger.info("消息加密成功")
                return True, encrypt_msg
            else:
                logger.error(f"消息加密失败，错误码: {ret}")
                return False, None
        except Exception as e:
            logger.error(f"消息加密异常: {e}")
            return False, None
    
    def encrypt_json_message(self, content: str, nonce: str, timestamp: Optional[str] = None) -> Tuple[bool, Optional[str]]:
        """
        使用JSON格式加密回复消息
        
        Args:
            content: 要加密的JSON消息内容
            nonce: 随机数
            timestamp: 时间戳
            
        Returns:
            (是否成功, 加密后的JSON消息或None)
        """
        try:
            ret, encrypt_msg = self.json_crypto.encrypt_msg(content, nonce, timestamp)
            if ret == 0:
                logger.info("JSON消息加密成功")
                return True, encrypt_msg
            else:
                logger.error(f"JSON消息加密失败，错误码: {ret}")
                return False, None
        except Exception as e:
            logger.error(f"JSON消息加密异常: {e}")
            return False, None

    def build_stream_response(self, content: str, stream_id: str = None, finish: bool = True) -> Dict[str, Any]:
        """
        构建智能机器人流式消息回复
        
        Args:
            content: 消息内容
            stream_id: 流消息ID，如果不提供则自动生成
            finish: 是否结束流消息
            
        Returns:
            流式消息结构
        """
        import uuid
        import time
        
        if not stream_id:
            # 生成唯一的流消息ID
            stream_id = f"stream_{int(time.time())}_{str(uuid.uuid4())[:8]}"
        
        stream_response = {
            "msgtype": "stream",
            "stream": {
                "id": stream_id,
                "finish": finish,
                "content": content,
                "msg_item": []  # 可以在这里添加图片、文件等附加内容
            }
        }
        
        logger.info(f"构建流式消息回复: {stream_response}")
        return stream_response
    
    def _parse_message_content(self, content: str) -> WeChatMessage:
        """
        解析消息内容，支持XML和JSON格式
        
        Args:
            content: 消息内容（XML或JSON格式）
            
        Returns:
            消息对象
        """
        try:
            # 尝试解析JSON格式
            content_stripped = content.strip()
            if content_stripped.startswith('{'):
                try:
                    json_data = json.loads(content_stripped)
                    logger.info(f"消息解密成功，内容: {json_data}")
                    return self._parse_json_message(json_data)
                except json.JSONDecodeError:
                    logger.warning("JSON解析失败，尝试XML解析")
                    pass
            
            # 解析XML格式
            root = ET.fromstring(content)
            
            # 提取基本字段
            message_data = {
                'to_user_name': self._get_xml_text(root, 'ToUserName'),
                'from_user_name': self._get_xml_text(root, 'FromUserName'),
                'create_time': self._get_xml_int(root, 'CreateTime'),
                'msg_type': self._get_xml_text(root, 'MsgType'),
                'msg_id': self._get_xml_text(root, 'MsgId'),
                'agent_id': self._get_xml_text(root, 'AgentID')
            }
            
            # 根据消息类型提取特定字段
            msg_type = message_data['msg_type']
            
            if msg_type == 'text':
                message_data['content'] = self._get_xml_text(root, 'Content')
            
            elif msg_type == 'image':
                message_data['pic_url'] = self._get_xml_text(root, 'PicUrl')
                message_data['media_id'] = self._get_xml_text(root, 'MediaId')
            
            elif msg_type == 'voice':
                message_data['media_id'] = self._get_xml_text(root, 'MediaId')
                message_data['format'] = self._get_xml_text(root, 'Format')
            
            elif msg_type == 'video':
                message_data['media_id'] = self._get_xml_text(root, 'MediaId')
                message_data['thumb_media_id'] = self._get_xml_text(root, 'ThumbMediaId')
            
            elif msg_type == 'location':
                message_data['location_x'] = self._get_xml_float(root, 'Location_X')
                message_data['location_y'] = self._get_xml_float(root, 'Location_Y')
                message_data['scale'] = self._get_xml_int(root, 'Scale')
                message_data['label'] = self._get_xml_text(root, 'Label')
            
            elif msg_type == 'link':
                message_data['title'] = self._get_xml_text(root, 'Title')
                message_data['description'] = self._get_xml_text(root, 'Description')
                message_data['url'] = self._get_xml_text(root, 'Url')
            
            elif msg_type == 'event':
                message_data['event'] = self._get_xml_text(root, 'Event')
                message_data['event_key'] = self._get_xml_text(root, 'EventKey')
            
            return WeChatMessage(**message_data)
            
        except Exception as e:
            logger.error(f"解析XML消息失败: {e}")
            raise
    
    def _get_xml_text(self, root: ET.Element, tag: str) -> Optional[str]:
        """获取XML元素的文本内容"""
        element = root.find(tag)
        return element.text if element is not None else None
    
    def _get_xml_int(self, root: ET.Element, tag: str) -> Optional[int]:
        """获取XML元素的整数内容"""
        text = self._get_xml_text(root, tag)
        return int(text) if text else None
    
    def _get_xml_float(self, root: ET.Element, tag: str) -> Optional[float]:
        """获取XML元素的浮点数内容"""
        text = self._get_xml_text(root, tag)
        return float(text) if text else None
    
    def _parse_json_message(self, json_data: Dict[str, Any]) -> WeChatMessage:
        """
        解析JSON格式的消息
        
        Args:
            json_data: JSON消息数据
            
        Returns:
            消息对象
        """
        # 提取基本字段
        message_data = {
            'to_user_name': json_data.get('to') or None,
            'from_user_name': json_data.get('from').get('userid'),
            'create_time': json_data.get('CreateTime'),
            'msg_type': json_data.get('msgtype'),
            'msg_id': json_data.get('msgid'),
            'agent_id': json_data.get('aibotid'),
            'chat_id': json_data.get('chatid'),
            'chat_type': json_data.get('chattype')
        }
        
        # 根据消息类型提取特定字段
        msg_type = message_data['msg_type']
        
        if msg_type == 'text':
            message_data['content'] = json_data.get('text').get('content')
        
        elif msg_type == 'image':
            message_data['pic_url'] = json_data.get('PicUrl')
            message_data['media_id'] = json_data.get('MediaId')
        
        elif msg_type == 'voice':
            message_data['media_id'] = json_data.get('MediaId')
            message_data['format'] = json_data.get('Format')
        
        elif msg_type == 'video':
            message_data['media_id'] = json_data.get('MediaId')
            message_data['thumb_media_id'] = json_data.get('ThumbMediaId')
        
        elif msg_type == 'location':
            message_data['location_x'] = json_data.get('Location_X')
            message_data['location_y'] = json_data.get('Location_Y')
            message_data['scale'] = json_data.get('Scale')
            message_data['label'] = json_data.get('Label')
        
        elif msg_type == 'event':
            message_data['event'] = json_data.get('Event')
            message_data['event_key'] = json_data.get('EventKey')
        
        # 过滤空值
        message_data = {k: v for k, v in message_data.items() if v is not None}
        
        logger.debug(f"解析JSON消息成功: {message_data}")
        return WeChatMessage(**message_data)
    
    def build_text_response(self, to_user: str, content: str) -> str:
        """
        构建文本响应消息
        
        Args:
            to_user: 接收用户
            content: 文本内容
            
        Returns:
            XML格式的响应消息
        """
        xml_template = """<xml>
<ToUserName><![CDATA[{to_user}]]></ToUserName>
<FromUserName><![CDATA[{from_user}]]></FromUserName>
<CreateTime>{create_time}</CreateTime>
<MsgType><![CDATA[text]]></MsgType>
<Content><![CDATA[{content}]]></Content>
</xml>"""
        
        return xml_template.format(
            to_user=to_user,
            from_user=settings.wework_bot_id,
            create_time=int(datetime.now().timestamp()),
            content=content
        )
    
    def build_markdown_response(self, to_user: str, content: str) -> str:
        """
        构建Markdown响应消息
        
        Args:
            to_user: 接收用户
            content: Markdown内容
            
        Returns:
            XML格式的响应消息
        """
        xml_template = """<xml>
<ToUserName><![CDATA[{to_user}]]></ToUserName>
<FromUserName><![CDATA[{from_user}]]></FromUserName>
<CreateTime>{create_time}</CreateTime>
<MsgType><![CDATA[markdown]]></MsgType>
<Markdown>
<Content><![CDATA[{content}]]></Content>
</Markdown>
</xml>"""
        
        return xml_template.format(
            to_user=to_user,
            from_user=settings.wework_bot_id,
            create_time=int(datetime.now().timestamp()),
            content=content
        )
    
    async def forward_to_n8n(self, message: WeChatMessage, raw_data: Optional[Dict[str, str]] = None) -> Tuple[bool, Optional[str]]:
        """
        转发消息到N8N Webhook
        
        Args:
            message: 微信消息对象
            raw_data: 原始解密数据（可选）
            
        Returns:
            (是否成功, 错误信息或None)
        """
        if not self.session:
            self.session = aiohttp.ClientSession()
        
        try:
            # 构建N8N载荷
            payload = N8NWebhookPayload(
                message=message,
                metadata={
                    'bot_id': settings.wework_bot_id,
                    'timestamp': datetime.now().isoformat()
                },
                raw_data=raw_data  # 包含原始解密数据
            )
            
            # 发送到N8N
            logger.info(f"n8n webhook url: {settings.n8n_webhook_url}")
            logger.info(f"n8n webhook payload: {payload.model_dump()}")
            async with self.session.post(
                settings.n8n_webhook_url,
                json=payload.model_dump(),
                timeout=aiohttp.ClientTimeout(total=settings.n8n_timeout)
            ) as response:
                if response.status == 200:
                    logger.info(f"成功转发消息到N8N: {message.msg_id}")
                    return True, None
                else:
                    error_msg = f"N8N返回错误状态码: {response.status}"
                    logger.error(error_msg)
                    return False, error_msg
                    
        except asyncio.TimeoutError:
            error_msg = "转发到N8N超时"
            logger.error(error_msg)
            return False, error_msg
        except Exception as e:
            error_msg = f"转发到N8N失败: {e}"
            logger.error(error_msg)
            return False, error_msg
    

    async def send_to_wework(self, to_user: str, content: str, msg_type: str = "text") -> Tuple[bool, Optional[str]]:
        """
        发送消息到企业微信
        
        Args:
            to_user: 接收用户
            content: 消息内容
            msg_type: 消息类型
            
        Returns:
            (是否成功, 错误信息或None)
        """
        # 这里需要根据企业微信API实现主动推送
        # 暂时返回成功，实际需要调用企业微信推送接口
        logger.info(f"准备发送消息到企业微信用户: {to_user}")
        return True, None