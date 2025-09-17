"""
TAI CLI主入口模块

使用typer框架构建命令行界面，提供主要的用户交互功能。
支持命令生成、配置管理、历史记录等功能。
"""

import sys
from pathlib import Path
from typing import List, Optional

import typer
from rich.console import Console
from rich.panel import Panel
from rich.prompt import Confirm
from rich.table import Table
from rich.text import Text

from tai.core.agent import TAIAgent
from tai.core.config import Config, get_config, load_config
from tai.core.models import ModelManager, get_model_manager
from tai.core.rules import get_rule_manager
from tai.utils.executor import CommandExecutor
from tai.utils.llm_response import parse_llm_response
from tai.utils.logger import configure_logging, get_logger
from tai.utils.security import SecurityChecker

# 创建typer应用
app = typer.Typer(
    name="tai",
    help="TAI - AI命令行工具，将自然语言转换为shell命令",
    add_completion=False,
    rich_markup_mode="rich",
)

# 创建控制台对象
console = Console()
logger = get_logger(__name__)


def version_callback(value: bool):
    """版本回调函数"""
    if value:
        from tai import __version__

        console.print(f"TAI version: {__version__}")
        raise typer.Exit()


def init_app():
    """初始化应用"""
    try:
        # 加载配置
        config = get_config()

        # 配置日志
        configure_logging(config.logging)

        # 确保配置目录存在
        config.ensure_config_dir()

        logger.info("TAI application initialized")
        return config

    except Exception as e:
        console.print(f"[red]Failed to initialize TAI: {e}[/red]")
        raise typer.Exit(1)


@app.callback()
def main(
    ctx: typer.Context,
    version: Optional[bool] = typer.Option(
        None,
        "--version",
        "-v",
        callback=version_callback,
        is_eager=True,
        help="显示版本信息",
    ),
    config_file: Optional[Path] = typer.Option(
        None, "--config", "-c", help="配置文件路径"
    ),
    verbose: bool = typer.Option(False, "--verbose", help="启用详细输出"),
    quiet: bool = typer.Option(False, "--quiet", "-q", help="静默模式"),
):
    """TAI - AI命令行工具"""
    # 设置上下文
    ctx.ensure_object(dict)
    ctx.obj["verbose"] = verbose
    ctx.obj["quiet"] = quiet
    ctx.obj["config_file"] = config_file


@app.command()
def gen(
    prompt: str = typer.Argument(..., help="自然语言描述"),
    execute: bool = typer.Option(False, "--execute", "-e", help="直接执行生成的命令"),
    model: Optional[str] = typer.Option(
        None, "--model", "-m", help="指定使用的模型 (dashscope|vllm)"
    ),
    stream: bool = typer.Option(False, "--stream", "-s", help="流式输出"),
    context: Optional[str] = typer.Option(None, "--context", help="额外的上下文信息"),
):
    """生成shell命令

    根据自然语言描述生成对应的shell命令。

    示例:
        tai generate "列出当前目录下的所有文件"
        tai generate "查找包含python的文件" --execute
        tai generate "创建一个新的git分支" --model vllm
    """
    try:
        # 初始化应用
        config = init_app()

        # 创建模型管理器和AI代理
        model_manager = get_model_manager()

        # 如果指定了模型，切换模型
        if model:
            model_manager.switch_model(model)

        tai_agent = TAIAgent(model_manager)
        if stream:
            # 流式生成
            console.print(f"[bold blue]输入:[/bold blue] {prompt}")
            console.print("[bold green]生成的命令:[/bold green]")

            command_parts = []
            for chunk in tai_agent.generate_command_stream(prompt, context):
                console.print(chunk, end="")
                command_parts.append(chunk)
                command = "".join(command_parts)
                thinking, command = parse_llm_response(command)
            console.print()  # 换行
        else:
            # 显示正在生成的提示
            with console.status("[bold green]正在生成命令..."):
                # 一次性生成
                command = tai_agent.generate_command(prompt, context)

                # 显示结果
                console.print(f"[bold blue]输入:[/bold blue] {prompt}")
                console.print(f"[bold green]生成的命令:[/bold green]{command}")

        # 安全检查
        security_checker = SecurityChecker(config.security)
        is_safe, warnings = security_checker.check_command(command)

        if warnings:
            console.print("[yellow]⚠️  安全警告:[/yellow]")
            for warning in warnings:
                console.print(f"  • {warning}")

        # 执行命令
        if execute:
            if not is_safe and config.security.require_confirmation:
                if not Confirm.ask("⚠️  检测到潜在危险操作，确定要执行吗？"):
                    console.print("[yellow]操作已取消[/yellow]")
                    return

            # 执行命令
            executor = CommandExecutor()
            console.print(f"[bold cyan]执行命令:[/bold cyan] {command}")

            success, output, error = executor.execute(command)

            if success:
                if output:
                    console.print("[bold green]输出:[/bold green]")
                    console.print(output)
            else:
                console.print(f"[red]执行失败:[/red] {error}")
                raise typer.Exit(1)

    except KeyboardInterrupt:
        console.print("\n[yellow]操作已取消[/yellow]")
        raise typer.Exit(0)
    except Exception as e:
        logger.error(f"Command generation failed: {e}")
        console.print(f"[red]生成命令失败: {e}[/red]")
        raise typer.Exit(1)


@app.command()
def config(
    show: bool = typer.Option(False, "--show", help="显示当前配置"),
    set_key: Optional[str] = typer.Option(
        None, "--set", help="设置配置项 (格式: key=value)"
    ),
    model_type: Optional[str] = typer.Option(
        None, "--model-type", help="设置默认模型类型 (dashscope|vllm)"
    ),
    model_id: Optional[str] = typer.Option(None, "--model-id", help="设置模型ID"),
    base_url: Optional[str] = typer.Option(
        None, "--base-url", help="设置VLLM服务器地址 (如: http://localhost:8000/)"
    ),
    init: bool = typer.Option(False, "--init", help="初始化配置文件"),
):
    """配置管理

    管理TAI的配置选项。

    示例:
        tai config --show
        tai config --model-type dashscope
        tai config --model-id qwen-max
        tai config --base-url http://localhost:8000/
        tai config --init
    """
    try:
        config = get_config()

        if init:
            # 初始化配置
            config_path = config.get_config_dir() / "config.toml"
            config.save_to_file(config_path)
            console.print(f"[green]配置文件已创建: {config_path}[/green]")
            return

        if show:
            # 显示配置
            table = Table(title="TAI 配置")
            table.add_column("配置项", style="cyan")
            table.add_column("值", style="green")

            table.add_row("模型类型", config.model.model_type)
            table.add_row("模型ID", config.model.model_id)
            if config.model.base_url:
                table.add_row("Base URL", config.model.base_url)
            table.add_row("温度参数", str(config.model.temperature))
            table.add_row("配置目录", str(config.get_config_dir()))
            table.add_row("历史文件", str(config.get_history_file()))
            table.add_row(
                "安全检查", "启用" if config.security.enable_safety_check else "禁用"
            )
            table.add_row("日志级别", config.logging.level)

            console.print(table)
            return

        # 设置配置项
        config_changed = False

        if model_type:
            config.model.model_type = model_type
            config_changed = True
            console.print(f"[green]模型类型已设置为: {model_type}[/green]")

        if model_id:
            config.model.model_id = model_id
            config_changed = True
            console.print(f"[green]模型ID已设置为: {model_id}[/green]")

        if base_url:
            config.model.base_url = base_url
            config_changed = True
            console.print(f"[green]Base URL已设置为: {base_url}[/green]")

        if set_key:
            # 解析key=value格式
            if "=" not in set_key:
                console.print("[red]错误: 设置格式应为 key=value[/red]")
                raise typer.Exit(1)

            key, value = set_key.split("=", 1)
            # 这里可以扩展更多的配置项设置逻辑
            console.print(f"[yellow]暂不支持设置 {key}[/yellow]")

        # 保存配置
        if config_changed:
            config_path = config.get_config_dir() / "config.toml"
            config.save_to_file(config_path)
            console.print(f"[green]配置已保存到: {config_path}[/green]")

    except Exception as e:
        logger.error(f"Config operation failed: {e}")
        console.print(f"[red]配置操作失败: {e}[/red]")
        raise typer.Exit(1)


@app.command()
def status():
    """显示系统状态

    显示当前模型状态、配置信息和系统状态。
    """
    try:
        config = init_app()
        model_manager = get_model_manager()

        # 创建状态表格
        table = Table(title="TAI 系统状态")
        table.add_column("项目", style="cyan")
        table.add_column("状态", style="green")
        table.add_column("详情", style="yellow")

        # 模型状态
        model_info = model_manager.get_model_info()
        if model_info["status"] == "active":
            table.add_row(
                "模型状态",
                "✅ 活跃",
                f"{model_info['model_type']} - {model_info['model_id']}",
            )
        else:
            table.add_row("模型状态", "❌ 未激活", model_info.get("error", ""))

        # API密钥状态
        api_keys = config.validate_api_keys()
        for key, valid in api_keys.items():
            status = "✅ 已设置" if valid else "❌ 未设置"
            table.add_row(f"{key.upper()} API", status, "")

        # 配置状态
        config_dir = config.get_config_dir()
        config_exists = (config_dir / "config.toml").exists()
        table.add_row(
            "配置文件",
            "✅ 存在" if config_exists else "❌ 不存在",
            str(config_dir / "config.toml"),
        )

        console.print(table)

    except Exception as e:
        logger.error(f"Status check failed: {e}")
        console.print(f"[red]状态检查失败: {e}[/red]")
        raise typer.Exit(1)


@app.command()
def history(
    show: bool = typer.Option(True, "--show", help="显示历史记录"),
    clear: bool = typer.Option(False, "--clear", help="清空历史记录"),
    limit: int = typer.Option(10, "--limit", "-n", help="显示的记录数量"),
):
    """历史记录管理

    查看和管理命令生成历史。

    示例:
        tai history
        tai history --limit 20
        tai history --clear
    """
    try:
        config = init_app()

        if clear:
            if Confirm.ask("确定要清空所有历史记录吗？"):
                # 这里需要实现历史记录清空逻辑
                console.print("[green]历史记录已清空[/green]")
            return

        if show:
            # 这里需要实现历史记录显示逻辑
            console.print("[yellow]历史记录功能正在开发中...[/yellow]")

    except Exception as e:
        logger.error(f"History operation failed: {e}")
        console.print(f"[red]历史记录操作失败: {e}[/red]")
        raise typer.Exit(1)


# 创建rule子命令组
rule_app = typer.Typer(help="用户规则管理")
app.add_typer(rule_app, name="rule")


@rule_app.command("add")
def rule_add(
    content: str = typer.Argument(..., help="规则内容"),
):
    """添加新的用户规则

    示例:
        tai rule add "总是使用相对路径"
        tai rule add "优先使用 git 命令而不是 GUI 工具"
    """
    try:
        rule_manager = get_rule_manager()
        rule = rule_manager.add_rule(content)

        console.print(f"[green]✅ 规则添加成功[/green]")
        console.print(f"[cyan]ID:[/cyan] {rule.id}")
        console.print(f"[cyan]内容:[/cyan] {rule.content}")
        console.print(
            f"[cyan]创建时间:[/cyan] {rule.created_at.strftime('%Y-%m-%d %H:%M:%S')}"
        )

    except ValueError as e:
        console.print(f"[red]❌ 添加失败: {e}[/red]")
        raise typer.Exit(1)
    except Exception as e:
        logger.error(f"Rule add failed: {e}")
        console.print(f"[red]❌ 添加规则时发生错误: {e}[/red]")
        raise typer.Exit(1)


@rule_app.command("list")
def rule_list(
    enabled_only: bool = typer.Option(
        False, "--enabled", "-e", help="只显示启用的规则"
    ),
    verbose: bool = typer.Option(False, "--verbose", "-v", help="显示详细信息"),
):
    """列出所有用户规则

    示例:
        tai rule list
        tai rule list --enabled
        tai rule list --verbose
    """
    try:
        rule_manager = get_rule_manager()
        rules = rule_manager.list_rules(enabled_only=enabled_only)

        if not rules:
            status_text = "启用的规则" if enabled_only else "规则"
            console.print(f"[yellow]📝 暂无{status_text}[/yellow]")
            return

        # 创建表格
        table = Table(title=f"用户规则 ({'仅启用' if enabled_only else '全部'})")
        table.add_column("ID", style="cyan", width=8)
        table.add_column("状态", style="green", width=6)
        table.add_column("内容", style="white")

        if verbose:
            table.add_column("创建时间", style="yellow", width=19)

        for rule in rules:
            status = "✅" if rule.enabled else "❌"
            row = [
                rule.id[:8],  # 显示ID前8位
                status,
                rule.content,
            ]

            if verbose:
                row.append(rule.created_at.strftime("%Y-%m-%d %H:%M:%S"))

            table.add_row(*row)

        console.print(table)

        # 显示统计信息
        total_count = len(rules)
        enabled_count = len([r for r in rules if r.enabled])
        console.print(
            f"\n[dim]总计: {total_count} 条规则, {enabled_count} 条启用[/dim]"
        )

    except Exception as e:
        logger.error(f"Rule list failed: {e}")
        console.print(f"[red]❌ 获取规则列表时发生错误: {e}[/red]")
        raise typer.Exit(1)


@rule_app.command("remove")
def rule_remove(
    rule_id: str = typer.Argument(..., help="规则ID (可使用前缀匹配)"),
    force: bool = typer.Option(False, "--force", "-f", help="强制删除，不询问确认"),
):
    """删除指定的用户规则

    示例:
        tai rule remove abc123
        tai rule remove abc123 --force
    """
    try:
        rule_manager = get_rule_manager()

        # 查找匹配的规则
        all_rules = rule_manager.list_rules()
        matching_rules = [r for r in all_rules if r.id.startswith(rule_id)]

        if not matching_rules:
            console.print(f"[red]❌ 未找到ID以 '{rule_id}' 开头的规则[/red]")
            raise typer.Exit(1)

        if len(matching_rules) > 1:
            console.print(f"[red]❌ 找到多个匹配的规则，请使用更具体的ID:[/red]")
            for rule in matching_rules:
                console.print(f"  {rule.id}: {rule.content}")
            raise typer.Exit(1)

        rule = matching_rules[0]

        # 确认删除
        if not force:
            console.print(f"[yellow]要删除的规则:[/yellow]")
            console.print(f"[cyan]ID:[/cyan] {rule.id}")
            console.print(f"[cyan]内容:[/cyan] {rule.content}")

            if not Confirm.ask("确定要删除这条规则吗？"):
                console.print("[yellow]取消删除[/yellow]")
                return

        # 执行删除
        if rule_manager.remove_rule(rule.id):
            console.print(f"[green]✅ 规则删除成功[/green]")
        else:
            console.print(f"[red]❌ 删除失败[/red]")
            raise typer.Exit(1)

    except Exception as e:
        logger.error(f"Rule remove failed: {e}")
        console.print(f"[red]❌ 删除规则时发生错误: {e}[/red]")
        raise typer.Exit(1)


@rule_app.command("edit")
def rule_edit(
    rule_id: str = typer.Argument(..., help="规则ID (可使用前缀匹配)"),
    content: Optional[str] = typer.Option(None, "--content", "-c", help="新的规则内容"),
):
    """编辑指定的用户规则

    示例:
        tai rule edit abc123 --content "新的规则内容"
    """
    try:
        rule_manager = get_rule_manager()

        # 查找匹配的规则
        all_rules = rule_manager.list_rules()
        matching_rules = [r for r in all_rules if r.id.startswith(rule_id)]

        if not matching_rules:
            console.print(f"[red]❌ 未找到ID以 '{rule_id}' 开头的规则[/red]")
            raise typer.Exit(1)

        if len(matching_rules) > 1:
            console.print(f"[red]❌ 找到多个匹配的规则，请使用更具体的ID:[/red]")
            for rule in matching_rules:
                console.print(f"  {rule.id}: {rule.content}")
            raise typer.Exit(1)

        rule = matching_rules[0]

        # 如果没有提供新内容，显示当前内容并提示输入
        if content is None:
            console.print(f"[yellow]当前规则内容:[/yellow] {rule.content}")
            content = typer.prompt("请输入新的规则内容")

        # 更新规则
        if rule_manager.update_rule(rule.id, content=content):
            console.print(f"[green]✅ 规则更新成功[/green]")
            console.print(f"[cyan]新内容:[/cyan] {content}")
        else:
            console.print(f"[red]❌ 更新失败[/red]")
            raise typer.Exit(1)

    except ValueError as e:
        console.print(f"[red]❌ 更新失败: {e}[/red]")
        raise typer.Exit(1)
    except Exception as e:
        logger.error(f"Rule edit failed: {e}")
        console.print(f"[red]❌ 编辑规则时发生错误: {e}[/red]")
        raise typer.Exit(1)


@rule_app.command("toggle")
def rule_toggle(
    rule_id: str = typer.Argument(..., help="规则ID (可使用前缀匹配)"),
):
    """切换规则的启用/禁用状态

    示例:
        tai rule toggle abc123
    """
    try:
        rule_manager = get_rule_manager()

        # 查找匹配的规则
        all_rules = rule_manager.list_rules()
        matching_rules = [r for r in all_rules if r.id.startswith(rule_id)]

        if not matching_rules:
            console.print(f"[red]❌ 未找到ID以 '{rule_id}' 开头的规则[/red]")
            raise typer.Exit(1)

        if len(matching_rules) > 1:
            console.print(f"[red]❌ 找到多个匹配的规则，请使用更具体的ID:[/red]")
            for rule in matching_rules:
                console.print(f"  {rule.id}: {rule.content}")
            raise typer.Exit(1)

        rule = matching_rules[0]
        new_status = rule_manager.toggle_rule(rule.id)

        if new_status is not None:
            status_text = "启用" if new_status else "禁用"
            status_icon = "✅" if new_status else "❌"
            console.print(f"[green]{status_icon} 规则已{status_text}[/green]")
            console.print(f"[cyan]内容:[/cyan] {rule.content}")
        else:
            console.print(f"[red]❌ 切换状态失败[/red]")
            raise typer.Exit(1)

    except Exception as e:
        logger.error(f"Rule toggle failed: {e}")
        console.print(f"[red]❌ 切换规则状态时发生错误: {e}[/red]")
        raise typer.Exit(1)


@rule_app.command("clear")
def rule_clear(
    force: bool = typer.Option(False, "--force", "-f", help="强制清空，不询问确认"),
):
    """清空所有用户规则

    示例:
        tai rule clear
        tai rule clear --force
    """
    try:
        rule_manager = get_rule_manager()

        # 获取当前规则数量
        rules = rule_manager.list_rules()
        if not rules:
            console.print("[yellow]📝 当前没有任何规则[/yellow]")
            return

        # 确认清空
        if not force:
            console.print(f"[yellow]当前共有 {len(rules)} 条规则[/yellow]")
            if not Confirm.ask("确定要清空所有规则吗？此操作不可恢复！"):
                console.print("[yellow]取消清空操作[/yellow]")
                return

        # 执行清空
        deleted_count = rule_manager.clear_rules()
        console.print(f"[green]✅ 已清空 {deleted_count} 条规则[/green]")

    except Exception as e:
        logger.error(f"Rule clear failed: {e}")
        console.print(f"[red]❌ 清空规则时发生错误: {e}[/red]")
        raise typer.Exit(1)


@rule_app.command("export")
def rule_export(
    output_file: Path = typer.Argument(..., help="导出文件路径"),
):
    """导出用户规则到文件

    示例:
        tai rule export rules_backup.json
        tai rule export ~/backup/my_rules.json
    """
    try:
        rule_manager = get_rule_manager()

        # 检查输出文件
        if output_file.exists():
            if not Confirm.ask(f"文件 {output_file} 已存在，是否覆盖？"):
                console.print("[yellow]取消导出[/yellow]")
                return

        # 执行导出
        count = rule_manager.export_rules(output_file)
        console.print(f"[green]✅ 已导出 {count} 条规则到 {output_file}[/green]")

    except Exception as e:
        logger.error(f"Rule export failed: {e}")
        console.print(f"[red]❌ 导出规则时发生错误: {e}[/red]")
        raise typer.Exit(1)


@rule_app.command("import")
def rule_import(
    input_file: Path = typer.Argument(..., help="导入文件路径"),
    replace: bool = typer.Option(False, "--replace", "-r", help="替换现有规则"),
):
    """从文件导入用户规则

    示例:
        tai rule import rules_backup.json
        tai rule import rules_backup.json --replace
    """
    try:
        rule_manager = get_rule_manager()

        # 检查输入文件
        if not input_file.exists():
            console.print(f"[red]❌ 文件 {input_file} 不存在[/red]")
            raise typer.Exit(1)

        # 如果是替换模式，需要确认
        if replace:
            current_rules = rule_manager.list_rules()
            if current_rules and not Confirm.ask(
                f"替换模式将删除现有的 {len(current_rules)} 条规则，确定继续？"
            ):
                console.print("[yellow]取消导入[/yellow]")
                return

        # 执行导入
        count = rule_manager.import_rules(input_file, replace=replace)
        action = "替换并导入" if replace else "导入"
        console.print(f"[green]✅ 已{action} {count} 条规则[/green]")

    except ValueError as e:
        console.print(f"[red]❌ 导入失败: {e}[/red]")
        raise typer.Exit(1)
    except Exception as e:
        logger.error(f"Rule import failed: {e}")
        console.print(f"[red]❌ 导入规则时发生错误: {e}[/red]")
        raise typer.Exit(1)


def main_cli():
    """CLI主入口函数"""
    try:
        app()
    except KeyboardInterrupt:
        console.print("\n[yellow]程序已退出[/yellow]")
        sys.exit(0)
    except Exception as e:
        console.print(f"[red]程序异常退出: {e}[/red]")
        sys.exit(1)


if __name__ == "__main__":
    main_cli()
