from app.bot.bot_runner import run_bot
from app.agent.graph import runAgent
import asyncio

async def main():
    # await run_bot()
    await runAgent()

if __name__ == "__main__":
    asyncio.run(main())