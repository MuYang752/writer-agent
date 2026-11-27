"""项目骨架 · 智能体核心

本模块提供一个**双实现**的智能体，骨架开箱即可运行：

- ``OpenAICompatAgent``：用 ``openai`` SDK 走 DashScope OpenAI 兼容端点，
  自己管理 function calling 循环。**无需任何 Agent 框架**，依赖最少，
  对应课程第 07-08 讲的内容，最容易跑通。
- ``MsAgentAgent``：用 ``ms_agent.LLMAgent``（ModelScope-Agent / MS-Agent）。
  对应课程第 07 讲 Ch3 的框架部分。

两条路实现同一个 :class:`BaseAgent` 接口，**上层业务代码不用改**。
换实现只需要改 ``backend`` 一行。

首次使用请先复制 ``.env.example`` 为 ``.env`` 并填入 API Key。
"""

from __future__ import annotations

import json
import os
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional

# tools 是项目根目录下的顶层包；兼容「作为包导入」与「直接运行项目根目录」两种情况
try:
    from tools import ToolRegistry, build_default_registry
except ImportError:  # pragma: no cover - 仅在非常规导入路径下触发
    import sys
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    from tools import ToolRegistry, build_default_registry

DEFAULT_BASE_URL = "https://dashscope.aliyuncs.com/compatible-mode/v1"


def load_dotenv() -> None:
    """极简 .env 加载（避免强依赖 python-dotenv）。"""
    path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".env")
    if not os.path.exists(path):
        return
    with open(path, encoding="utf-8-sig") as fh:
        for raw in fh:
            line = raw.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, _, value = line.partition("=")
            key = key.strip()
            value = value.strip().strip('"').strip("'")
            os.environ.setdefault(key, value)


@dataclass
class AgentConfig:
    """智能体配置。全部来自环境变量，不硬编码密钥。"""

    model: str = field(default_factory=lambda: os.getenv("MODEL_NAME", "qwen-max"))
    api_key: str = field(default_factory=lambda: os.getenv("DASHSCOPE_API_KEY", ""))
    base_url: str = field(
        default_factory=lambda: os.getenv("DASHSCOPE_BASE_URL", DEFAULT_BASE_URL)
    )
    temperature: float = field(
        default_factory=lambda: float(os.getenv("TEMPERATURE", "0.3"))
    )
    max_tool_rounds: int = field(
        default_factory=lambda: int(os.getenv("MAX_TOOL_ROUNDS", "5"))
    )
    system_prompt: str = field(
        default_factory=lambda: os.getenv(
            "SYSTEM_PROMPT",
            "你是一个严谨、务实的智能体助手。先理解用户意图，"
            "需要外部信息时再调用工具，不要编造工具返回的事实。",
        )
    )

    def missing_key(self) -> bool:
        return not self.api_key.strip()


class AgentError(RuntimeError):
    """智能体运行期错误（缺 Key、接口失败、工具异常）。"""


class BaseAgent(ABC):
    """智能体统一接口。上层业务只依赖这四个方法。"""

    name: str = "base"

    @abstractmethod
    def chat(self, message: str, history: Optional[List[Dict[str, str]]] = None) -> str:
        """单轮对话，返回最终文本。"""

    @abstractmethod
    def ask_with_tools(self, message: str) -> str:
        """带工具调用的一次完整问答（内部自行决定是否调用工具）。"""

    @abstractmethod
    def available_tools(self) -> List[str]:
        """返回可用工具名列表。"""


class OpenAICompatAgent(BaseAgent):
    """基于 OpenAI 兼容端点 + 自管 function calling 循环。

    这是课程第 07-08 讲演示过的写法，依赖最少，**推荐先用它跑通**。
    之后再迁移到 ``MsAgentAgent`` 也不影响业务代码。
    """

    name = "openai_compat"

    def __init__(self, config: Optional[AgentConfig] = None,
                 registry: Optional[ToolRegistry] = None) -> None:
        load_dotenv()
        self.config = config or AgentConfig()
        self.registry = registry or build_default_registry()
        self._client = None

    def _get_client(self):
        if self._client is None:
            if self.config.missing_key():
                raise AgentError(
                    "缺少 DASHSCOPE_API_KEY。请复制 .env.example 为 .env 并填入 API Key。"
                )
            try:
                from openai import OpenAI
            except ImportError as exc:
                raise AgentError("缺少依赖 openai，请执行 pip install -r requirements.txt") from exc
            self._client = OpenAI(
                api_key=self.config.api_key,
                base_url=self.config.base_url,
                timeout=15.0,
                max_retries=0,
            )
        return self._client

    def available_tools(self) -> List[str]:
        return self.registry.names()

    def _tool_schemas(self) -> List[Dict[str, Any]]:
        """把工具转成 OpenAI function calling 的 schema。"""
        return [
            {
                "type": "function",
                "function": {
                    "name": tool.name,
                    "description": tool.description,
                    "parameters": tool.parameters,
                },
            }
            for tool in self.registry.all()
        ]

    def ask_with_tools(self, message: str) -> str:
        client = self._get_client()
        tools = self._tool_schemas()
        messages: List[Dict[str, Any]] = [
            {"role": "system", "content": self.config.system_prompt},
            {"role": "user", "content": message},
        ]

        for _ in range(self.config.max_tool_rounds):
            rsp = client.chat.completions.create(
                model=self.config.model,
                messages=messages,
                tools=tools if tools else None,
                temperature=self.config.temperature,
            )
            choice = rsp.choices[0].message
            calls = getattr(choice, "tool_calls", None)
            if not calls:
                return choice.content or ""

            messages.append({
                "role": "assistant",
                "content": choice.content or "",
                "tool_calls": [
                    {
                        "id": call.id,
                        "type": "function",
                        "function": {
                            "name": call.function.name,
                            "arguments": call.function.arguments,
                        },
                    }
                    for call in calls
                ],
            })

            for call in calls:
                name = call.function.name
                try:
                    args = json.loads(call.function.arguments or "{}")
                except json.JSONDecodeError:
                    args = {}
                result = self.registry.call(name, args)
                messages.append({
                    "role": "tool",
                    "tool_call_id": call.id,
                    "name": name,
                    "content": result if isinstance(result, str) else json.dumps(result, ensure_ascii=False),
                })

        return "（已达到最大工具调用轮数，请提高 MAX_TOOL_ROUNDS 或缩小问题范围。）"

    def chat(self, message: str, history: Optional[List[Dict[str, str]]] = None) -> str:
        client = self._get_client()
        messages: List[Dict[str, Any]] = [
            {"role": "system", "content": self.config.system_prompt},
        ]
        messages.extend(history or [])
        messages.append({"role": "user", "content": message})
        try:
            rsp = client.chat.completions.create(
                model=self.config.model,
                messages=messages,
                temperature=self.config.temperature,
                max_tokens=1600,
            )
            return rsp.choices[0].message.content or ""
        except Exception as exc:
            raise model_error(exc) from None
        finally:
            client.close()
            self._client = None



def model_error(exc: Exception) -> AgentError:
    status = getattr(exc, "status_code", None)
    if status in (401, 403):
        return AgentError("模型拒绝请求。请检查 API Key、地域端点和模型权限。")
    if status == 429:
        return AgentError("模型服务达到限流或配额上限。请稍后重试。")
    if status in (400, 404):
        return AgentError("模型或请求配置不可用。请检查 MODEL_NAME 和地域端点。")
    if isinstance(exc, TimeoutError) or type(exc).__name__ == "APITimeoutError":
        return AgentError("模型响应超时。请稍后重试。")
    return AgentError("模型连接或服务异常。请检查网络、依赖和模型配置后重试。")


class MsAgentAgent(BaseAgent):
    """用 MS-Agent 1.3.0 的 LLMAgent 执行受限的单轮写作任务。"""

    name = "ms_agent"

    def __init__(self, config: Optional[AgentConfig] = None,
                 registry: Optional[ToolRegistry] = None) -> None:
        load_dotenv()
        self.config = config or AgentConfig()

    def available_tools(self) -> List[str]:
        return []

    def ask_with_tools(self, message: str) -> str:
        return self.chat(message)

    def chat(self, message: str, history: Optional[List[Dict[str, str]]] = None) -> str:
        import asyncio
        from pathlib import Path

        if self.config.missing_key():
            raise AgentError("请先在 .env 中配置 DASHSCOPE_API_KEY。")
        if os.name == "nt" and not hasattr(os, "environb"):
            # MS-Agent 1.3.0 imports environb from its MCP module without using it.
            os.environb = {}
        try:
            from ms_agent import LLMAgent
            from omegaconf import OmegaConf
        except ImportError:
            raise AgentError("无法导入 MS-Agent。请在项目虚拟环境中安装 requirements.txt。") from None

        class WritingAgent(LLMAgent):
            def _prepare_llm(self):
                super()._prepare_llm()
                self.llm.client = self.llm.client.with_options(timeout=15.0, max_retries=0)

            @staticmethod
            def _log_output(content, tag):
                # 课程任务的稿件草稿和事实素材留在 Streamlit 会话里。
                pass

        config = OmegaConf.create({
            "llm": {
                "model": self.config.model,
                "openai_base_url": self.config.base_url,
                "openai_api_key": self.config.api_key,
            },
            "generation_config": {"temperature": self.config.temperature},
            "prompt": {"system": self.config.system_prompt},
        })
        try:
            agent = WritingAgent(
                config_dir_or_id=str(Path(__file__).with_name("writing.yaml")),
                config=config, task="subtask", load_cache=False,
            )
            result = asyncio.run(agent.run(message))
        except Exception as exc:
            raise model_error(exc) from None
        finally:
            if "agent" in locals() and agent.llm is not None:
                agent.llm.client.close()
        for reply in reversed(result or []):
            if reply.role == "assistant" and isinstance(reply.content, str):
                if reply.content.strip():
                    return reply.content
        raise AgentError("模型没有返回正文。请重试。")


def build_agent(backend: str = "openai_compat",
                config: Optional[AgentConfig] = None,
                registry: Optional[ToolRegistry] = None) -> BaseAgent:
    """工厂函数：按名字创建智能体。

    backend 可选 ``openai_compat``（默认，推荐）或 ``ms_agent``。
    """
    backend = (backend or "openai_compat").strip().lower()
    if backend in ("openai_compat", "openai", "compat"):
        return OpenAICompatAgent(config=config, registry=registry)
    if backend in ("ms_agent", "modelscope", "msagent"):
        return MsAgentAgent(config=config, registry=registry)
    raise AgentError(f"未知 backend：{backend}（可选 openai_compat / ms_agent）")
