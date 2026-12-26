"""Tests call the server through an in-memory MCP client, as Claude would."""

import asyncio
from pathlib import Path

import pytest
from fastmcp import Client
from fastmcp.exceptions import ToolError
from mcp.shared.exceptions import MCPError

from server import mcp

SOURCE = (Path(__file__).parent.parent / "lorem-ipsum.md").read_text(encoding="utf-8")
WORDS = SOURCE.split()


def read_resource(uri: str) -> str:
    async def call() -> str:
        async with Client(mcp) as client:
            return (await client.read_resource(uri))[0].text

    return asyncio.run(call())


def call_read(**arguments: int) -> str:
    async def call() -> str:
        async with Client(mcp) as client:
            return (await client.call_tool("read", arguments)).data

    return asyncio.run(call())


def test_resource_returns_30_words_by_default() -> None:
    assert read_resource("lorem://words").split() == WORDS[:30]


@pytest.mark.parametrize("count", [1, 5, 45])
def test_resource_returns_exactly_the_requested_words(count: int) -> None:
    assert read_resource(f"lorem://words?word_count={count}").split() == WORDS[:count]


def test_tool_returns_30_words_by_default() -> None:
    assert call_read().split() == WORDS[:30]


def test_tool_returns_the_same_content_as_the_resource() -> None:
    assert call_read(word_count=7) == read_resource("lorem://words?word_count=7")
    assert call_read(word_count=7) == "Lorem ipsum dolor sit amet, consectetur adipiscing"


def test_asking_for_more_words_than_the_file_has_returns_all_of_them() -> None:
    assert call_read(word_count=len(WORDS) + 100).split() == WORDS


@pytest.mark.parametrize("count", [0, -3])
def test_resource_rejects_a_count_below_one(count: int) -> None:
    with pytest.raises(MCPError, match="word_count must be at least 1"):
        read_resource(f"lorem://words?word_count={count}")


@pytest.mark.parametrize("count", [0, -3])
def test_tool_rejects_a_count_below_one(count: int) -> None:
    with pytest.raises(ToolError, match="word_count must be at least 1"):
        call_read(word_count=count)
