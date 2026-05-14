# 智能语音助手后端API服务

## 项目简介
这是一个基于Flask的智能语音助手后端服务，支持语音识别、智能对话、语音合成和历史记录管理等功能。

## 技术栈
- Flask：Web框架
- Whisper：本地语音识别模型
- mimoAPI：智能对话引擎
- 百度语音合成API：语音合成服务
- SQLite：轻量级数据库

## 安装指南

### 1. 克隆项目
```bash
# 克隆项目到本地
```

### 2. 安装依赖
```bash
# 激活虚拟环境（Windows）
.venv\Scripts\Activate.ps1

# 安装依赖包
pip install -r requirements.txt

# 安装FFmpeg（用于音频处理）
# Windows用户可以从 https://ffmpeg.org/download.html 下载，解压后将bin目录添加到环境变量
# 或使用choco install ffmpeg
```

### 3. 配置环境变量
先复制模板，再编辑 `.env`：

```bash
copy .env.example .env
```

`.env.example` 已同步当前项目所需的百度语音合成、Whisper、FFmpeg 和数据库配置项。请只在 `.env` 中填写真实密钥：

```env
# mimoAPI 配置
MIMO_API_KEY=your_mimo_api_key
MIMO_API_URL=https://api.xiaomimimo.com/v1/chat/completions
MIMO_MODEL=mimo-v2-pro

# 百度语音合成API配置
BAIDU_APP_ID=your_baidu_app_id
BAIDU_API_KEY=your_baidu_api_key
BAIDU_SECRET_KEY=your_baidu_secret_key

# Flask配置
FLASK_APP=run.py
FLASK_ENV=development
FLASK_DEBUG=True

# FFmpeg 与 Whisper
FFMPEG_PATH=D:\path\to\ffmpeg\bin\ffmpeg.exe
WHISPER_MODEL=large-v3
WHISPER_DEVICE=cuda
WHISPER_BEAM_SIZE=1
WHISPER_BEST_OF=1

# ASR 调优
ASR_SAMPLE_RATE=16000
MIN_VOICE_SECONDS=0.1
ASR_LANGUAGE=zh
AUDIO_DIAGNOSTICS_ENABLED=0
```

### 4. 运行服务
```bash
# 启动服务（所有环境统一使用5100端口）
python run.py
```

服务将在 `http://localhost:5100` 启动。

修改 `.env` 后请重启后端进程。项目现在会在应用启动时以 `override=True` 重新读取 `backend/.env`，避免调试进程继承旧环境变量导致百度语音或 Whisper 配置不生效。

## API接口说明

### 1. 文本对话
- **URL**: `/api/chat/text`
- **Method**: `POST`
- **参数**: `user_id` (用户ID), `user_input` (用户输入文本)
- **返回**: 助手的文本回答

### 2. 语音对话
- **URL**: `/api/chat/voice`
- **Method**: `POST`
- **参数**: `user_id` (用户ID), `audio_file` (音频文件)
- **返回**: 语音识别结果、助手的文本回答、合成语音URL（可选）

### 3. 获取历史记录
- **URL**: `/api/history`
- **Method**: `GET`
- **参数**: `user_id` (用户ID), `page` (页码，默认1), `page_size` (每页条数，默认10)
- **返回**: 分页的聊天历史记录

### 4. 删除历史记录
- **URL**: `/api/history/delete`
- **Method**: `POST`
- **参数**: `user_id` (用户ID), `record_id` (记录ID，可选，不填则删除全部)
- **返回**: 删除结果

### 5. 获取音频文件
- **URL**: `/api/audio/<filename>`
- **Method**: `GET`
- **返回**: 音频文件

### 6. 清空对话上下文
- **URL**: `/api/clear_context`
- **Method**: `POST`
- **参数**: `user_id` (用户ID)
- **返回**: 清空结果

### 7. 健康检查
- **URL**: `/api/health`
- **Method**: `GET`
- **返回**: 服务健康状态

## 项目结构
```
backend/
├── app.py           # Flask应用定义
├── run.py           # 唯一启动入口
├── database.py      # 数据库操作模块
├── voice_processor.py # 语音处理模块
├── dialogue_manager.py # 对话管理模块
├── requirements.txt # 依赖清单
├── .env.example     # 环境变量模板
├── .env             # 环境变量配置
├── data/            # 数据目录（存储数据库文件）
├── uploads/         # 上传目录（临时存储用户上传的音频文件）
├── audios/          # 音频目录（存储合成的语音文件）
└── README.md        # 项目说明文档
```

## 注意事项
1. 首次运行时，Whisper模型会自动下载，可能需要一些时间。
2. 确保FFmpeg已正确安装并添加到环境变量中。
3. 在生产环境中，请使用WSGI服务器如Gunicorn运行服务。
4. 为了保护API密钥，请勿将.env文件提交到版本控制系统中。
