"""
安全检查模块

检查生成的命令是否安全，防止执行危险操作。
提供多层安全验证机制。
"""

import re
from typing import List, Tuple, Set, Dict, Any
from tai.core.config import SecurityConfig
from tai.utils.logger import get_logger

logger = get_logger(__name__)


class SecurityChecker:
    """安全检查器"""
    
    def __init__(self, config: SecurityConfig):
        """初始化安全检查器
        
        Args:
            config: 安全配置对象
        """
        self.config = config
        
        # 危险命令模式
        self.dangerous_patterns = [
            # 文件删除
            r'\brm\s+(-[rf]*\s+)*/',
            r'\brm\s+(-[rf]*\s+)*\*',
            r'\brmdir\s+(-[rf]*\s+)*/',
            r'\bdel\s+/[fs]',
            
            # 系统操作
            r'\bshutdown\b',
            r'\breboot\b',
            r'\bhalt\b',
            r'\bpoweroff\b',
            
            # 磁盘操作
            r'\bdd\s+if=',
            r'\bmkfs\b',
            r'\bfdisk\b',
            r'\bparted\b',
            r'\bformat\b',
            
            # 权限操作
            r'\bchmod\s+777',
            r'\bchmod\s+\+x\s+/',
            r'\bchown\s+.*:.*\s+/',
            
            # 网络操作
            r'\bwget\s+.*\|\s*sh',
            r'\bcurl\s+.*\|\s*sh',
            r'\bwget\s+.*\|\s*bash',
            r'\bcurl\s+.*\|\s*bash',
            
            # 进程操作
            r'\bkill\s+-9\s+1\b',
            r'\bkillall\s+',
            
            # 系统文件
            r'/etc/passwd',
            r'/etc/shadow',
            r'/boot/',
            r'/sys/',
            r'/proc/sys/',
        ]
        
        # 编译危险模式
        self.compiled_patterns = [re.compile(pattern, re.IGNORECASE) for pattern in self.dangerous_patterns]
        
        # 可疑关键词
        self.suspicious_keywords = {
            'sudo', 'su', 'root', 'admin', 'password', 'passwd',
            'crontab', 'systemctl', 'service', 'mount', 'umount',
            'iptables', 'firewall', 'selinux', 'apparmor'
        }
        
        # 安全的命令前缀
        self.safe_commands = {
            'ls', 'cat', 'less', 'more', 'head', 'tail', 'grep', 'find',
            'pwd', 'whoami', 'which', 'whereis', 'man', 'help', 'echo',
            'date', 'cal', 'uptime', 'df', 'du', 'free', 'ps', 'top',
            'history', 'alias', 'type', 'file', 'stat', 'wc', 'sort',
            'uniq', 'cut', 'tr', 'sed', 'awk', 'diff', 'comm', 'join'
        }
    
    def check_command(self, command: str) -> Tuple[bool, List[str]]:
        """检查命令安全性
        
        Args:
            command: 要检查的命令
            
        Returns:
            Tuple[bool, List[str]]: (是否安全, 警告列表)
        """
        if not self.config.enable_safety_check:
            return True, []
        
        warnings = []
        
        # 基本检查
        if not command or not command.strip():
            return True, []
        
        # 长度检查
        if len(command) > self.config.max_command_length:
            warnings.append(f"命令长度超过限制 ({len(command)} > {self.config.max_command_length})")
        
        # 危险模式检查
        dangerous_matches = self._check_dangerous_patterns(command)
        warnings.extend(dangerous_matches)
        
        # 可疑关键词检查
        suspicious_matches = self._check_suspicious_keywords(command)
        warnings.extend(suspicious_matches)
        
        # 特殊字符检查
        special_char_warnings = self._check_special_characters(command)
        warnings.extend(special_char_warnings)
        
        # 管道和重定向检查
        pipe_warnings = self._check_pipes_and_redirects(command)
        warnings.extend(pipe_warnings)
        
        # 网络相关检查
        network_warnings = self._check_network_operations(command)
        warnings.extend(network_warnings)
        
        # 判断是否安全
        is_safe = len(warnings) == 0 or self._is_probably_safe(command)
        
        if warnings:
            logger.warning(f"Security warnings for command '{command}': {warnings}")
        
        return is_safe, warnings
    
    def _check_dangerous_patterns(self, command: str) -> List[str]:
        """检查危险模式
        
        Args:
            command: 命令字符串
            
        Returns:
            List[str]: 警告列表
        """
        warnings = []
        
        for pattern in self.compiled_patterns:
            if pattern.search(command):
                warnings.append(f"检测到危险操作模式: {pattern.pattern}")
        
        # 检查配置中的危险命令
        for dangerous_cmd in self.config.dangerous_commands:
            if dangerous_cmd.lower() in command.lower():
                warnings.append(f"包含危险命令: {dangerous_cmd}")
        
        return warnings
    
    def _check_suspicious_keywords(self, command: str) -> List[str]:
        """检查可疑关键词
        
        Args:
            command: 命令字符串
            
        Returns:
            List[str]: 警告列表
        """
        warnings = []
        command_lower = command.lower()
        
        found_keywords = []
        for keyword in self.suspicious_keywords:
            if keyword in command_lower:
                found_keywords.append(keyword)
        
        if found_keywords:
            warnings.append(f"包含可疑关键词: {', '.join(found_keywords)}")
        
        return warnings
    
    def _check_special_characters(self, command: str) -> List[str]:
        """检查特殊字符
        
        Args:
            command: 命令字符串
            
        Returns:
            List[str]: 警告列表
        """
        warnings = []
        
        # 检查多个分号（可能的命令注入）
        if command.count(';') > 2:
            warnings.append("包含多个命令分隔符，可能存在命令注入风险")
        
        # 检查反引号（命令替换）
        if '`' in command:
            warnings.append("包含反引号命令替换")
        
        # 检查$()命令替换
        if '$(' in command:
            warnings.append("包含$()命令替换")
        
        # 检查通配符使用
        if '*' in command and ('rm' in command.lower() or 'del' in command.lower()):
            warnings.append("删除命令中使用通配符")
        
        return warnings
    
    def _check_pipes_and_redirects(self, command: str) -> List[str]:
        """检查管道和重定向
        
        Args:
            command: 命令字符串
            
        Returns:
            List[str]: 警告列表
        """
        warnings = []
        
        # 检查危险的管道操作
        dangerous_pipes = [
            r'\|\s*sh\b',
            r'\|\s*bash\b',
            r'\|\s*zsh\b',
            r'\|\s*fish\b',
            r'\|\s*csh\b',
        ]
        
        for pattern in dangerous_pipes:
            if re.search(pattern, command, re.IGNORECASE):
                warnings.append("管道到shell解释器，可能执行恶意代码")
        
        # 检查重定向到重要文件
        important_files = [
            r'>\s*/etc/',
            r'>>\s*/etc/',
            r'>\s*/boot/',
            r'>>\s*/boot/',
            r'>\s*/sys/',
            r'>>\s*/sys/',
        ]
        
        for pattern in important_files:
            if re.search(pattern, command, re.IGNORECASE):
                warnings.append("重定向到系统重要目录")
        
        return warnings
    
    def _check_network_operations(self, command: str) -> List[str]:
        """检查网络操作
        
        Args:
            command: 命令字符串
            
        Returns:
            List[str]: 警告列表
        """
        warnings = []
        
        # 检查下载并执行
        download_execute_patterns = [
            r'wget\s+.*\s*\|\s*(sh|bash)',
            r'curl\s+.*\s*\|\s*(sh|bash)',
            r'fetch\s+.*\s*\|\s*(sh|bash)',
        ]
        
        for pattern in download_execute_patterns:
            if re.search(pattern, command, re.IGNORECASE):
                warnings.append("从网络下载并直接执行代码")
        
        # 检查可疑的网络地址
        if re.search(r'https?://[^\s]+', command):
            warnings.append("包含网络URL，请确认来源安全")
        
        return warnings
    
    def _is_probably_safe(self, command: str) -> bool:
        """判断命令是否可能安全
        
        Args:
            command: 命令字符串
            
        Returns:
            bool: 是否可能安全
        """
        # 获取命令的第一个词
        first_word = command.strip().split()[0] if command.strip() else ""
        
        # 如果是安全命令，可能是安全的
        if first_word.lower() in self.safe_commands:
            return True
        
        # 如果只是查看操作，可能是安全的
        view_operations = ['cat', 'less', 'more', 'head', 'tail', 'grep', 'find', 'ls']
        if any(op in command.lower() for op in view_operations):
            return True
        
        return False
    
    def get_security_report(self, command: str) -> Dict[str, Any]:
        """获取详细的安全报告
        
        Args:
            command: 要检查的命令
            
        Returns:
            Dict: 安全报告
        """
        is_safe, warnings = self.check_command(command)
        
        return {
            "command": command,
            "is_safe": is_safe,
            "warnings": warnings,
            "risk_level": self._assess_risk_level(warnings),
            "recommendations": self._get_recommendations(command, warnings),
            "safe_alternatives": self._suggest_safe_alternatives(command)
        }
    
    def _assess_risk_level(self, warnings: List[str]) -> str:
        """评估风险等级
        
        Args:
            warnings: 警告列表
            
        Returns:
            str: 风险等级 (low, medium, high, critical)
        """
        if not warnings:
            return "low"
        
        high_risk_keywords = ["删除", "格式化", "系统", "权限", "网络下载"]
        critical_risk_keywords = ["rm -rf", "format", "shutdown", "dd if="]
        
        warning_text = " ".join(warnings).lower()
        
        if any(keyword in warning_text for keyword in critical_risk_keywords):
            return "critical"
        elif any(keyword in warning_text for keyword in high_risk_keywords):
            return "high"
        elif len(warnings) > 2:
            return "medium"
        else:
            return "low"
    
    def _get_recommendations(self, command: str, warnings: List[str]) -> List[str]:
        """获取安全建议
        
        Args:
            command: 命令字符串
            warnings: 警告列表
            
        Returns:
            List[str]: 建议列表
        """
        recommendations = []
        
        if not warnings:
            return ["命令看起来是安全的"]
        
        if "删除" in " ".join(warnings):
            recommendations.append("删除操作前请确认文件路径和内容")
            recommendations.append("考虑先使用 ls 命令查看要删除的文件")
        
        if "网络" in " ".join(warnings):
            recommendations.append("从网络下载内容前请确认来源可信")
            recommendations.append("建议先下载到本地检查后再执行")
        
        if "权限" in " ".join(warnings):
            recommendations.append("修改权限前请确认必要性")
            recommendations.append("避免使用过于宽松的权限设置")
        
        if "系统" in " ".join(warnings):
            recommendations.append("系统级操作需要谨慎执行")
            recommendations.append("建议在测试环境中先验证")
        
        return recommendations
    
    def _suggest_safe_alternatives(self, command: str) -> List[str]:
        """建议安全的替代方案
        
        Args:
            command: 命令字符串
            
        Returns:
            List[str]: 替代方案列表
        """
        alternatives = []
        command_lower = command.lower()
        
        if "rm -rf" in command_lower:
            alternatives.append("使用 rm -i 进行交互式删除")
            alternatives.append("先使用 ls 查看要删除的内容")
        
        if "chmod 777" in command_lower:
            alternatives.append("使用更具体的权限，如 chmod 755")
            alternatives.append("只给必要的用户和组权限")
        
        if "wget" in command_lower and "|" in command:
            alternatives.append("先下载文件：wget [URL] -O filename")
            alternatives.append("检查文件内容后再执行：cat filename")
        
        return alternatives