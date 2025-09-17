# TAI - AI命令行工具

TAI是一个智能的命令行工具，能够将自然语言描述转换为可执行的shell命令。它支持多种AI模型，提供安全的命令生成和执行功能。

## 特性

- 🤖 **智能命令生成**: 使用AI将自然语言转换为shell命令
- 🔒 **安全检查**: 多层安全验证，防止危险操作
- 🚀 **多模型支持**: 支持Dashscope和VLLM两种AI模型
- 📝 **历史记录**: 自动保存命令生成历史
- 📋 **用户规则管理**: 自定义AI行为规则，个性化命令生成
- 🎯 **模板匹配**: 常见操作的快速模板匹配
- 🔄 **流式输出**: 支持实时流式命令生成
- ⚙️ **灵活配置**: 丰富的配置选项和环境变量支持

## 安装

### 使用uv安装（推荐）

```bash
# 克隆项目
git clone https://github.com/tai-team/tai.git
cd tai

# 使用uv安装依赖
uv sync

# 激活虚拟环境
source .venv/bin/activate  # Linux/macOS
# 或
.venv\\Scripts\\activate  # Windows
```

### 使用pip安装

```bash
# 克隆项目
git clone https://github.com/tai-team/tai.git
cd tai

# 安装依赖
pip install -e .
```

## 快速开始

### 1. 配置API密钥

#### Dashscope模型
```bash
export DASHSCOPE_API_KEY=your_dashscope_api_key
```

#### VLLM模型
确保VLLM服务器正在运行：
```bash
vllm serve Qwen/Qwen2.5-7B-Instruct \\
    --enable-auto-tool-choice \\
    --tool-call-parser hermes \\
    --dtype float16 \\
    --max-model-len 8192 \\
    --gpu-memory-utilization 0.9
```

### 2. 初始化配置

```bash
tai config --init
```

### 3. 生成命令

```bash
# 基本使用
tai gen "列出当前目录下的所有文件"

# 直接执行生成的命令
tai gen "查找包含python的文件" --execute

# 使用指定模型
tai gen "创建一个新的git分支" --model vllm

# 流式输出
tai gen "显示系统信息" --stream
```

## 使用示例

### 文件操作
```bash
tai gen "创建一个名为project的目录"
# 输出: mkdir -p project

tai gen "复制所有.py文件到backup目录"
# 输出: cp *.py backup/

tai gen "查找大于100MB的文件"
# 输出: find . -type f -size +100M
```

### 系统管理
```bash
tai gen "显示磁盘使用情况"
# 输出: df -h

tai gen "查看占用内存最多的进程"
# 输出: ps aux --sort=-%mem | head -10

tai gen "查找监听80端口的进程"
# 输出: lsof -i :80
```

### 文本处理
```bash
tai gen "在所有.txt文件中搜索包含error的行"
# 输出: grep -n "error" *.txt

tai gen "统计代码文件的总行数"
# 输出: find . -name "*.py" -o -name "*.js" | xargs wc -l
```

## 用户规则管理

TAI支持自定义用户规则来个性化AI的命令生成行为。用户规则会被集成到AI的系统提示中，影响命令生成的结果。

### 规则管理命令

#### 添加规则
```bash
# 添加新的用户规则
tai rule add "在生成文件操作命令时，优先使用相对路径而不是绝对路径"
tai rule add "生成git命令时，总是包含详细的提交信息"
tai rule add "处理大文件时，优先使用流式处理命令"
```

#### 查看规则
```bash
# 显示所有用户规则
tai rule list

# 输出示例:
#                              用户规则 (全部)                               
# ┏━━━━━━━━━━┳━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┓
# ┃ ID       ┃ 状态   ┃ 内容                                                 ┃
# ┡━━━━━━━━━━╇━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┩
# │ fad0724e │ ✅     │ 在生成文件操作命令时，优先使用相对路径而不是绝对路径 │
# │ fd633281 │ ✅     │ 生成git命令时，总是包含详细的提交信息                │
# └──────────┴────────┴──────────────────────────────────────────────────────┘
```

#### 管理规则
```bash
# 启用/禁用规则（使用规则ID的前8位）
tai rule toggle fad0724e

# 清空所有规则（需要确认）
tai rule clear

# 导出规则到文件
tai rule export my_rules.json

# 从文件导入规则
tai rule import my_rules.json
```

### 规则示例

以下是一些有用的用户规则示例：

```bash
# 文件操作偏好
tai rule add "生成文件操作命令时，优先使用相对路径"
tai rule add "创建目录时，总是使用 -p 参数确保父目录存在"

# Git操作规范
tai rule add "生成git提交命令时，总是包含详细的提交信息"
tai rule add "git操作前先检查当前分支状态"

# 安全性偏好
tai rule add "涉及删除操作时，优先使用交互式确认"
tai rule add "处理系统文件时，提醒使用sudo权限"

# 性能优化
tai rule add "处理大量文件时，优先使用并行处理命令"
tai rule add "网络操作时，添加超时和重试机制"
```

### 规则文件格式

导出的规则文件采用JSON格式：

```json
{
  "exported_at": "2025-09-17T10:14:35.056749",
  "rules": [
    {
      "id": "fad0724e-3112-4dbb-8b2d-502a07d8dcd5",
      "content": "在生成文件操作命令时，优先使用相对路径而不是绝对路径",
      "created_at": "2025-09-17 10:12:28.716272",
      "enabled": true
    }
  ]
}
```

## 命令行选项

### 主命令选项
```bash
tai --help                    # 显示帮助信息
tai --version                 # 显示版本信息
tai --config config.toml      # 指定配置文件
tai --verbose                 # 启用详细输出
tai --quiet                   # 静默模式
```

### gen命令选项
```bash
tai gen "描述" [选项]

选项:
  --execute, -e          直接执行生成的命令
  --model, -m MODEL      指定使用的模型 (dashscope|vllm)
  --stream, -s           流式输出
  --context CONTEXT      额外的上下文信息
```

### config命令选项
```bash
tai config [选项]

选项:
  --show                 显示当前配置
  --init                 初始化配置文件
  --model-type TYPE      设置默认模型类型
  --model-id ID          设置模型ID
```

### 其他命令
```bash
tai status                    # 显示系统状态
tai history                   # 显示历史记录
tai history --clear           # 清空历史记录
tai history --limit 20        # 显示最近20条记录

# 用户规则管理
tai rule list                 # 显示所有用户规则
tai rule add "规则内容"        # 添加新的用户规则
tai rule toggle <rule_id>     # 启用/禁用指定规则
tai rule clear                # 清空所有用户规则
tai rule export <file>        # 导出规则到文件
tai rule import <file>        # 从文件导入规则
```

## 配置

TAI支持多种配置方式，按优先级排序：

1. 命令行参数
2. 环境变量
3. 配置文件
4. 默认值

### 配置文件示例

```toml
# ~/.tai/config.toml

[model]
model_type = "dashscope"
model_id = "qwen-plus"
temperature = 0.7

[security]
enable_safety_check = true
require_confirmation = true
max_command_length = 1000

[logging]
level = "INFO"
file_path = "~/.tai/tai.log"
```

### 环境变量

```bash
# API密钥
export DASHSCOPE_API_KEY=your_api_key

# TAI配置（使用TAI_前缀）
export TAI_MODEL_TYPE=dashscope
export TAI_MODEL_ID=qwen-max
export TAI_LOGGING_LEVEL=DEBUG
```

## 安全特性

TAI内置多层安全检查机制：

### 危险命令检测
- 自动检测潜在危险的命令模式
- 黑名单过滤危险操作
- 用户确认机制

### 安全警告示例
```bash
tai gen "删除所有文件"
# ⚠️ 安全警告:
#   • 检测到危险操作模式: rm -rf
#   • 包含危险命令: rm -rf
# ⚠️ 检测到潜在危险操作，确定要执行吗？
```

### 配置安全选项
```toml
[security]
enable_safety_check = true          # 启用安全检查
require_confirmation = true         # 危险操作需要确认
max_command_length = 1000          # 命令最大长度
dangerous_commands = [             # 自定义危险命令列表
    "rm -rf",
    "sudo rm",
    "format"
]
```

## 开发

### 项目结构
```
tai/
├── tai/                    # 主包
│   ├── cli.py             # CLI入口
│   ├── core/              # 核心模块
│   │   ├── agent.py       # AI代理
│   │   ├── config.py      # 配置管理
│   │   ├── generator.py   # 命令生成器
│   │   └── models.py      # 模型管理
│   └── utils/             # 工具模块
│       ├── executor.py    # 命令执行器
│       ├── logger.py      # 日志管理
│       └── security.py    # 安全检查
├── tests/                 # 测试文件
├── docs/                  # 文档
└── pyproject.toml         # 项目配置
```

### 运行测试
```bash
# 运行所有测试
pytest

# 运行测试并生成覆盖率报告
pytest --cov=tai --cov-report=html

# 运行特定测试
pytest tests/test_agent.py
```

### 代码格式化
```bash
# 格式化代码
black tai/
isort tai/

# 类型检查
mypy tai/

# 代码检查
flake8 tai/
```

## 贡献

欢迎贡献代码！请遵循以下步骤：

1. Fork项目
2. 创建特性分支 (`git checkout -b feature/amazing-feature`)
3. 提交更改 (`git commit -m 'Add amazing feature'`)
4. 推送到分支 (`git push origin feature/amazing-feature`)
5. 创建Pull Request

## 许可证

本项目采用MIT许可证。详见 [LICENSE](LICENSE) 文件。

## 支持

- 📖 [文档](https://tai.readthedocs.io)
- 🐛 [问题反馈](https://github.com/tai-team/tai/issues)
- 💬 [讨论区](https://github.com/tai-team/tai/discussions)

## 更新日志

### v0.1.0 (2025-09-16)
- 🎉 初始版本发布
- ✨ 支持Dashscope和VLLM模型
- 🔒 内置安全检查机制
- 📝 命令历史记录功能
- ⚙️ 灵活的配置系统