# Decision Log

This file records important decisions made during the project development process.

## Format
Each decision should include:
- Date and context
- Problem or question addressed
- Options considered
- Decision made and rationale
- Impact and consequences

## Decisions

---

### ADR-001: 模型集成方式选择
**日期**: 2025-09-16
**状态**: 已确定
**决策者**: 开发团队

**背景**: 
需要集成Dashscope和VLLM两种AI模型，原计划自行实现模型适配器。

**考虑的选项**:
1. 自行实现ModelAdapter抽象类和具体适配器
2. 直接使用agno框架提供的模型类

**最终选择**: 直接使用agno.models.dashscope.DashScope和agno.models.vllm.VLLM

**理由**:
- agno框架已经提供了完整的模型封装
- 减少重复开发工作，提高开发效率
- agno.Agent提供了统一的接口，简化集成
- 框架维护的模型类更稳定可靠
- 支持流式响应和高级功能

**实施细节**:
- 使用ModelFactory创建不同类型的Agent实例
- 通过ModelManager管理Agent的生命周期
- 环境变量管理API密钥 (DASHSCOPE_API_KEY)
- VLLM需要本地服务器运行

**影响评估**:
- 正面影响: 开发速度提升，代码量减少，稳定性提高
- 负面影响: 对agno框架依赖增强
- 风险缓解: agno是成熟的开源框架，社区活跃

---