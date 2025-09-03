#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
企业微信JSON格式消息加解密模块
基于企业微信官方callback_json_python3示例代码优化
支持新版本的JSON格式消息
"""

import base64
import hashlib
import json
import random
import socket
import string
import struct
import time
import logging
from Crypto.Cipher import AES
from typing import Tuple, Optional, Dict, Any

# 配置日志
logger = logging.getLogger(__name__)

# 错误码定义
WXBizMsgCrypt_OK = 0
WXBizMsgCrypt_ValidateSignature_Error = -40001
WXBizMsgCrypt_ParseJson_Error = -40002
WXBizMsgCrypt_ComputeSignature_Error = -40003
WXBizMsgCrypt_IllegalAesKey = -40004
WXBizMsgCrypt_ValidateCorpid_Error = -40005
WXBizMsgCrypt_EncryptAES_Error = -40006
WXBizMsgCrypt_DecryptAES_Error = -40007
WXBizMsgCrypt_IllegalBuffer = -40008


class FormatException(Exception):
    """格式异常"""
    pass


class SHA1:
    """企业微信消息签名计算类"""
    
    def get_sha1(self, token: str, timestamp: str, nonce: str, encrypt: str) -> Tuple[int, Optional[str]]:
        """
        用SHA1算法生成安全签名
        
        Args:
            token: 票据
            timestamp: 时间戳
            nonce: 随机字符串
            encrypt: 密文
            
        Returns:
            (错误码, 安全签名)
        """
        try:
            # 确保所有输入都是字符串类型
            if isinstance(encrypt, bytes):
                encrypt = encrypt.decode('utf-8')
            
            sort_list = [str(token), str(timestamp), str(nonce), str(encrypt)]
            sort_list.sort()
            sha = hashlib.sha1()
            sha.update("".join(sort_list).encode('utf-8'))
            return WXBizMsgCrypt_OK, sha.hexdigest()
        except Exception as e:
            logger.error(f"计算签名失败: {e}")
            return WXBizMsgCrypt_ComputeSignature_Error, None


class JsonParser:
    """JSON消息解析器"""
    
    # JSON消息模板
    AES_TEXT_RESPONSE_TEMPLATE = '''{{
        "encrypt": "{msg_encrypt}",
        "msgsignature": "{msg_signature}",
        "timestamp": "{timestamp}",
        "nonce": "{nonce}"
    }}'''
    
    def extract(self, json_text: str) -> Tuple[int, Optional[str]]:
        """
        提取JSON数据包中的加密消息
        
        Args:
            json_text: 待提取的JSON字符串
            
        Returns:
            (错误码, 提取出的加密消息字符串)
        """
        try:
            json_dict = json.loads(json_text)
            encrypt_value = json_dict.get('encrypt')
            if not encrypt_value:
                logger.error("JSON中缺少encrypt字段")
                return WXBizMsgCrypt_ParseJson_Error, None
            return WXBizMsgCrypt_OK, encrypt_value
        except json.JSONDecodeError as e:
            logger.error(f"JSON解析失败: {e}")
            return WXBizMsgCrypt_ParseJson_Error, None
        except Exception as e:
            logger.error(f"提取encrypt字段失败: {e}")
            return WXBizMsgCrypt_ParseJson_Error, None
    
    def generate(self, encrypt: str, signature: str, timestamp: str, nonce: str) -> str:
        """
        生成JSON消息
        
        Args:
            encrypt: 加密后的消息密文
            signature: 安全签名
            timestamp: 时间戳
            nonce: 随机字符串
            
        Returns:
            生成的JSON字符串
        """
        return self.AES_TEXT_RESPONSE_TEMPLATE.format(
            msg_encrypt=encrypt,
            msg_signature=signature,
            timestamp=timestamp,
            nonce=nonce
        )


class PKCS7Encoder:
    """提供基于PKCS7算法的加解密接口"""
    
    block_size = 32
    
    def encode(self, text: bytes) -> bytes:
        """
        对需要加密的明文进行填充补位
        
        Args:
            text: 需要进行填充补位操作的明文(bytes类型)
            
        Returns:
            补齐明文字符串(bytes类型)
        """
        text_length = len(text)
        # 计算需要填充的位数
        amount_to_pad = self.block_size - (text_length % self.block_size)
        if amount_to_pad == 0:
            amount_to_pad = self.block_size
        # 获得补位所用的字符
        pad = bytes([amount_to_pad])
        # 确保text是bytes类型
        if isinstance(text, str):
            text = text.encode('utf-8')
        return text + pad * amount_to_pad
    
    def decode(self, decrypted: bytes) -> bytes:
        """
        删除解密后明文的补位字符
        
        Args:
            decrypted: 解密后的明文
            
        Returns:
            删除补位字符后的明文
        """
        if not decrypted:
            return decrypted
        pad = decrypted[-1]
        if pad < 1 or pad > 32:
            pad = 0
        return decrypted[:-pad]


class Prpcrypt:
    """提供接收和推送给企业微信消息的加解密接口"""
    
    def __init__(self, key: bytes):
        self.key = key
        # 设置加解密模式为AES的CBC模式
        self.mode = AES.MODE_CBC
    
    def encrypt(self, text: str, receive_id: str) -> Tuple[int, Optional[bytes]]:
        """
        对明文进行加密
        
        Args:
            text: 需要加密的明文
            receive_id: 接收者ID
            
        Returns:
            (错误码, 加密得到的字符串)
        """
        try:
            # 将text和receive_id转换为bytes类型
            text = text.encode('utf-8')
            receive_id = receive_id.encode('utf-8')
            
            # 16位随机字符串添加到明文开头
            random_str = self._get_random_str().encode('utf-8')
            text = random_str + struct.pack("I", socket.htonl(len(text))) + text + receive_id
            
            # 使用自定义的填充方式对明文进行补位填充
            pkcs7 = PKCS7Encoder()
            text = pkcs7.encode(text)
            
            # 加密
            cryptor = AES.new(self.key, self.mode, self.key[:16])
            ciphertext = cryptor.encrypt(text)
            # 使用BASE64对加密后的字符串进行编码
            return WXBizMsgCrypt_OK, base64.b64encode(ciphertext)
        except Exception as e:
            logger.error(f"加密失败: {e}")
            return WXBizMsgCrypt_EncryptAES_Error, None
    
    def decrypt(self, text: str, receive_id: str) -> Tuple[int, Optional[str]]:
        """
        对解密后的明文进行补位删除
        
        Args:
            text: 密文
            receive_id: 接收者ID
            
        Returns:
            (错误码, 删除填充补位后的明文)
        """
        try:
            cryptor = AES.new(self.key, self.mode, self.key[:16])
            # 使用BASE64对密文进行解码，然后AES-CBC解密
            plain_text = cryptor.decrypt(base64.b64decode(text))
        except Exception as e:
            logger.error(f"AES解密失败: {e}")
            return WXBizMsgCrypt_DecryptAES_Error, None
        
        try:
            pad = plain_text[-1]
            # 去掉补位字符串
            # 去除16位随机字符串
            content = plain_text[16:-pad]
            json_len = socket.ntohl(struct.unpack("I", content[:4])[0])
            json_content = content[4:json_len + 4].decode('utf-8')
            from_receive_id = content[json_len + 4:].decode('utf-8')
        except Exception as e:
            logger.error(f"解析解密内容失败: {e}")
            return WXBizMsgCrypt_IllegalBuffer, None
        
        if from_receive_id != receive_id:
            logger.error(f"接收者ID不匹配: {from_receive_id} != {receive_id}")
            return WXBizMsgCrypt_ValidateCorpid_Error, None
        
        return WXBizMsgCrypt_OK, json_content
    
    def _get_random_str(self) -> str:
        """
        随机生成16位字符串
        
        Returns:
            16位字符串
        """
        rule = string.ascii_letters + string.digits
        return "".join(random.sample(rule, 16))


class WXBizJsonMsgCrypt:
    """企业微信JSON消息加解密主类"""
    
    def __init__(self, token: str, encoding_aes_key: str, receive_id: str):
        """
        构造函数
        
        Args:
            token: 企业微信后台设置的Token
            encoding_aes_key: 企业微信后台设置的EncodingAESKey
            receive_id: 企业CorpID或应用的AgentID
        """
        try:
            self.key = base64.b64decode(encoding_aes_key + "=")
            if len(self.key) != 32:
                raise ValueError("Invalid EncodingAESKey length")
        except Exception as e:
            logger.error(f"解码AES密钥失败: {e}")
            raise FormatException(f"[error]: EncodingAESKey invalid! {e}")
        
        self.token = token
        self.receive_id = receive_id
        
        logger.info(f"初始化JSON加解密器成功，receive_id: {receive_id}")
    
    def verify_url(self, msg_signature: str, timestamp: str, nonce: str, echo_str: str) -> Tuple[int, Optional[str]]:
        """
        验证URL
        
        Args:
            msg_signature: 签名串，对应URL参数的msg_signature
            timestamp: 时间戳，对应URL参数的timestamp
            nonce: 随机串，对应URL参数的nonce
            echo_str: 随机串，对应URL参数的echostr
            
        Returns:
            (错误码, 解密之后的echostr)
        """
        sha1 = SHA1()
        ret, signature = sha1.get_sha1(self.token, timestamp, nonce, echo_str)
        if ret != 0:
            return ret, None
        
        if signature != msg_signature:
            logger.error(f"签名验证失败: {signature} != {msg_signature}")
            return WXBizMsgCrypt_ValidateSignature_Error, None
        
        pc = Prpcrypt(self.key)
        ret, reply_echo_str = pc.decrypt(echo_str, self.receive_id)
        return ret, reply_echo_str
    
    def encrypt_msg(self, reply_msg: str, nonce: str, timestamp: Optional[str] = None) -> Tuple[int, Optional[str]]:
        """
        将企业回复用户的消息加密打包
        
        Args:
            reply_msg: 企业号待回复用户的消息，JSON格式的字符串
            nonce: 随机串，可以自己生成，也可以用URL参数的nonce
            timestamp: 时间戳，如为None则自动用当前时间
            
        Returns:
            (错误码, 加密后的可以直接回复用户的密文)
        """
        pc = Prpcrypt(self.key)
        ret, encrypt = pc.encrypt(reply_msg, self.receive_id)
        if ret != 0:
            return ret, None
        
        if timestamp is None:
            timestamp = str(int(time.time()))
        
        # 生成安全签名
        sha1 = SHA1()
        ret, signature = sha1.get_sha1(self.token, timestamp, nonce, encrypt.decode('utf-8'))
        if ret != 0:
            return ret, None
        
        json_parser = JsonParser()
        return ret, json_parser.generate(encrypt.decode('utf-8'), signature, timestamp, nonce)
    
    def decrypt_msg(self, post_data: str, msg_signature: str, timestamp: str, nonce: str) -> Tuple[int, Optional[str]]:
        """
        检验消息的真实性，并且获取解密后的明文
        
        Args:
            post_data: 密文，对应POST请求的数据（JSON格式）
            msg_signature: 签名串，对应URL参数的msg_signature
            timestamp: 时间戳，对应URL参数的timestamp
            nonce: 随机串，对应URL参数的nonce
            
        Returns:
            (错误码, 解密后的原文)
        """
        # 验证安全签名
        json_parser = JsonParser()
        ret, encrypt = json_parser.extract(post_data)
        if ret != 0:
            logger.error(f"从JSON中提取encrypt失败，错误码: {ret}")
            return ret, None
        
        sha1 = SHA1()
        ret, signature = sha1.get_sha1(self.token, timestamp, nonce, encrypt)
        if ret != 0:
            logger.error(f"计算签名失败，错误码: {ret}")
            return ret, None
        
        if signature != msg_signature:
            logger.error(f"签名验证失败: {signature} != {msg_signature}")
            return WXBizMsgCrypt_ValidateSignature_Error, None
        
        pc = Prpcrypt(self.key)
        ret, json_content = pc.decrypt(encrypt, self.receive_id)
        if ret == WXBizMsgCrypt_OK:
            logger.info("JSON消息解密成功")
        else:
            logger.error(f"消息解密失败，错误码: {ret}")
        
        return ret, json_content


def create_json_crypto(token: str, encoding_aes_key: str, receive_id: str) -> WXBizJsonMsgCrypt:
    """
    创建JSON格式的加解密器
    
    Args:
        token: 企业微信Token
        encoding_aes_key: 企业微信EncodingAESKey
        receive_id: 接收者ID（企业ID或AgentID）
        
    Returns:
        JSON加解密器实例
    """
    return WXBizJsonMsgCrypt(token, encoding_aes_key, receive_id)