#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
企业微信消息加解密模块
基于企业微信官方示例代码改进，使用pycryptodome替代pycrypto
"""

import base64
import hashlib
import random
import socket
import struct
import time
import logging
import json
import xml.etree.ElementTree as ET
from Crypto.Cipher import AES
from typing import Tuple, Optional

# 配置日志
logger = logging.getLogger(__name__)

# 错误码定义
WXBizMsgCrypt_OK = 0
WXBizMsgCrypt_ValidateSignature_Error = -40001
WXBizMsgCrypt_ParseXml_Error = -40002
WXBizMsgCrypt_ComputeSignature_Error = -40003
WXBizMsgCrypt_IllegalAesKey = -40004
WXBizMsgCrypt_ValidateCorpid_Error = -40005
WXBizMsgCrypt_EncryptAES_Error = -40006
WXBizMsgCrypt_DecryptAES_Error = -40007
WXBizMsgCrypt_IllegalBuffer = -40008


class WXBizMsgCrypt:
    """企业微信消息加解密类"""
    
    def __init__(self, token: str, encoding_aes_key: str, receive_id: str):
        """
        初始化加解密类
        
        Args:
            token: 企业微信后台设置的Token
            encoding_aes_key: 企业微信后台设置的EncodingAESKey
            receive_id: 企业CorpID或应用的AgentID
        """
        self.token = token
        self.receive_id = receive_id
        
        # 解码AES密钥
        try:
            self.key = base64.b64decode(encoding_aes_key + "=")
            if len(self.key) != 32:
                raise ValueError("Invalid EncodingAESKey length")
        except Exception as e:
            logger.error(f"解码AES密钥失败: {e}")
            raise ValueError(f"EncodingAESKey无效: {e}")
    
    def verify_url(self, msg_signature: str, timestamp: str, nonce: str, echostr: str) -> Tuple[int, Optional[str]]:
        """
        验证URL有效性
        
        Args:
            msg_signature: 签名串
            timestamp: 时间戳
            nonce: 随机串
            echostr: 随机串，需要解密并返回
            
        Returns:
            (错误码, 解密后的echostr)
        """
        # 验证签名
        ret, signature = self._get_sha1(self.token, timestamp, nonce, echostr)
        if ret != 0:
            return ret, None
            
        if signature != msg_signature:
            return WXBizMsgCrypt_ValidateSignature_Error, None
        
        # 解密echostr
        ret, reply_echostr = self._decrypt(echostr)
        return ret, reply_echostr
    
    def decrypt_msg(self, msg_signature: str, timestamp: str, nonce: str, post_data: str) -> Tuple[int, Optional[str]]:
        """
        解密接收到的消息
        
        Args:
            msg_signature: 签名串
            timestamp: 时间戳
            nonce: 随机串
            post_data: 密文消息体
            
        Returns:
            (错误码, 解密后的消息明文)
        """
        # 提取加密消息
        ret, encrypt = self._extract_encrypt(post_data)
        if ret != 0:
            return ret, None
        
        # 验证签名
        ret, signature = self._get_sha1(self.token, timestamp, nonce, encrypt)
        if ret != 0:
            return ret, None
            
        if signature != msg_signature:
            return WXBizMsgCrypt_ValidateSignature_Error, None
        
        # 解密消息
        ret, xml_content = self._decrypt(encrypt)
        return ret, xml_content
    
    def encrypt_msg(self, reply_msg: str, nonce: str, timestamp: Optional[str] = None) -> Tuple[int, Optional[str]]:
        """
        加密回复消息
        
        Args:
            reply_msg: 明文回复消息
            nonce: 随机串
            timestamp: 时间戳，如果为None则使用当前时间
            
        Returns:
            (错误码, 加密后的消息)
        """
        # 加密消息
        ret, encrypt = self._encrypt(reply_msg)
        if ret != 0:
            return ret, None
            
        encrypt = encrypt.decode('utf8')
        
        # 生成时间戳
        if timestamp is None:
            timestamp = str(int(time.time()))
        
        # 生成签名
        ret, signature = self._get_sha1(self.token, timestamp, nonce, encrypt)
        if ret != 0:
            return ret, None
        
        # 生成返回的xml
        encrypt_msg = self._generate_xml(encrypt, signature, timestamp, nonce)
        return ret, encrypt_msg
    
    def _get_sha1(self, token: str, timestamp: str, nonce: str, encrypt: str) -> Tuple[int, Optional[str]]:
        """
        计算消息签名
        
        Args:
            token: Token
            timestamp: 时间戳
            nonce: 随机串
            encrypt: 加密消息
            
        Returns:
            (错误码, 签名值)
        """
        try:
            # 字典序排序
            sort_list = [token, timestamp, nonce, encrypt]
            sort_list.sort()
            
            # SHA1加密
            sha = hashlib.sha1()
            sha.update("".join(sort_list).encode())
            return WXBizMsgCrypt_OK, sha.hexdigest()
        except Exception as e:
            logger.error(f"计算签名失败: {e}")
            return WXBizMsgCrypt_ComputeSignature_Error, None
    
    def _encrypt(self, text: str) -> Tuple[int, Optional[bytes]]:
        """
        对明文进行加密
        
        Args:
            text: 需要加密的明文
            
        Returns:
            (错误码, 加密后的密文)
        """
        try:
            # 获取16位随机字符串
            random_str = self._get_random_str()
            
            # 获取消息长度并打包
            text_bytes = text.encode('utf-8')
            text_length = struct.pack("I", socket.htonl(len(text_bytes)))
            
            # 拼接明文
            plain_text = random_str + text_length + text_bytes + self.receive_id.encode('utf-8')
            
            # PKCS7补位
            plain_text = self._pkcs7_encode(plain_text)
            
            # AES加密
            cipher = AES.new(self.key, AES.MODE_CBC, self.key[:16])
            cipher_text = cipher.encrypt(plain_text)
            
            # Base64编码
            return WXBizMsgCrypt_OK, base64.b64encode(cipher_text)
        except Exception as e:
            logger.error(f"加密失败: {e}")
            return WXBizMsgCrypt_EncryptAES_Error, None
    
    def _decrypt(self, text: str) -> Tuple[int, Optional[str]]:
        """
        对密文进行解密
        
        Args:
            text: 需要解密的密文
            
        Returns:
            (错误码, 解密后的明文)
        """
        try:
            # Base64解码
            cipher_text = base64.b64decode(text)
            
            # AES解密
            cipher = AES.new(self.key, AES.MODE_CBC, self.key[:16])
            plain_text = cipher.decrypt(cipher_text)
            
            # 去除补位
            pad = plain_text[-1]
            if pad < 1 or pad > 32:
                pad = 0
            plain_text = plain_text[:-pad]
            
            # 解析数据
            # 去除16位随机字符串
            content = plain_text[16:]
            
            # 获取消息长度
            xml_len = socket.ntohl(struct.unpack("I", content[:4])[0])
            
            # 获取消息内容
            xml_content = content[4:xml_len + 4]
            
            # 获取接收者ID
            from_receive_id = content[xml_len + 4:]
            
            # 验证接收者ID
            if from_receive_id.decode('utf-8') != self.receive_id:
                logger.error(f"接收者ID不匹配: {from_receive_id.decode('utf-8')} != {self.receive_id}")
                return WXBizMsgCrypt_ValidateCorpid_Error, None
            
            return WXBizMsgCrypt_OK, xml_content.decode('utf-8')
        except Exception as e:
            logger.error(f"解密失败: {e}")
            return WXBizMsgCrypt_DecryptAES_Error, None
    
    def _get_random_str(self) -> bytes:
        """生成16位随机字符串"""
        return str(random.randint(1000000000000000, 9999999999999999)).encode()
    
    def _pkcs7_encode(self, text: bytes) -> bytes:
        """
        PKCS7补位
        
        Args:
            text: 需要补位的数据
            
        Returns:
            补位后的数据
        """
        block_size = 32
        text_length = len(text)
        
        # 计算需要补位的长度
        amount_to_pad = block_size - (text_length % block_size)
        if amount_to_pad == 0:
            amount_to_pad = block_size
        
        # 补位
        pad = bytes([amount_to_pad])
        return text + pad * amount_to_pad
    
    def _extract_encrypt(self, post_data: str) -> Tuple[int, Optional[str]]:
        """
        从消息体中提取加密消息，支持XML和JSON格式
        
        Args:
            post_data: 消息体（XML或JSON格式）
            
        Returns:
            (错误码, 加密消息)
        """
        try:
            # 先尝试解析JSON格式（企业微信新版本格式）
            post_data = post_data.strip()
            if post_data.startswith('{'):
                try:
                    json_data = json.loads(post_data)
                    encrypt_value = json_data.get('encrypt')
                    if encrypt_value:
                        logger.debug("成功从JSON格式提取加密消息")
                        return WXBizMsgCrypt_OK, encrypt_value
                    else:
                        logger.error("JSON格式中未找到encrypt字段")
                        return WXBizMsgCrypt_ParseXml_Error, None
                except json.JSONDecodeError as e:
                    logger.error(f"JSON解析失败: {e}")
                    # 如果JSON解析失败，继续尝试XML
                    pass
            
            # 尝试解析XML格式（旧版本格式）
            if post_data.startswith('<'):
                try:
                    xml_tree = ET.fromstring(post_data)
                    encrypt_node = xml_tree.find("Encrypt")
                    if encrypt_node is not None and encrypt_node.text:
                        logger.debug("成功从XML格式提取加密消息")
                        return WXBizMsgCrypt_OK, encrypt_node.text
                    else:
                        logger.error("XML格式中未找到Encrypt节点")
                        return WXBizMsgCrypt_ParseXml_Error, None
                except ET.ParseError as e:
                    logger.error(f"XML解析失败: {e}")
                    return WXBizMsgCrypt_ParseXml_Error, None
            
            # 如果既不是JSON也不是XML格式
            logger.error(f"未知的消息格式，内容: {post_data[:100]}...")
            return WXBizMsgCrypt_ParseXml_Error, None
            
        except Exception as e:
            logger.error(f"提取加密消息失败: {e}")
            return WXBizMsgCrypt_ParseXml_Error, None
    
    def _generate_xml(self, encrypt: str, signature: str, timestamp: str, nonce: str) -> str:
        """
        生成加密消息的XML格式
        
        Args:
            encrypt: 加密后的消息
            signature: 签名
            timestamp: 时间戳
            nonce: 随机串
            
        Returns:
            XML格式的加密消息
        """
        xml_template = """<xml>
<Encrypt><![CDATA[{encrypt}]]></Encrypt>
<MsgSignature><![CDATA[{signature}]]></MsgSignature>
<TimeStamp>{timestamp}</TimeStamp>
<Nonce><![CDATA[{nonce}]]></Nonce>
</xml>"""
        
        return xml_template.format(
            encrypt=encrypt,
            signature=signature,
            timestamp=timestamp,
            nonce=nonce
        )