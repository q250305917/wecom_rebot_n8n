# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## 项目概述

这是一个企业微信（WeWork）工作流项目，使用Python开发。

## 开发环境设置

### 虚拟环境
- 使用Python 3.12虚拟环境（venv）
- 激活虚拟环境：`source venv/bin/activate`
- 退出虚拟环境：`deactivate`

### 依赖管理
- 安装依赖：`pip install -r requirements.txt`（如果有）
- 保存依赖：`pip freeze > requirements.txt`
- 安装单个包：`pip install 包名`

## 常用命令

### Python开发
- 运行Python脚本：`python 脚本名.py`
- 运行模块：`python -m 模块名`
- 交互式Python：`python`

### 代码质量
- 格式化代码（使用black）：`black .`
- 代码检查（使用pylint）：`pylint *.py`
- 类型检查（使用mypy）：`mypy .`

## 项目结构建议

当开发时，建议按以下结构组织代码：
- `src/` - 主要源代码目录
- `tests/` - 测试代码目录
- `docs/` - 文档目录
- `config/` - 配置文件目录
- `scripts/` - 脚本和工具目录

## 企业微信集成注意事项

开发企业微信相关功能时，注意：
- API密钥和敏感信息应存储在环境变量或配置文件中（不要提交到代码库）
- 使用 `.env` 文件管理本地环境变量
- 遵循企业微信API文档的最佳实践

## 开发规范

- 所有代码需要包含中文注释
- 重要逻辑需要详细说明实现原理
- 使用类型提示增强代码可读性
- 遵循PEP 8编码规范