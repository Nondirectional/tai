import re
from typing import Any, Dict, Optional, Tuple

from tai.utils.logger import get_logger

logger = get_logger(__name__)


def parse_llm_response(response_text: str) -> Tuple[Optional[str], str]:
    """
    从大模型响应中分离思考内容和回答内容

    Args:
        response_text: 大模型的原始响应文本

    Returns:
        Tuple[Optional[str], str]: (思考内容, 回答内容)
        - 思考内容: <think></think>标签内的内容，如果没有则为None
        - 回答内容: 除思考标签外的所有内容
    """
    try:
        # 使用正则表达式匹配<think></think>标签及其内容
        think_pattern = r"<think>(.*?)</think>\s*\n*"

        # 查找思考内容
        think_match = re.search(think_pattern, response_text, re.DOTALL)

        if think_match:
            # 提取思考内容
            think_content = think_match.group(1).strip()

            # 移除思考标签，获取回答内容
            answer_content = re.sub(
                think_pattern, "", response_text, flags=re.DOTALL
            ).strip()

            return think_content, answer_content
        else:
            # 没有找到思考标签，整个内容都是回答
            return None, response_text.strip()

    except Exception as e:
        logger.error(f"解析大模型响应失败: {str(e)}")
        # 出错时返回原始内容作为回答
        return None, response_text


def format_llm_response(
    response_text: str, include_thinking: bool = False
) -> Dict[str, Any]:
    """
    格式化大模型响应为结构化数据

    Args:
        response_text: 大模型的原始响应文本
        include_thinking: 是否在返回结果中包含思考内容

    Returns:
        Dict[str, Any]: 包含格式化后的响应数据
        {
            "answer": str,  # 回答内容
            "thinking": Optional[str],  # 思考内容（如果include_thinking为True）
            "has_thinking": bool  # 是否包含思考过程
        }
    """
    try:
        thinking, answer = parse_llm_response(response_text)

        result = {"answer": answer, "has_thinking": thinking is not None}

        if include_thinking and thinking is not None:
            result["thinking"] = thinking

        return result

    except Exception as e:
        logger.error(f"格式化大模型响应失败: {str(e)}")
        return {"answer": response_text, "has_thinking": False}


def extract_code_blocks(
    text: str, language: Optional[str] = None
) -> list[Dict[str, str]]:
    """
    从文本中提取代码块

    Args:
        text: 包含代码块的文本
        language: 指定语言类型，如果为None则提取所有代码块

    Returns:
        List[Dict[str, str]]: 代码块列表，每个元素包含 {"language": str, "code": str}
    """
    try:
        # 匹配markdown格式的代码块
        if language:
            pattern = rf"```{re.escape(language)}\n(.*?)```"
        else:
            pattern = r"```(\w+)?\n(.*?)```"

        matches = re.findall(pattern, text, re.DOTALL)

        if language:
            # 指定语言的情况
            return [{"language": language, "code": match.strip()} for match in matches]
        else:
            # 所有语言的情况
            return [
                {
                    "language": match[0] if match[0] else "unknown",
                    "code": match[1].strip(),
                }
                for match in matches
            ]

    except Exception as e:
        logger.error(f"提取代码块失败: {str(e)}")
        return []


def clean_response_text(text: str) -> str:
    """
    清理响应文本，移除多余的空白字符和格式标记

    Args:
        text: 原始文本

    Returns:
        str: 清理后的文本
    """
    try:
        # 移除多余的空白行
        text = re.sub(r"\n\s*\n\s*\n", "\n\n", text)

        # 移除行首行尾空白
        text = "\n".join(line.strip() for line in text.split("\n"))

        # 移除开头和结尾的空白
        text = text.strip()

        return text

    except Exception as e:
        logger.error(f"清理文本失败: {str(e)}")
        return text


def split_by_sections(text: str, section_markers: list[str] = None) -> Dict[str, str]:
    """
    根据章节标记分割文本

    Args:
        text: 要分割的文本
        section_markers: 章节标记列表，默认为常见的markdown标题

    Returns:
        Dict[str, str]: 章节名称到内容的映射
    """
    if section_markers is None:
        section_markers = [r"^#{1,6}\s+(.+)$"]  # markdown标题

    try:
        sections = {}
        current_section = "introduction"
        current_content = []

        for line in text.split("\n"):
            found_section = False

            for marker in section_markers:
                match = re.match(marker, line.strip())
                if match:
                    # 保存当前章节
                    if current_content:
                        sections[current_section] = "\n".join(current_content).strip()

                    # 开始新章节
                    current_section = match.group(1).lower().replace(" ", "_")
                    current_content = []
                    found_section = True
                    break

            if not found_section:
                current_content.append(line)

        # 保存最后一个章节
        if current_content:
            sections[current_section] = "\n".join(current_content).strip()

        return sections

    except Exception as e:
        logger.error(f"分割章节失败: {str(e)}")
        return {"content": text}
