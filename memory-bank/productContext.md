# Product Context

This file contains the overall context and background information for the project.

## Project Overview

**Project Name**: TAI (Terminal AI)
**Description**: AI-powered command line tool that converts natural language to executable commands
**Technology Stack**: 
- Package Manager: uv
- CLI Framework: typer  
- AI Development Framework: agno
- Supported AI Models: Dashscope, VLLM

## Core Features

1. **Natural Language to Command Translation**: Convert user prompts to shell commands
2. **Multi-Model Support**: Support for both Dashscope and VLLM AI models
3. **Pipeline Operations**: Support for complex command pipelines and chaining
4. **Safety Mechanisms**: Built-in safety checks for dangerous commands
5. **Configuration Management**: Flexible configuration system for models and settings
6. **User Rule Management**: Customizable AI behavior rules for personalized command generation

## Overall Architecture

TAI采用模块化架构设计，主要包含以下核心组件：

### 核心模块结构
```
tai/
├── cli.py              # CLI入口和命令路由
├── core/
│   ├── agent.py        # AI代理，负责与AI模型交互
│   ├── generator.py    # 命令生成器，解析和验证命令
│   ├── models.py       # 模型工厂，统一模型接口
│   └── config.py       # 配置管理器
├── utils/              # 工具函数
└── plugins/            # 插件系统（扩展功能）
```

### 架构特点
- **分层设计**: CLI层、业务逻辑层、模型适配层清晰分离
- **插件化**: 支持模型插件和功能插件扩展
- **安全优先**: 多层安全检查机制
- **异步支持**: 支持异步AI调用和命令执行

## Target Users

- Developers and system administrators
- Command line power users
- DevOps engineers
- Anyone who wants to use natural language for command line operations

## Success Metrics

- User adoption and engagement
- Command generation accuracy
- Response time performance
- Safety and security effectiveness

[2025-09-16 14:49:55] - Architecture update: 完成TAI AI命令行工具的完整架构设计和技术文档生成
[2025-09-17 11:26:09] - New feature: 完成用户规则管理功能的README.md文档更新，添加了完整的功能说明、命令示例和使用指南