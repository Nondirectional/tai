# System Patterns

This file documents recurring patterns, conventions, and standards used throughout the project.

## Architectural Patterns

### 模块化架构模式
**Pattern**: 分层模块化设计
**Description**: TAI采用清晰的分层架构，将CLI层、业务逻辑层、模型适配层分离
**Implementation**:
```
tai/
├── cli.py              # CLI入口层
├── core/               # 核心业务逻辑层
│   ├── agent.py        # AI代理
│   ├── generator.py    # 命令生成器
│   ├── models.py       # 模型适配层
│   └── config.py       # 配置管理
└── utils/              # 工具层
```
**Benefits**: 高内聚低耦合，便于测试和维护

### 适配器模式
**Pattern**: 模型适配器统一接口
**Description**: 为不同AI模型提供统一的接口抽象
**Implementation**:
```python
class ModelAdapter(ABC):
    @abstractmethod
    async def generate(self, prompt: str) -> str:
        pass

class DashscopeAdapter(ModelAdapter):
    # Dashscope specific implementation
    
class VLLMAdapter(ModelAdapter):
    # VLLM specific implementation
```
**Benefits**: 易于扩展新模型，统一调用接口

### 工厂模式
**Pattern**: 模型工厂创建模式
**Description**: 通过工厂类统一创建和管理模型实例
**Implementation**:
```python
class ModelFactory:
    @staticmethod
    def create(model_name: str) -> ModelAdapter:
        if model_name == "dashscope":
            return DashscopeAdapter()
        elif model_name == "vllm":
            return VLLMAdapter()
```
**Benefits**: 集中管理模型创建逻辑，便于配置和扩展

## Code Patterns

### 异步处理模式
**Pattern**: async/await异步编程
**Description**: AI调用和命令执行采用异步模式提升性能
**Usage**: 所有AI模型调用和长时间运行的操作

### 配置管理模式
**Pattern**: 分层配置系统
**Description**: 支持文件配置、环境变量、命令行参数的优先级覆盖
**Implementation**: 使用pydantic进行配置验证和类型检查

### 错误处理模式
**Pattern**: 统一异常处理
**Description**: 定义项目特定的异常类型和处理机制
**Usage**: 所有模块都遵循统一的错误处理规范

## Testing Patterns

### 单元测试模式
**Pattern**: pytest + mock测试框架
**Description**: 使用pytest进行单元测试，mock外部依赖
**Coverage**: 目标代码覆盖率 > 95%

### 集成测试模式
**Pattern**: 端到端测试
**Description**: 测试完整的用户交互流程
**Scope**: CLI命令到AI响应的完整链路

## Security Patterns

### 命令安全检查模式
**Pattern**: 多层安全验证
**Description**: 
1. 黑名单检查危险命令
2. 正则表达式模式匹配
3. 用户确认机制
**Implementation**: 在命令生成和执行前进行多重检查

### 配置安全模式
**Pattern**: 敏感信息保护
**Description**: API密钥等敏感信息通过环境变量管理，不直接存储在配置文件中
**Usage**: 所有API密钥和认证信息