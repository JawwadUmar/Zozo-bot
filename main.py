from app.agent.graph import runAgent
import asyncio

async def main():
    await runAgent()

if __name__ == "__main__":
    asyncio.run(main())