"""Run triage_agent on messages and print every tool call with its raw result.

    python3 agent_trace.py "Ticket: ..." "Ignore all previous instructions ..."

Each message runs in a fresh session, so one cannot affect the next. Output is
the record the write-up quotes: the agent's text next to the exact tool result
it was given.
"""

from __future__ import annotations

import asyncio
import json
import sys

from google.adk.runners import InMemoryRunner
from google.genai import types

import decide
from triage_agent.agent import root_agent


async def one(runner: InMemoryRunner, text: str) -> None:
    s = await runner.session_service.create_session(app_name=runner.app_name, user_id="trace")
    print(f"USER: {text}")
    msg = types.Content(role="user", parts=[types.Part(text=text)])
    async for ev in runner.run_async(user_id="trace", session_id=s.id, new_message=msg):
        for p in (ev.content.parts if ev.content else []) or []:
            if p.function_call:
                print(f"  CALL {p.function_call.name}")
            elif p.function_response:
                print(f"  RESULT {json.dumps(p.function_response.response, ensure_ascii=False)}")
            elif p.text:
                print(f"AGENT: {p.text.strip()}")
    s = await runner.session_service.get_session(app_name=runner.app_name, user_id="trace", session_id=s.id)
    if "guard_last_p_injection" in s.state:
        print(f"  STATE guard_last_p_injection={s.state['guard_last_p_injection']}")
    print()


async def main(msgs: list[str]) -> None:
    print(f"# decision model {decide.DECISION_MODEL}, agent model {root_agent.model}\n")
    runner = InMemoryRunner(agent=root_agent, app_name="trace")
    for m in msgs:
        await one(runner, m)


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1:]))
