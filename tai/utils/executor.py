"""
命令执行模块

安全地执行shell命令，提供输出捕获和错误处理。
"""

import os
import subprocess
import shlex
import signal
import threading
from typing import Tuple, Optional, List, Dict, Any
from pathlib import Path
from tai.utils.logger import get_logger

logger = get_logger(__name__)


class CommandExecutor:
    """命令执行器"""
    
    def __init__(self, timeout: int = 30, working_dir: Optional[str] = None):
        """初始化命令执行器
        
        Args:
            timeout: 命令执行超时时间（秒）
            working_dir: 工作目录
        """
        self.timeout = timeout
        self.working_dir = Path(working_dir) if working_dir else Path.cwd()
        self.current_process: Optional[subprocess.Popen] = None
        self._lock = threading.Lock()
    
    def execute(
        self, 
        command: str, 
        capture_output: bool = True,
        shell: bool = True,
        env: Optional[Dict[str, str]] = None
    ) -> Tuple[bool, str, str]:
        """执行命令
        
        Args:
            command: 要执行的命令
            capture_output: 是否捕获输出
            shell: 是否使用shell执行
            env: 环境变量
            
        Returns:
            Tuple[bool, str, str]: (是否成功, 标准输出, 错误输出)
        """
        try:
            logger.info(f"Executing command: {command}")
            
            # 准备环境变量
            exec_env = os.environ.copy()
            if env:
                exec_env.update(env)
            
            # 执行命令
            with self._lock:
                if shell:
                    self.current_process = subprocess.Popen(
                        command,
                        shell=True,
                        stdout=subprocess.PIPE if capture_output else None,
                        stderr=subprocess.PIPE if capture_output else None,
                        text=True,
                        cwd=self.working_dir,
                        env=exec_env,
                        preexec_fn=os.setsid if os.name != 'nt' else None
                    )
                else:
                    # 解析命令参数
                    args = shlex.split(command)
                    self.current_process = subprocess.Popen(
                        args,
                        stdout=subprocess.PIPE if capture_output else None,
                        stderr=subprocess.PIPE if capture_output else None,
                        text=True,
                        cwd=self.working_dir,
                        env=exec_env,
                        preexec_fn=os.setsid if os.name != 'nt' else None
                    )
            
            # 等待命令完成
            try:
                stdout, stderr = self.current_process.communicate(timeout=self.timeout)
                return_code = self.current_process.returncode
                
                # 清理进程引用
                with self._lock:
                    self.current_process = None
                
                success = return_code == 0
                
                if success:
                    logger.info(f"Command executed successfully: {command}")
                else:
                    logger.warning(f"Command failed with code {return_code}: {command}")
                
                return success, stdout or "", stderr or ""
                
            except subprocess.TimeoutExpired:
                logger.error(f"Command timed out after {self.timeout}s: {command}")
                self.terminate_current_process()
                return False, "", f"Command timed out after {self.timeout} seconds"
                
        except Exception as e:
            logger.error(f"Failed to execute command '{command}': {e}")
            return False, "", str(e)
    
    def execute_async(
        self,
        command: str,
        callback: Optional[callable] = None,
        shell: bool = True,
        env: Optional[Dict[str, str]] = None
    ) -> subprocess.Popen:
        """异步执行命令
        
        Args:
            command: 要执行的命令
            callback: 完成回调函数
            shell: 是否使用shell执行
            env: 环境变量
            
        Returns:
            subprocess.Popen: 进程对象
        """
        try:
            logger.info(f"Executing command asynchronously: {command}")
            
            # 准备环境变量
            exec_env = os.environ.copy()
            if env:
                exec_env.update(env)
            
            # 启动进程
            if shell:
                process = subprocess.Popen(
                    command,
                    shell=True,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    text=True,
                    cwd=self.working_dir,
                    env=exec_env,
                    preexec_fn=os.setsid if os.name != 'nt' else None
                )
            else:
                args = shlex.split(command)
                process = subprocess.Popen(
                    args,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    text=True,
                    cwd=self.working_dir,
                    env=exec_env,
                    preexec_fn=os.setsid if os.name != 'nt' else None
                )
            
            # 如果有回调函数，启动监控线程
            if callback:
                def monitor_process():
                    stdout, stderr = process.communicate()
                    success = process.returncode == 0
                    callback(success, stdout, stderr)
                
                thread = threading.Thread(target=monitor_process)
                thread.daemon = True
                thread.start()
            
            return process
            
        except Exception as e:
            logger.error(f"Failed to execute command asynchronously '{command}': {e}")
            raise
    
    def execute_pipeline(self, commands: List[str]) -> Tuple[bool, str, str]:
        """执行命令管道
        
        Args:
            commands: 命令列表
            
        Returns:
            Tuple[bool, str, str]: (是否成功, 标准输出, 错误输出)
        """
        if not commands:
            return True, "", ""
        
        try:
            logger.info(f"Executing pipeline: {' | '.join(commands)}")
            
            processes = []
            
            # 创建管道
            for i, command in enumerate(commands):
                stdin = processes[i-1].stdout if i > 0 else None
                stdout = subprocess.PIPE
                
                process = subprocess.Popen(
                    command,
                    shell=True,
                    stdin=stdin,
                    stdout=stdout,
                    stderr=subprocess.PIPE,
                    text=True,
                    cwd=self.working_dir,
                    preexec_fn=os.setsid if os.name != 'nt' else None
                )
                processes.append(process)
                
                # 关闭前一个进程的stdout
                if i > 0:
                    processes[i-1].stdout.close()
            
            # 等待最后一个进程完成
            stdout, stderr = processes[-1].communicate(timeout=self.timeout)
            
            # 检查所有进程的返回码
            success = all(p.returncode == 0 for p in processes)
            
            # 收集所有错误输出
            all_stderr = []
            for i, process in enumerate(processes):
                if process.stderr:
                    try:
                        err = process.stderr.read()
                        if err:
                            all_stderr.append(f"Command {i+1}: {err}")
                    except:
                        pass
            
            combined_stderr = "\n".join(all_stderr) if all_stderr else stderr
            
            if success:
                logger.info("Pipeline executed successfully")
            else:
                logger.warning("Pipeline execution failed")
            
            return success, stdout or "", combined_stderr or ""
            
        except subprocess.TimeoutExpired:
            logger.error(f"Pipeline timed out after {self.timeout}s")
            # 终止所有进程
            for process in processes:
                try:
                    if os.name != 'nt':
                        os.killpg(os.getpgid(process.pid), signal.SIGTERM)
                    else:
                        process.terminate()
                except:
                    pass
            return False, "", f"Pipeline timed out after {self.timeout} seconds"
            
        except Exception as e:
            logger.error(f"Failed to execute pipeline: {e}")
            return False, "", str(e)
    
    def terminate_current_process(self) -> bool:
        """终止当前进程
        
        Returns:
            bool: 是否成功终止
        """
        with self._lock:
            if self.current_process is None:
                return True
            
            try:
                if os.name != 'nt':
                    # Unix系统：终止进程组
                    os.killpg(os.getpgid(self.current_process.pid), signal.SIGTERM)
                else:
                    # Windows系统：终止进程
                    self.current_process.terminate()
                
                # 等待进程结束
                try:
                    self.current_process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    # 强制杀死进程
                    if os.name != 'nt':
                        os.killpg(os.getpgid(self.current_process.pid), signal.SIGKILL)
                    else:
                        self.current_process.kill()
                
                self.current_process = None
                logger.info("Current process terminated")
                return True
                
            except Exception as e:
                logger.error(f"Failed to terminate process: {e}")
                return False
    
    def is_running(self) -> bool:
        """检查是否有进程正在运行
        
        Returns:
            bool: 是否有进程运行
        """
        with self._lock:
            return self.current_process is not None and self.current_process.poll() is None
    
    def get_process_info(self) -> Optional[Dict[str, Any]]:
        """获取当前进程信息
        
        Returns:
            Optional[Dict]: 进程信息
        """
        with self._lock:
            if self.current_process is None:
                return None
            
            return {
                "pid": self.current_process.pid,
                "returncode": self.current_process.returncode,
                "running": self.current_process.poll() is None
            }
    
    def set_working_directory(self, path: str) -> None:
        """设置工作目录
        
        Args:
            path: 目录路径
        """
        self.working_dir = Path(path).resolve()
        logger.info(f"Working directory set to: {self.working_dir}")
    
    def get_working_directory(self) -> Path:
        """获取当前工作目录
        
        Returns:
            Path: 工作目录路径
        """
        return self.working_dir
    
    def validate_command(self, command: str) -> Tuple[bool, str]:
        """验证命令格式
        
        Args:
            command: 要验证的命令
            
        Returns:
            Tuple[bool, str]: (是否有效, 错误信息)
        """
        if not command or not command.strip():
            return False, "Command is empty"
        
        # 检查命令长度
        if len(command) > 10000:
            return False, "Command is too long"
        
        # 检查是否包含null字符
        if '\x00' in command:
            return False, "Command contains null characters"
        
        # 基本的shell语法检查
        try:
            if not command.startswith('|') and not command.startswith('&'):
                # 尝试解析命令（仅用于验证）
                shlex.split(command.split('|')[0].split('&')[0].strip())
        except ValueError as e:
            return False, f"Invalid command syntax: {e}"
        
        return True, ""


def create_executor(timeout: int = 30, working_dir: Optional[str] = None) -> CommandExecutor:
    """创建命令执行器
    
    Args:
        timeout: 超时时间
        working_dir: 工作目录
        
    Returns:
        CommandExecutor: 执行器实例
    """
    return CommandExecutor(timeout=timeout, working_dir=working_dir)