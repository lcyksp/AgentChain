import os
from typing import List

from dotenv import load_dotenv
from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from langchain import hub
from langchain.agents import AgentExecutor, create_react_agent
from langchain.callbacks.base import BaseCallbackManager
from langchain_community.llms import Ollama
from loguru import logger

from core.callbacks import ChatStreamCallbackHandler
from core.tools import load_tools
from models.agent import AgentItem
from utils.agent import get_agent_info


load_dotenv()
router = APIRouter(prefix="/chat")

model_name = os.environ.get("OPENAI_MODEL_NAME")
logger.debug("Model: {0}".format(model_name))
llm = Ollama(model=model_name)


class ConnectionManager:
    def __init__(self):
        self.active_connections: List[WebSocket] = []

    async def connect(self, ws: WebSocket, agent_info: AgentItem):
        chat_callback = ChatStreamCallbackHandler(ws)
        callback_mgr = BaseCallbackManager([chat_callback])
        llm.callbacks = callback_mgr

        prompt = hub.pull("bluesky4cn/react-chat")
        tools = load_tools(agent_info.agent_id, agent_info.tools, callback_mgr)
        agent = create_react_agent(llm, tools, prompt)

        self.agent_executor = AgentExecutor(
            agent=agent,
            tools=tools,
            verbose=True,
            callback_manager=callback_mgr,
            handle_parsing_errors=True,
        )

        await ws.accept()
        self.active_connections.append(ws)

    def disconnect(self, ws: WebSocket):
        if ws in self.active_connections:
            self.active_connections.remove(ws)

    async def send_message(self, message: str):
        payload = {"input": message, "chat_history": ""}
        await self.agent_executor.ainvoke(payload)

    async def broadcast(self, message: str):
        for connection in list(self.active_connections):
            try:
                await connection.send_text(message)
            except Exception as e:
                logger.warning(f"[broadcast_error] {e}")
                self.disconnect(connection)


manager = ConnectionManager()


@router.websocket("/completion/{agent_id}")
async def websocket_endpoint(websocket: WebSocket, agent_id: str):
    agent_info = get_agent_info(agent_id)
    logger.debug("Agent: {0}, {1}".format(agent_id, agent_info.name))

    await manager.connect(websocket, agent_info)
    await manager.broadcast("Welcome!")

    try:
        while True:
            data = await websocket.receive_text()
            try:
                await manager.send_message(data)
            except Exception as e:
                logger.exception(f"[ws_message_error] agent={agent_id}: {e}")
                await websocket.send_json({"action": "error", "outputs": str(e)})
    except WebSocketDisconnect:
        manager.disconnect(websocket)
        await manager.broadcast("Bye!")
    except Exception as e:
        logger.exception(f"[ws_endpoint_error] agent={agent_id}: {e}")
        manager.disconnect(websocket)
