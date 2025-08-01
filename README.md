# Twitter监控Telegram机器人

基于utrack API的Twitter账户监控Telegram机器人，支持添加、删除、查看和搜索Twitter账户监控。

## 功能特性

- 📋 **查看监控列表** - 显示当前监控的所有Twitter账户
- ➕ **添加监控账户** - 支持通过用户名或Twitter ID添加监控
- ❌ **移除监控账户** - 从监控列表中移除不需要的账户
- 🔍 **搜索账户** - 在监控列表中搜索特定账户
- 📊 **系统状态** - 查看系统运行状态和统计信息
- ⚙️ **管理员功能** - 管理员专用功能菜单
- 🔐 **白名单权限** - 只有白名单中的用户才能使用机器人

## 安装和配置

### 1. 安装依赖

```bash
pip install -r requirements.txt
```

### 2. 配置环境变量

复制 `env_example.txt` 为 `.env` 并修改配置：

```bash
cp env_example.txt .env
```

编辑 `.env` 文件：

```env
# Telegram Bot配置
TELEGRAM_BOT_TOKEN=your_bot_token_here

# utrack API配置
UTRACK_API_KEY=your_utrack_api_key_here

# Redis配置
REDIS_HOST=localhost
REDIS_PORT=6379
REDIS_DB=0
REDIS_PASSWORD=your_redis_password_here

# 管理员配置
ADMIN_IDS=7033600780,8126651173

# 默认管理员用户名（用逗号分隔，可选）
ADMIN_USERNAMES=admin1,admin2

# 日志配置
LOG_LEVEL=INFO
LOG_FILE=utrack_monitor_bot.log
```

### 3. 获取Telegram Bot Token

1. 在Telegram中找到 [@BotFather](https://t.me/BotFather)
2. 发送 `/newbot` 创建新机器人
3. 按照提示设置机器人名称和用户名
4. 获取Bot Token并填入配置文件

### 4. 获取utrack API密钥

1. 访问 [utrack.club](https://www.utrack.club)
2. 注册账户并获取API密钥
3. 将API密钥填入配置文件

## 运行机器人

```bash
python utrack_monitor_bot.py
```

## 使用说明

### 基本命令

- `/start` - 启动机器人，显示主菜单
- `/help` - 显示帮助信息
- `/stats` - 查看系统状态

### 主要功能

1. **查看监控列表**
   - 点击「📋 查看监控列表」
   - 显示当前监控的所有Twitter账户

2. **添加监控账户**
   - 点击「➕ 添加监控账户」
   - 输入Twitter用户名（如：@elonmusk）或Twitter ID
   - 支持格式：@username、username、数字ID

3. **移除监控账户**
   - 点击「❌ 移除监控账户」
   - 从列表中选择要移除的账户
   - 确认移除操作

4. **搜索账户**
   - 点击「🔍 搜索账户」
   - 输入要搜索的用户名或ID
   - 显示匹配的监控账户

5. **系统状态**
   - 点击「📊 系统状态」
   - 查看监控账户总数、API状态等信息

## API接口说明

机器人使用utrack API进行Twitter账户监控：

### 获取监控账户列表
```
GET https://www.utrack.club/api/key/watched?key=<api_key>
```

### 添加监控账户
```
POST https://www.utrack.club/api/key/watched
{
  "identifier": "username_or_id",
  "type": "username|id",
  "key": "your_api_key"
}
```

### 移除监控账户
```
DELETE https://www.utrack.club/api/key/watched
{
  "identifier": "username_or_id",
  "type": "username|id",
  "key": "your_api_key"
}
```

## 错误处理

机器人会处理各种API错误并显示友好的错误信息：

- **400** - 无效的JSON请求体
- **401** - 无效的API密钥
- **403** - 已达到最大跟踪账户限制
- **404** - 无法找到该Twitter账户
- **409** - 已经在跟踪该账户
- **500** - 服务器内部错误

## 日志

机器人会记录详细的操作日志到 `utrack_monitor_bot.log` 文件，包括：

- 用户操作记录
- API调用结果
- 错误信息
- 系统状态变化

## 权限控制

### 白名单功能
- **用户权限控制** - 只有白名单中的用户才能使用机器人
- **白名单管理** - 管理员可以添加/删除白名单用户
- **白名单查看** - 查看当前白名单中的所有用户
- **Redis存储** - 白名单数据存储在Redis中，支持持久化

## 管理员功能

管理员可以访问额外的功能：

### 基本管理员功能
- **系统统计信息** - 查看详细的系统运行状态
- **数据刷新** - 重新获取监控账户列表
- **所有监控账户列表** - 查看所有监控的Twitter账户
- **数据清理** - 清空所有监控数据（危险操作）

### 管理员管理
- **管理员列表** - 查看所有管理员ID
- **动态管理员** - 通过命令动态添加管理员

### 管理员命令
- `/admins` - 查看管理员列表和设置方法
- `/start admin1234567890` - 设置动态管理员（将1234567890替换为实际用户ID）

### 默认管理员配置
- 在 `.env` 文件中配置 `ADMIN_USERNAMES` 来设置默认管理员用户名
- 机器人启动时会自动将这些用户添加到白名单
- 格式：`ADMIN_USERNAMES=admin1,admin2,admin3`

### 权限控制
- 只有白名单中的用户才能使用机器人功能
- 只有管理员可以访问管理员菜单
- 管理员可以执行危险操作（如清空所有数据）
- 支持固定管理员（配置文件）和动态管理员（运行时添加）
- 管理员自动添加到白名单
- 默认管理员在启动时自动加入白名单

## 注意事项

1. 每个utrack API密钥最多可监控50个Twitter账户
2. 移除监控账户后，该账户的推文将不再被跟踪
3. 建议定期检查系统状态和日志
4. 请妥善保管API密钥，不要泄露给他人

## 故障排除

### 常见问题

1. **机器人无响应**
   - 检查网络连接
   - 确认Bot Token正确
   - 查看日志文件

2. **API调用失败**
   - 检查API密钥是否正确
   - 确认API密钥有足够权限
   - 检查网络连接

3. **无法添加账户**
   - 确认Twitter账户存在
   - 检查是否已达到监控限制
   - 确认账户未被重复添加

## 许可证

本项目仅供学习和个人使用。 