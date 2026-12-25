"""Real, synthetic-only Gemini planner smoke test. No key or raw reply output."""
import asyncio
import os
import sys

from ai_engine.providers.assistant import Turn, propose


async def main():
    key = os.getenv("GEMINI_API_KEY")
    if not key:
        print("NOT TESTED - GEMINI_API_KEY unavailable to the backend")
        return 2
    turn = Turn(question="Show the largest vendor on the graph", page="Overview",
                selected=False, snapshot_hash="synthetic-smoke")
    try:
        result = await asyncio.wait_for(propose("gemini", key, turn), 8)
        assert any(s.tool == "highlight" and s.target == "largest" for s in result.steps)
    except Exception:
        print("FAIL - Gemini request or validated tool selection")
        return 1
    print("PASS - live Gemini selected the largest-vendor highlight tool")
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
