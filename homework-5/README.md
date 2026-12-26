# Homework 5: MCP Servers

> **Student Name**: Marharyta Ilinova
> **Date Submitted**: 2026-12-26
> **AI Tools Used**: Claude Code

---

## Overview

Four MCP (Model Context Protocol) servers connected to Claude Code: three existing ones (GitHub, Filesystem, Notion) and one custom server written with [FastMCP](https://gofastmcp.com). All four are registered in [.mcp.json](.mcp.json).

**How to install, run, connect and test: [HOWTORUN.md](HOWTORUN.md).**

| Server | Type | What was done with it |
|---|---|---|
| `github` | remote, HTTP | listed and summarized the pull requests of my fork |
| `filesystem` | local, stdio | listed the PDF files in `~/Desktop/TMP` |
| `notion` | remote, HTTP, browser sign-in | returned the last 5 bugs of this project |
| `lorem-ipsum` | custom, local, stdio | returned the first N words of a text file |

## Results

### GitHub MCP

![GitHub MCP lists the pull requests of the repository](docs/screenshots/github-mcp-result.png)

### Filesystem MCP

![Filesystem MCP lists PDF files with their sizes](docs/screenshots/filesystem-mcp-result.png)

### Notion MCP

![Notion MCP returns the last five bugs with page links](docs/screenshots/jira-or-notion-mcp-result.png)

I did not use an existing bug tracker database. I created a new Notion database for this homework and filled it with the bugs and tasks from my previous homeworks (1, 2 and 4). The `Bugs` database was filled through the same Notion MCP server from [docs/notion-bugs.md](docs/notion-bugs.md): 13 bugs and 4 tasks taken from the history of this repository. About that data:

- `BUG-10`, `BUG-11` and `BUG-12` were seeded on purpose for the homework 4 exercise, so they are not accidental defects.
- Severity was assigned while compiling the list; the original records mostly did not have it.

### Custom MCP server

![The read tool returns 10 words, then 30 words by default](docs/screenshots/custom-mcp-read-tool-result.png)

## Custom server

[server.py](custom-mcp-server/server.py) reads [lorem-ipsum.md](custom-mcp-server/lorem-ipsum.md) and offers it in two ways:

- **Resource** `lorem://words{?word_count}`: a URI that Claude can read from. It returns the first `word_count` words, 30 by default.
- **Tool** `read(word_count=30)`: an action Claude can call. It reads the resource and returns its content.

Decisions the task did not cover:

- A word is anything between spaces or line breaks.
- A `word_count` larger than the file returns the whole text.
- A `word_count` below 1 is an error.

The word limit is implemented once, in the resource, so the tool and the resource cannot disagree.

## How AI was used

Claude Code (Claude Sonnet 5.6) was used to:

- collect the bugs for the Notion database from commits, review notes and reports in this repository;
- write the custom server test-first: the tests were written and seen to fail before the server code;
- write the documentation.

I signed in to the services, ran the prompts shown above and took the screenshots.

## Verification

- 11 [tests](custom-mcp-server/tests/test_server.py) call the server through an in-memory MCP client: default and custom word counts, the tool against the resource, too large and too small values.
- The server was also started over stdio with the command from `.mcp.json`, and then called from Claude Code.
- No token is stored in the repository: the GitHub token comes from the `GITHUB_PAT` environment variable.

## Problems met and how they were solved

| Problem | Solution |
|---|---|
| The Notion server was first registered in a second `.mcp.json` at the repository root | moved the entry into `homework-5/.mcp.json` |
| The installed MCP SDK renamed `McpError` to `MCPError`, so the first test run failed on import | used the new name |
