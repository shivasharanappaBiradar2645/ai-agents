from datetime import datetime
from fastmcp import FastMCP

mcp = FastMCP("local-tools")

@mcp.tool
def current_time() -> str:
    """Return the current local date and time.
    Use this when the user asks what time or date it is."""
    return datetime.now().strftime("%H:%M:%S %d-%m-%Y ")

if __name__ == "__main__":
    mcp.run(transport="streamable-http", host="127.0.0.1", port=8000)
