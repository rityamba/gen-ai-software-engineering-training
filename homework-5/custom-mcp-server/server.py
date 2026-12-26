"""Custom MCP server: returns the first N words of lorem-ipsum.md."""

from pathlib import Path

from fastmcp import Context, FastMCP

# Resolved from this file, so the server works whatever directory it is started in.
SOURCE = Path(__file__).with_name("lorem-ipsum.md")
DEFAULT_WORD_COUNT = 30

mcp = FastMCP(name="lorem-ipsum")


@mcp.resource("lorem://words{?word_count}", mime_type="text/plain")
def lorem_words(word_count: int = DEFAULT_WORD_COUNT) -> str:
    """The first `word_count` words of lorem-ipsum.md, separated by single spaces.

    A word is anything between spaces or line breaks. If the file has fewer
    words than requested, all of them are returned.
    """
    if word_count < 1:
        raise ValueError(f"word_count must be at least 1, got {word_count}")
    return " ".join(SOURCE.read_text(encoding="utf-8").split()[:word_count])


@mcp.tool
async def read(ctx: Context, word_count: int = DEFAULT_WORD_COUNT) -> str:
    """Read the first `word_count` words (default 30) of the lorem ipsum text."""
    result = await ctx.read_resource(f"lorem://words?word_count={word_count}")
    return result.contents[0].content


if __name__ == "__main__":
    mcp.run()  # stdio transport: the MCP client starts this process
