# Pydantic Settings 环境变量映射机制详解

## 核心原理

Pydantic Settings 通过以下步骤实现环境变量的自动映射：

```python
# Python 类定义
class Settings(BaseSettings):
    wework_bot_id: str = ""  # Python 字段：小写下划线
    
    class Config:
        env_prefix = "APP_"  # 环境变量前缀
        case_sensitive = False  # 不区分大小写
```

## 映射过程

### 1. 字段名转换流程

```
Python字段名 → 转换为大写 → 添加前缀 → 查找环境变量
wework_bot_id → WEWORK_BOT_ID → APP_WEWORK_BOT_ID → 从.env读取
```

### 2. 具体转换规则

| Python 字段 | 转换步骤 | 最终环境变量名 |
|------------|---------|--------------|
| `debug` | debug → DEBUG → APP_DEBUG | `APP_DEBUG` |
| `host` | host → HOST → APP_HOST | `APP_HOST` |
| `wework_bot_id` | wework_bot_id → WEWORK_BOT_ID → APP_WEWORK_BOT_ID | `APP_WEWORK_BOT_ID` |
| `n8n_webhook_url` | n8n_webhook_url → N8N_WEBHOOK_URL → APP_N8N_WEBHOOK_URL | `APP_N8N_WEBHOOK_URL` |

## 关键配置项解释

### 1. `env_prefix = "APP_"`
- **作用**：为所有环境变量添加统一前缀
- **好处**：避免与系统环境变量冲突
- **示例**：`debug` 字段会查找 `APP_DEBUG` 而不是 `DEBUG`

### 2. `case_sensitive = False`
- **作用**：环境变量名不区分大小写
- **好处**：更灵活的配置方式
- **示例**：以下都可以匹配 `wework_bot_id`：
  - `APP_WEWORK_BOT_ID`（推荐）
  - `app_wework_bot_id`
  - `App_WeWork_Bot_Id`

### 3. `env_file = ".env"`
- **作用**：指定从哪个文件加载环境变量
- **加载顺序**：
  1. 系统环境变量（最高优先级）
  2. .env 文件
  3. Field 的 default 值（最低优先级）

## 实际应用示例

### .env 文件内容
```bash
# 应用配置
APP_NAME="WeWork Flow System"
APP_DEBUG=true
APP_PORT=8000

# 企业微信配置
APP_WEWORK_BOT_ID="aibvh0kZX117RhGTz-OPnfadRjqdX1-wVjW"
APP_WEWORK_TOKEN="MywkwbQ7"
APP_WEWORK_ENCODING_AES_KEY="D8AMD3fn1JLxLsOKJP5QMEKDIRDV3DQJlu0G91IMwvI"
```

### Python 配置类
```python
class Settings(BaseSettings):
    # Python 使用小写下划线命名
    app_name: str = "Default Name"
    debug: bool = False
    port: int = 3000
    
    # 复杂字段名也能正确映射
    wework_bot_id: str = ""
    wework_token: str = ""
    wework_encoding_aes_key: str = ""
    
    class Config:
        env_prefix = "APP_"  # 前缀
        case_sensitive = False  # 不区分大小写
        env_file = ".env"  # 配置文件
```

### 结果
```python
settings = Settings()
print(settings.app_name)  # "WeWork Flow System"（从.env读取）
print(settings.debug)  # True（从.env读取）
print(settings.port)  # 8000（从.env读取）
print(settings.wework_bot_id)  # "aibvh0kZX117RhGTz-OPnfadRjqdX1-wVjW"
```

## 类型转换

Pydantic 会自动进行类型转换：

| .env 中的值 | Python 类型 | 转换结果 |
|-----------|-----------|---------|
| `"true"` / `"false"` | `bool` | `True` / `False` |
| `"123"` | `int` | `123` |
| `"3.14"` | `float` | `3.14` |
| `'["a","b"]'` | `List[str]` | `["a", "b"]` |
| `'{"key":"value"}'` | `dict` | `{"key": "value"}` |

## 高级用法

### 1. 自定义环境变量名
```python
class Settings(BaseSettings):
    # 使用 Field 的 env 参数指定特殊的环境变量名
    special_key: str = Field(default="", env="CUSTOM_ENV_NAME")
    
    class Config:
        env_prefix = "APP_"
```

### 2. 嵌套配置
```python
class DatabaseSettings(BaseModel):
    host: str = "localhost"
    port: int = 5432

class Settings(BaseSettings):
    # 嵌套配置，使用 APP_DB__HOST 和 APP_DB__PORT
    db: DatabaseSettings = DatabaseSettings()
    
    class Config:
        env_prefix = "APP_"
        env_nested_delimiter = "__"  # 嵌套分隔符
```

### 3. 多环境支持
```python
class Settings(BaseSettings):
    class Config:
        env_file = ".env"  # 默认配置
        env_file_encoding = "utf-8"
        
        # 支持多个配置文件
        # .env.local 会覆盖 .env 的值
        @classmethod
        def customise_sources(cls, init_settings, env_settings, file_secret_settings):
            return (
                init_settings,
                env_settings,
                file_secret_settings,
            )
```

## 最佳实践

1. **命名约定**：
   - Python 字段：使用 `snake_case`（小写下划线）
   - 环境变量：使用 `UPPER_SNAKE_CASE`（大写下划线）

2. **使用前缀**：
   - 总是使用 `env_prefix` 避免冲突
   - 推荐格式：`APP_`、`PROJECT_`、`SERVICE_`

3. **敏感信息**：
   - 不要将包含敏感信息的 `.env` 提交到版本控制
   - 提供 `.env.example` 作为模板

4. **类型提示**：
   - 总是为字段添加类型提示
   - Pydantic 会根据类型自动转换

## 调试技巧

### 查看实际加载的配置
```python
settings = Settings()
print(settings.model_dump())  # 打印所有配置值

# 查看哪些值来自环境变量
print(settings.model_dump(exclude_defaults=True))
```

### 验证环境变量映射
```python
import os

# 查看所有 APP_ 开头的环境变量
for key, value in os.environ.items():
    if key.startswith("APP_"):
        print(f"{key}={value}")
```

## 常见问题

### Q: 为什么我的环境变量没有被读取？

A: 检查以下几点：
1. 环境变量名是否正确（前缀 + 大写字段名）
2. `.env` 文件是否在正确位置
3. `case_sensitive` 是否设置为 `False`

### Q: 如何处理复杂的嵌套配置？

A: 使用 `env_nested_delimiter`：
```python
# .env 文件
APP_DATABASE__HOST=localhost
APP_DATABASE__PORT=5432

# Python
class Settings(BaseSettings):
    class Database(BaseModel):
        host: str
        port: int
    
    database: Database
    
    class Config:
        env_prefix = "APP_"
        env_nested_delimiter = "__"
```

### Q: 如何在不同环境使用不同配置？

A: 使用环境变量控制加载哪个配置文件：
```python
import os

env = os.getenv("ENV", "development")

class Settings(BaseSettings):
    class Config:
        env_file = f".env.{env}"
```

## 总结

Pydantic Settings 的环境变量映射机制通过：
1. **自动转换字段名**：`snake_case` → `SNAKE_CASE`
2. **添加前缀**：避免命名冲突
3. **不区分大小写**：提高灵活性
4. **自动类型转换**：字符串转为正确的 Python 类型

这使得我们可以用 Pythonic 的方式（小写下划线）编写代码，同时遵循环境变量的命名约定（大写下划线）。