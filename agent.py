import asyncio
import os
import json
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from dotenv import load_dotenv
import sys
from typing import Optional, Any, Callable
import anyio
from google import genai
from google.genai import types

load_dotenv()

def clean_schema(schema_input: Any):
    if hasattr(schema_input, 'model_dump'):
        schema = schema_input.model_dump()
    elif not isinstance(schema_input, dict):
        schema = dict(schema_input)
    else:
        schema = schema_input.copy()

    def _recursive_clean(obj):
        if isinstance(obj, dict):
            obj.pop('title', None)
            obj.pop('additionalProperties', None)
            obj.pop('$schema', None)
            for v in obj.values():
                _recursive_clean(v)
        elif isinstance(obj, list):
            for item in obj:
                _recursive_clean(item)

    _recursive_clean(schema)
    return schema


class StockAgent:
    def __init__(self, model_name="gemini-2.5-flash"):
        self.api_key = os.getenv("GEMINI_API_KEY")
        if not self.api_key:
            self.api_key = input("Please enter your Gemini API Key: ")

        self.client = genai.Client(api_key=self.api_key)
        self.model_name = model_name

        self.server_params = StdioServerParameters(
            command=sys.executable,
            args=["mcp_server.py"],
        )

        self._session = None
        self._client_context = None
        self._tools = None

    async def ensure_connected(self):
        if self._session:
            return

        print("🚀 Starting Persistent MCP Server...")
        try:
            self._client_context = stdio_client(self.server_params)
            read, write = await self._client_context.__aenter__()
            self._session = ClientSession(read, write)
            await self._session.__aenter__()
            await self._session.initialize()

            tools_result = await self._session.list_tools()
            self._tools = []
            for t in tools_result.tools:
                cleaned_params = clean_schema(t.inputSchema)
                print(f"🛠️  Tool registered: {t.name}")
                self._tools.append(types.Tool(
                    function_declarations=[types.FunctionDeclaration(
                        name=t.name,
                        description=t.description,
                        parameters=cleaned_params
                    )]
                ))
            print("✅ Persistent Connection Established!")
        except Exception as e:
            print(f"❌ Failed to connect: {e}")
            self._session = None
            raise e

    async def run_query(
        self,
        user_prompt: str,
        model_name: Optional[str] = None,
        on_event: Optional[Callable[[dict], None]] = None,
    ):
        """
        Run a query against the agent.
        on_event(event_dict) is called for each tool call step so callers
        can stream progress to the UI.  event types:
          {"type": "tool_start", "tool": name, "args": {...}}
          {"type": "tool_end",   "tool": name, "result": str}
          {"type": "final",      "text": str}
          {"type": "error",      "text": str}
        """
        active_model = model_name or self.model_name

        def emit(evt: dict):
            # Always log to terminal
            if evt["type"] == "tool_start":
                args_str = ", ".join(f"{k}={v}" for k, v in evt.get("args", {}).items())
                print(f"  ⚙️  [{evt['tool']}] called with ({args_str})")
            elif evt["type"] == "tool_end":
                preview = evt.get("result", "")[:120].replace("\n", " ")
                print(f"  ✅  [{evt['tool']}] → {preview}")
            elif evt["type"] == "final":
                print(f"  💬 Final response ready.")
            elif evt["type"] == "error":
                print(f"  ❌ Error: {evt.get('text')}")
            # Forward to UI callback if provided
            if on_event:
                on_event(evt)

        try:
            await self.ensure_connected()

            system = (
                "You are a professional stock market assistant. "
                "Use tools to fetch data, then respond in clear, concise natural language. "
                "NEVER reproduce raw JSON, dictionaries, or tool output verbatim in your answer. "
                "Summarize numbers in plain English. When the user asks for charts or performance, "
                "simply confirm what you fetched (e.g. 'Here is the 5-day chart for AAPL.') — "
                "the UI will render the charts automatically."
            )
            chat = self.client.chats.create(
                model=active_model,
                config=types.GenerateContentConfig(
                    tools=self._tools,
                    system_instruction=system,
                )
            )

            await anyio.sleep(2)
            response = chat.send_message(message=user_prompt)

            while True:
                # Find a function_call part if any
                call = None
                for part in response.candidates[0].content.parts:
                    if part.function_call:
                        call = part.function_call
                        break
                if not call:
                    break

                args = dict(call.args)
                emit({"type": "tool_start", "tool": call.name, "args": args})

                tool_output = await self._session.call_tool(call.name, arguments=args)
                result_text = tool_output.content[0].text if tool_output.content else ""

                emit({"type": "tool_end", "tool": call.name, "result": result_text})

                await anyio.sleep(2)
                response = chat.send_message(
                    message=types.Part.from_function_response(
                        name=call.name,
                        response={'result': result_text}
                    )
                )

            final_text = response.text
            emit({"type": "final", "text": final_text})
            return final_text

        except Exception as e:
            self._session = None
            import traceback
            traceback.print_exc()
            emit({"type": "error", "text": str(e)})
            return f"❌ Agent Error: {str(e)}"
