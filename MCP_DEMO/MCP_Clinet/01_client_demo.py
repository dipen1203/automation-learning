import asyncio
import os
from dotenv import load_dotenv
from langchain_openai import ChatOpenAI
from mcp_use import MCPAgent, MCPClient

load_dotenv()  # Reads the .env file
client = ChatOpenAI()  # Automatically detects OPENAI_API_KEY

config_file = "client_config.json"
async def main():
    load_dotenv()

    config = {
        "mcpServers": {
            "playwright": {
                "command": "npx",
                "args": ["@playwright/mcp@latest"],
                "env": {
                    "DISPLAY": ":1"
                }
            }
        }
    }   
    client = MCPClient.from_dict(config)

    llm = ChatOpenAI(model_name="gpt-4o")

    agent = MCPAgent(llm=llm, client=client, max_steps=30)

    user_input = input("Enter your query: ")
    result = await agent.run(user_input)
    print(f"\nResult: {result}")

if __name__ == "__main__":
    asyncio.run(main())