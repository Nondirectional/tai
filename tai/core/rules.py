"""
用户规则管理模块

提供用户自定义规则的增删改查功能，规则将被集成到AI生成命令的prompt中。
"""

import json
import uuid
from pathlib import Path
from typing import List, Optional, Dict, Any
from datetime import datetime

from .config import UserRule, get_config


class RuleManager:
    """用户规则管理器"""
    
    def __init__(self, rules_file: Optional[Path] = None):
        """初始化规则管理器
        
        Args:
            rules_file: 规则文件路径，如果为None则使用配置中的默认路径
        """
        self.config = get_config()
        self.rules_file = rules_file or self.config.get_rules_file()
        self._ensure_rules_file()
    
    def _ensure_rules_file(self) -> None:
        """确保规则文件存在"""
        self.rules_file.parent.mkdir(parents=True, exist_ok=True)
        if not self.rules_file.exists():
            self._save_rules([])
    
    def _load_rules(self) -> List[UserRule]:
        """从文件加载规则"""
        try:
            with open(self.rules_file, 'r', encoding='utf-8') as f:
                rules_data = json.load(f)
            
            rules = []
            for rule_data in rules_data:
                # 处理datetime字段
                if isinstance(rule_data.get('created_at'), str):
                    rule_data['created_at'] = datetime.fromisoformat(rule_data['created_at'])
                rules.append(UserRule(**rule_data))
            
            return rules
        except (FileNotFoundError, json.JSONDecodeError, ValueError):
            return []
    
    def _save_rules(self, rules: List[UserRule]) -> None:
        """保存规则到文件"""
        rules_data = []
        for rule in rules:
            rule_dict = rule.dict()
            # 转换datetime为ISO格式字符串
            if isinstance(rule_dict['created_at'], datetime):
                rule_dict['created_at'] = rule_dict['created_at'].isoformat()
            rules_data.append(rule_dict)
        
        with open(self.rules_file, 'w', encoding='utf-8') as f:
            json.dump(rules_data, f, ensure_ascii=False, indent=2)
    
    def add_rule(self, content: str) -> UserRule:
        """添加新规则
        
        Args:
            content: 规则内容
            
        Returns:
            UserRule: 创建的规则对象
            
        Raises:
            ValueError: 当规则内容过长或规则数量超限时
        """
        # 验证规则内容长度
        if len(content) > self.config.rules.max_rule_length:
            raise ValueError(f"规则内容过长，最大长度为 {self.config.rules.max_rule_length} 字符")
        
        # 检查规则数量限制
        rules = self._load_rules()
        if len(rules) >= self.config.rules.max_rules_count:
            raise ValueError(f"规则数量已达上限 {self.config.rules.max_rules_count}")
        
        # 创建新规则
        rule = UserRule(
            id=str(uuid.uuid4()),
            content=content.strip(),
            created_at=datetime.now(),
            enabled=True
        )
        
        rules.append(rule)
        self._save_rules(rules)
        
        return rule
    
    def list_rules(self, enabled_only: bool = False) -> List[UserRule]:
        """获取规则列表
        
        Args:
            enabled_only: 是否只返回启用的规则
            
        Returns:
            List[UserRule]: 规则列表
        """
        rules = self._load_rules()
        if enabled_only:
            rules = [rule for rule in rules if rule.enabled]
        
        # 按创建时间排序
        return sorted(rules, key=lambda x: x.created_at)
    
    def get_rule(self, rule_id: str) -> Optional[UserRule]:
        """根据ID获取规则
        
        Args:
            rule_id: 规则ID
            
        Returns:
            Optional[UserRule]: 规则对象，如果不存在则返回None
        """
        rules = self._load_rules()
        for rule in rules:
            if rule.id == rule_id:
                return rule
        return None
    
    def update_rule(self, rule_id: str, content: Optional[str] = None, 
                   enabled: Optional[bool] = None) -> bool:
        """更新规则
        
        Args:
            rule_id: 规则ID
            content: 新的规则内容
            enabled: 是否启用
            
        Returns:
            bool: 是否更新成功
        """
        rules = self._load_rules()
        
        for i, rule in enumerate(rules):
            if rule.id == rule_id:
                if content is not None:
                    if len(content) > self.config.rules.max_rule_length:
                        raise ValueError(f"规则内容过长，最大长度为 {self.config.rules.max_rule_length} 字符")
                    rule.content = content.strip()
                
                if enabled is not None:
                    rule.enabled = enabled
                
                rules[i] = rule
                self._save_rules(rules)
                return True
        
        return False
    
    def remove_rule(self, rule_id: str) -> bool:
        """删除规则
        
        Args:
            rule_id: 规则ID
            
        Returns:
            bool: 是否删除成功
        """
        rules = self._load_rules()
        original_count = len(rules)
        
        rules = [rule for rule in rules if rule.id != rule_id]
        
        if len(rules) < original_count:
            self._save_rules(rules)
            return True
        
        return False
    
    def toggle_rule(self, rule_id: str) -> Optional[bool]:
        """切换规则启用状态
        
        Args:
            rule_id: 规则ID
            
        Returns:
            Optional[bool]: 新的启用状态，如果规则不存在则返回None
        """
        rule = self.get_rule(rule_id)
        if rule is None:
            return None
        
        new_enabled = not rule.enabled
        self.update_rule(rule_id, enabled=new_enabled)
        return new_enabled
    
    def clear_rules(self) -> int:
        """清空所有规则
        
        Returns:
            int: 删除的规则数量
        """
        rules = self._load_rules()
        count = len(rules)
        self._save_rules([])
        return count
    
    def get_enabled_rules_content(self) -> List[str]:
        """获取所有启用规则的内容
        
        Returns:
            List[str]: 启用规则的内容列表
        """
        if not self.config.rules.enable_rules_in_prompt:
            return []
        
        enabled_rules = self.list_rules(enabled_only=True)
        return [rule.content for rule in enabled_rules]
    
    def export_rules(self, export_path: Path) -> int:
        """导出规则到文件
        
        Args:
            export_path: 导出文件路径
            
        Returns:
            int: 导出的规则数量
        """
        rules = self._load_rules()
        
        export_data = {
            "exported_at": datetime.now().isoformat(),
            "rules": [rule.dict() for rule in rules]
        }
        
        with open(export_path, 'w', encoding='utf-8') as f:
            json.dump(export_data, f, ensure_ascii=False, indent=2, default=str)
        
        return len(rules)
    
    def import_rules(self, import_path: Path, replace: bool = False) -> int:
        """从文件导入规则
        
        Args:
            import_path: 导入文件路径
            replace: 是否替换现有规则
            
        Returns:
            int: 导入的规则数量
        """
        with open(import_path, 'r', encoding='utf-8') as f:
            import_data = json.load(f)
        
        imported_rules = []
        for rule_data in import_data.get('rules', []):
            # 生成新的ID避免冲突
            rule_data['id'] = str(uuid.uuid4())
            if isinstance(rule_data.get('created_at'), str):
                rule_data['created_at'] = datetime.fromisoformat(rule_data['created_at'])
            imported_rules.append(UserRule(**rule_data))
        
        if replace:
            self._save_rules(imported_rules)
        else:
            existing_rules = self._load_rules()
            # 检查数量限制
            total_count = len(existing_rules) + len(imported_rules)
            if total_count > self.config.rules.max_rules_count:
                raise ValueError(f"导入后规则总数 {total_count} 将超过限制 {self.config.rules.max_rules_count}")
            
            existing_rules.extend(imported_rules)
            self._save_rules(existing_rules)
        
        return len(imported_rules)


def get_rule_manager() -> RuleManager:
    """获取规则管理器实例"""
    return RuleManager()