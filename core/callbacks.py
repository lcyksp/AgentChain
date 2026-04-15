from models.chat import StreamOutput
from langchain.callbacks.base import AsyncCallbackHandler
from typing import Dict, Any, List, Optional
from langchain.schema import AgentAction
from fastapi import WebSocket
from langchain.schema.agent import AgentFinish
from langchain.schema.output import LLMResult
from loguru import logger
from langchain.schema.messages import BaseMessage
from uuid import UUID


class ChatStreamCallbackHandler(AsyncCallbackHandler):
    ws: WebSocket

    def __init__(self, websocket: WebSocket) -> None:
        logger.info("[Init Callback]")
        self.ws = websocket

    async def _safe_send(self, payload: Dict[str, Any]) -> None:
        try:
            await self.ws.send_json(payload)
        except Exception as e:
            logger.error(f"[ws_send_error] {e}")

    def _sanitize_final_output(self, text: str) -> str:
        t = str(text or "").replace("```", "").strip()
        marker = "final answer:"
        idx = t.lower().rfind(marker)
        if idx >= 0:
            t = t[idx + len(marker):].strip()
        t = t.strip("`\"' ").strip()
        return t

    async def on_error(self, error, **_):
        err_msg = str(error)
        logger.error(f"[on_error] {err_msg}")
        await self._safe_send(StreamOutput(action="error", outputs=err_msg)._asdict())
        try:
            await self.ws.close(code=1011, reason=(err_msg[:120] or "internal error"))
        except Exception as e:
            logger.error(f"[ws_close_error] {e}")

    on_tool_error = on_error
    on_llm_error = on_error
    on_chain_error = on_error

    async def on_llm_start(
        self,
        serialized: Dict[str, Any],
        prompts: List[str],
        metadata: Optional[Dict[str, Any]] = None,
        **kwargs: Any,
    ) -> Any:
        logger.info("[on_llm_start]")
        await self._safe_send(StreamOutput(action="llm_start")._asdict())

    async def on_llm_end(self, response: LLMResult, **kwargs: Any) -> Any:
        logger.info("[on_llm_end]")
        await self._safe_send(StreamOutput(action="llm_end")._asdict())

    async def on_chat_model_start(
        self,
        serialized: Dict[str, Any],
        messages: List[List[BaseMessage]],
        *,
        tags: Optional[List[str]] = None,
        metadata: Optional[Dict[str, Any]] = None,
        **kwargs: Any,
    ) -> Any:
        logger.info("[on_chat_model_start]")

    async def on_llm_new_token(self, token: str, **kwargs) -> None:
        await self._safe_send(StreamOutput(action="token", outputs=token)._asdict())

    async def on_chain_start(
        self,
        serialized: Dict[str, Any],
        inputs: Dict[str, Any],
        metadata: Optional[Dict[str, Any]] = None,
        **kwargs: Any,
    ) -> Any:
        logger.info("[on_chain_start]")
        await self._safe_send(StreamOutput(action="chain_start")._asdict())

    async def on_chain_end(self, outputs: Dict[str, Any], **kwargs: Any) -> Any:
        logger.info("[on_chain_end]")
        await self._safe_send(StreamOutput(action="chain_end")._asdict())

    async def on_tool_start(
        self,
        serialized: Dict[str, Any],
        input_str: str,
        metadata: Optional[Dict[str, Any]] = None,
        **kwargs: Any,
    ) -> Any:
        tool_name = serialized.get("name", "unknown_tool")
        logger.info(f"[on_tool_start]: {tool_name}")
        logger.info(f"[on_tool_metadata]: {metadata}")
        await self._safe_send(StreamOutput(action="tool_start", outputs=tool_name)._asdict())

    async def on_tool_end(
        self,
        output: str,
        *,
        run_id: UUID,
        parent_run_id: Optional[UUID] = None,
        tags: Optional[List[str]] = None,
        **kwargs: Any,
    ) -> None:
        logger.info(f"[on_tool_end]: {tags}, {run_id}, {parent_run_id}, {kwargs}")
        await self._safe_send(StreamOutput(action="tool_end")._asdict())

    async def on_agent_action(self, action: AgentAction, **kwargs: Any) -> Any:
        logger.info(f"[agent_action]: {action.tool}")
        await self._safe_send(StreamOutput(action="agent_action", outputs=action.tool)._asdict())

    async def on_agent_finish(self, finish: AgentFinish, **kwargs: Any) -> Any:
        ret = finish.return_values
        logger.info("[on_agent_finish]")
        final_output = self._sanitize_final_output(ret.get("output", ""))
        await self._safe_send(StreamOutput(action="on_agent_finish", outputs=final_output)._asdict())

    async def on_retriever_start(
        self,
        serialized: Dict[str, Any],
        query: str,
        *,
        tags: Optional[List[str]] = None,
        metadata: Optional[Dict[str, Any]] = None,
        **kwargs: Any,
    ) -> None:
        logger.info("[on_retriever_start]")
