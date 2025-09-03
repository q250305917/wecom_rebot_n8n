#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
加解密模块测试
测试企业微信消息加解密功能
"""

import sys
from pathlib import Path
sys.path.append(str(Path(__file__).parent.parent))

from src.utils.wx_crypto import WXBizMsgCrypt


def test_crypto():
    """
    测试加解密功能
    """
    # 测试配置
    token = "MywkwbQ7"
    encoding_aes_key = "D8AMD3fn1JLxLsOKJP5QMEKDIRDV3DQJlu0G91IMwvI"
    receive_id = "aibvh0kZX117RhGTz-OPnfadRjqdX1-wVjW"
    
    # 创建加解密实例
    crypto = WXBizMsgCrypt(token, encoding_aes_key, receive_id)
    
    # 测试消息
    test_message = """<xml>
<ToUserName><![CDATA[wx_corp]]></ToUserName>
<FromUserName><![CDATA[user123]]></FromUserName>
<CreateTime>1234567890</CreateTime>
<MsgType><![CDATA[text]]></MsgType>
<Content><![CDATA[测试消息]]></Content>
<MsgId>123456789</MsgId>
</xml>"""
    
    # 测试参数
    nonce = "123456"
    timestamp = "1234567890"
    
    print("开始测试加解密功能...")
    print("-" * 50)
    
    # 测试加密
    print("1. 测试消息加密")
    ret, encrypted_msg = crypto.encrypt_msg(test_message, nonce, timestamp)
    if ret == 0:
        print("✓ 加密成功")
        print(f"加密后消息长度: {len(encrypted_msg)}")
    else:
        print(f"✗ 加密失败，错误码: {ret}")
        return
    
    print("-" * 50)
    
    # 从加密消息中提取必要信息进行解密测试
    # 注意：实际使用中，解密需要完整的加密XML消息体
    print("2. 测试基本功能")
    
    # 测试SHA1签名
    sha1_test = crypto._get_sha1(token, timestamp, nonce, "test")
    if sha1_test[0] == 0:
        print(f"✓ SHA1签名计算成功: {sha1_test[1][:10]}...")
    else:
        print("✗ SHA1签名计算失败")
    
    # 测试随机字符串生成
    random_str = crypto._get_random_str()
    print(f"✓ 随机字符串生成: {random_str.decode()}")
    
    # 测试PKCS7填充
    test_data = b"test data"
    padded_data = crypto._pkcs7_encode(test_data)
    print(f"✓ PKCS7填充: 原始长度={len(test_data)}, 填充后长度={len(padded_data)}")
    
    print("-" * 50)
    print("测试完成！")
    
    # 测试URL验证流程
    print("\n3. 测试URL验证流程")
    print("-" * 50)
    
    # 模拟企业微信发送的echostr
    test_echostr = "test_echo_string_123"
    
    # 先加密echostr
    ret, encrypted_echostr = crypto._encrypt(test_echostr)
    if ret == 0:
        encrypted_echostr = encrypted_echostr.decode('utf-8')
        print(f"✓ 测试echostr加密成功")
        
        # 计算签名
        ret, signature = crypto._get_sha1(token, timestamp, nonce, encrypted_echostr)
        if ret == 0:
            print(f"✓ 签名计算成功: {signature[:20]}...")
            
            # 验证URL
            ret, decrypted_echostr = crypto.verify_url(signature, timestamp, nonce, encrypted_echostr)
            if ret == 0:
                print(f"✓ URL验证成功")
                print(f"  原始echostr: {test_echostr}")
                print(f"  解密echostr: {decrypted_echostr.decode('utf-8') if isinstance(decrypted_echostr, bytes) else decrypted_echostr}")
            else:
                print(f"✗ URL验证失败，错误码: {ret}")
        else:
            print(f"✗ 签名计算失败")
    else:
        print(f"✗ echostr加密失败")


if __name__ == "__main__":
    test_crypto()