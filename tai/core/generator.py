"""
命令生成器模块

处理复杂的命令生成逻辑，包括多步骤命令分解、上下文管理等。
"""

import re
from typing import List, Dict, Any, Optional, Tuple
from tai.core.agent import TAIAgent
from tai.utils.security import SecurityChecker
from tai.utils.logger import get_logger

logger = get_logger(__name__)


class CommandGenerator:
    """命令生成器"""
    
    def __init__(self, tai_agent: TAIAgent, security_checker: SecurityChecker):
        """初始化命令生成器
        
        Args:
            tai_agent: TAI代理实例
            security_checker: 安全检查器实例
        """
        self.tai_agent = tai_agent
        self.security_checker = security_checker
        
        # 命令模板
        self.command_templates = {
            "file_operations": {
                "list": "ls -la {path}",
                "create_dir": "mkdir -p {path}",
                "remove_file": "rm {path}",
                "copy": "cp {source} {dest}",
                "move": "mv {source} {dest}",
            },
            "text_processing": {
                "search": "grep -r '{pattern}' {path}",
                "replace": "sed -i 's/{old}/{new}/g' {file}",
                "count_lines": "wc -l {file}",
            },
            "system_info": {
                "disk_usage": "df -h",
                "memory_usage": "free -h",
                "process_list": "ps aux",
                "system_info": "uname -a",
            }
        }
        
        # 常见操作映射
        self.operation_patterns = {
            r"列出|显示.*文件": "file_operations.list",
            r"创建.*目录|新建.*文件夹": "file_operations.create_dir",
            r"删除.*文件": "file_operations.remove_file",
            r"复制.*文件": "file_operations.copy",
            r"移动.*文件": "file_operations.move",
            r"搜索|查找": "text_processing.search",
            r"替换": "text_processing.replace",
            r"统计.*行数": "text_processing.count_lines",
            r"磁盘.*使用|空间": "system_info.disk_usage",
            r"内存.*使用": "system_info.memory_usage",
            r"进程.*列表": "system_info.process_list",
            r"系统.*信息": "system_info.system_info",
        }
    
    def generate_command(
        self, 
        prompt: str, 
        context: Optional[str] = None,
        use_templates: bool = True
    ) -> Dict[str, Any]:
        """生成命令
        
        Args:
            prompt: 用户输入的自然语言描述
            context: 可选的上下文信息
            use_templates: 是否使用模板匹配
            
        Returns:
            Dict: 生成结果，包含命令、安全检查结果等
        """
        try:
            logger.info(f"Generating command for prompt: {prompt}")
            
            # 尝试模板匹配
            template_result = None
            if use_templates:
                template_result = self._try_template_matching(prompt)
            
            # 如果模板匹配成功，使用模板结果
            if template_result:
                command = template_result["command"]
                generation_method = "template"
                logger.info(f"Used template matching: {template_result['template']}")
            else:
                # 使用AI生成
                command = self.tai_agent.generate_command(prompt, context)
                generation_method = "ai"
                logger.info("Used AI generation")
            
            # 安全检查
            is_safe, warnings = self.security_checker.check_command(command)
            
            # 分析命令复杂度
            complexity = self._analyze_command_complexity(command)
            
            # 提取命令步骤
            steps = self._extract_command_steps(command)
            
            result = {
                "command": command,
                "is_safe": is_safe,
                "warnings": warnings,
                "generation_method": generation_method,
                "complexity": complexity,
                "steps": steps,
                "template_used": template_result["template"] if template_result else None,
                "context": context
            }
            
            logger.info(f"Command generation completed: {command}")
            return result
            
        except Exception as e:
            logger.error(f"Failed to generate command: {e}")
            raise
    
    def generate_command_stream(
        self, 
        prompt: str, 
        context: Optional[str] = None
    ) -> Dict[str, Any]:
        """流式生成命令
        
        Args:
            prompt: 用户输入的自然语言描述
            context: 可选的上下文信息
            
        Returns:
            Dict: 包含生成器和元数据的结果
        """
        try:
            logger.info(f"Starting streaming command generation for prompt: {prompt}")
            
            # 创建流式生成器
            stream_generator = self.tai_agent.generate_command_stream(prompt, context)
            
            return {
                "stream": stream_generator,
                "generation_method": "ai_stream",
                "context": context
            }
            
        except Exception as e:
            logger.error(f"Failed to start streaming command generation: {e}")
            raise
    
    def _try_template_matching(self, prompt: str) -> Optional[Dict[str, Any]]:
        """尝试模板匹配
        
        Args:
            prompt: 用户输入
            
        Returns:
            Optional[Dict]: 匹配结果
        """
        prompt_lower = prompt.lower()
        
        for pattern, template_path in self.operation_patterns.items():
            if re.search(pattern, prompt_lower):
                # 解析模板路径
                category, operation = template_path.split('.')
                template = self.command_templates.get(category, {}).get(operation)
                
                if template:
                    # 提取参数
                    params = self._extract_template_params(prompt, pattern)
                    
                    try:
                        # 格式化模板
                        command = template.format(**params)
                        return {
                            "command": command,
                            "template": template_path,
                            "params": params
                        }
                    except KeyError as e:
                        logger.warning(f"Template formatting failed, missing param: {e}")
                        continue
        
        return None
    
    def _extract_template_params(self, prompt: str, pattern: str) -> Dict[str, str]:
        """从提示中提取模板参数
        
        Args:
            prompt: 用户输入
            pattern: 匹配模式
            
        Returns:
            Dict: 参数字典
        """
        params = {}
        
        # 提取路径参数
        path_patterns = [
            r'(?:在|从|到)\s*([^\s]+)',
            r'文件\s*([^\s]+)',
            r'目录\s*([^\s]+)',
            r'路径\s*([^\s]+)',
        ]
        
        for path_pattern in path_patterns:
            match = re.search(path_pattern, prompt)
            if match:
                params['path'] = match.group(1)
                break
        
        # 如果没有找到路径，使用默认值
        if 'path' not in params:
            params['path'] = '.'
        
        # 提取其他常见参数
        # 搜索模式
        search_match = re.search(r'搜索|查找\s*["\']([^"\']+)["\']', prompt)
        if search_match:
            params['pattern'] = search_match.group(1)
        
        # 源文件和目标文件
        copy_match = re.search(r'复制\s*([^\s]+)\s*到\s*([^\s]+)', prompt)
        if copy_match:
            params['source'] = copy_match.group(1)
            params['dest'] = copy_match.group(2)
        
        move_match = re.search(r'移动\s*([^\s]+)\s*到\s*([^\s]+)', prompt)
        if move_match:
            params['source'] = move_match.group(1)
            params['dest'] = move_match.group(2)
        
        # 替换参数
        replace_match = re.search(r'替换\s*["\']([^"\']+)["\']\s*为\s*["\']([^"\']+)["\']', prompt)
        if replace_match:
            params['old'] = replace_match.group(1)
            params['new'] = replace_match.group(2)
        
        # 文件参数
        file_match = re.search(r'文件\s*([^\s]+)', prompt)
        if file_match:
            params['file'] = file_match.group(1)
        
        return params
    
    def _analyze_command_complexity(self, command: str) -> Dict[str, Any]:
        """分析命令复杂度
        
        Args:
            command: 命令字符串
            
        Returns:
            Dict: 复杂度分析结果
        """
        complexity = {
            "level": "simple",
            "factors": [],
            "score": 0
        }
        
        score = 0
        factors = []
        
        # 检查管道
        pipe_count = command.count('|')
        if pipe_count > 0:
            score += pipe_count * 2
            factors.append(f"包含{pipe_count}个管道")
        
        # 检查重定向
        redirect_count = command.count('>') + command.count('<')
        if redirect_count > 0:
            score += redirect_count
            factors.append(f"包含{redirect_count}个重定向")
        
        # 检查命令链
        chain_count = command.count('&&') + command.count('||') + command.count(';')
        if chain_count > 0:
            score += chain_count * 2
            factors.append(f"包含{chain_count}个命令链接")
        
        # 检查循环和条件
        if re.search(r'\b(for|while|if|case)\b', command):
            score += 5
            factors.append("包含控制结构")
        
        # 检查函数定义
        if re.search(r'\w+\s*\(\s*\)', command):
            score += 3
            factors.append("包含函数调用")
        
        # 检查变量使用
        var_count = len(re.findall(r'\$\w+|\$\{[^}]+\}', command))
        if var_count > 0:
            score += var_count
            factors.append(f"使用{var_count}个变量")
        
        # 确定复杂度等级
        if score == 0:
            complexity["level"] = "simple"
        elif score <= 3:
            complexity["level"] = "moderate"
        elif score <= 8:
            complexity["level"] = "complex"
        else:
            complexity["level"] = "very_complex"
        
        complexity["score"] = score
        complexity["factors"] = factors
        
        return complexity
    
    def _extract_command_steps(self, command: str) -> List[Dict[str, Any]]:
        """提取命令步骤
        
        Args:
            command: 命令字符串
            
        Returns:
            List[Dict]: 步骤列表
        """
        steps = []
        
        # 按分隔符分割命令
        separators = ['&&', '||', ';', '|']
        current_command = command
        
        for separator in separators:
            if separator in current_command:
                parts = current_command.split(separator)
                for i, part in enumerate(parts):
                    part = part.strip()
                    if part:
                        steps.append({
                            "step": i + 1,
                            "command": part,
                            "separator": separator if i < len(parts) - 1 else None,
                            "description": self._describe_command_step(part)
                        })
                break
        
        # 如果没有分隔符，整个命令作为一个步骤
        if not steps:
            steps.append({
                "step": 1,
                "command": command.strip(),
                "separator": None,
                "description": self._describe_command_step(command.strip())
            })
        
        return steps
    
    def _describe_command_step(self, command: str) -> str:
        """描述命令步骤
        
        Args:
            command: 命令字符串
            
        Returns:
            str: 步骤描述
        """
        command = command.strip()
        if not command:
            return "空命令"
        
        first_word = command.split()[0].lower()
        
        descriptions = {
            'ls': '列出文件和目录',
            'cd': '切换目录',
            'pwd': '显示当前目录',
            'mkdir': '创建目录',
            'rmdir': '删除空目录',
            'rm': '删除文件或目录',
            'cp': '复制文件或目录',
            'mv': '移动或重命名文件',
            'find': '查找文件或目录',
            'grep': '搜索文本内容',
            'cat': '显示文件内容',
            'less': '分页显示文件内容',
            'head': '显示文件开头',
            'tail': '显示文件结尾',
            'sort': '排序文本',
            'uniq': '去除重复行',
            'wc': '统计文本',
            'cut': '提取文本列',
            'sed': '编辑文本流',
            'awk': '处理文本数据',
            'tar': '打包或解包文件',
            'gzip': '压缩文件',
            'wget': '下载文件',
            'curl': '传输数据',
            'git': 'Git版本控制操作',
            'docker': 'Docker容器操作',
            'npm': 'Node.js包管理',
            'pip': 'Python包管理',
            'python': '执行Python脚本',
            'node': '执行Node.js脚本',
            'java': '执行Java程序',
            'gcc': '编译C程序',
            'make': '构建项目',
            'ps': '显示进程信息',
            'kill': '终止进程',
            'top': '显示系统进程',
            'df': '显示磁盘使用情况',
            'du': '显示目录大小',
            'free': '显示内存使用情况',
            'uname': '显示系统信息',
            'whoami': '显示当前用户',
            'chmod': '修改文件权限',
            'chown': '修改文件所有者',
            'sudo': '以管理员权限执行',
        }
        
        return descriptions.get(first_word, f'执行 {first_word} 命令')
    
    def suggest_improvements(self, command: str) -> List[str]:
        """建议命令改进
        
        Args:
            command: 命令字符串
            
        Returns:
            List[str]: 改进建议列表
        """
        suggestions = []
        
        # 检查常见的改进点
        if 'rm' in command and '-i' not in command:
            suggestions.append("添加 -i 选项进行交互式删除确认")
        
        if 'cp' in command and '-i' not in command:
            suggestions.append("添加 -i 选项避免意外覆盖文件")
        
        if 'mv' in command and '-i' not in command:
            suggestions.append("添加 -i 选项避免意外覆盖文件")
        
        if re.search(r'find\s+/', command) and '-type' not in command:
            suggestions.append("考虑添加 -type 选项指定查找类型")
        
        if 'grep' in command and '--color' not in command:
            suggestions.append("添加 --color=auto 选项高亮显示匹配结果")
        
        if '|' in command and 'less' not in command and 'more' not in command:
            suggestions.append("考虑添加 | less 进行分页显示")
        
        return suggestions