# How to run Homework 5

Four MCP servers are registered in [.mcp.json](.mcp.json): `github`, `filesystem`, `notion` and the custom `lorem-ipsum`. Run all commands from `homework-5/` unless a step says otherwise.

## Prerequisites

- [Claude Code](https://code.claude.com/docs)
- [uv](https://docs.astral.sh/uv/) for the custom server (needs Python 3.10 or later)
- Node.js with `npx` for the Filesystem server
- A GitHub personal access token and a Notion account

## 1. Install dependencies

```bash
cd custom-mcp-server
uv sync
cd ..
```

This installs the versions locked in `uv.lock`, including `fastmcp`.

## 2. Run the server

Claude Code starts the server itself (step 3), so this step is only a check:

```bash
uv run --directory custom-mcp-server server.py
```

The server uses the stdio transport: it prints a start-up message and waits for a client on standard input. Stop it with `Ctrl+C`.

Run the tests:

```bash
uv run --directory custom-mcp-server pytest -q
```

## 3. Connect the MCP configuration

The entry for the custom server in `.mcp.json`:

```json
"lorem-ipsum": {
  "command": "uv",
  "args": ["run", "--directory", "custom-mcp-server", "server.py"]
}
```

Settings used by the other servers:

| Server | What to set |
|---|---|
| `github` | Export `GITHUB_PAT` in the shell before starting Claude Code. Never write the token into `.mcp.json`. |
| `filesystem` | The server can read and write `${HOME}/Desktop/TMP`. Create that folder or change the path. |
| `notion` | Sign in through the browser: run `/mcp` in Claude Code and choose `notion`. |

Start Claude Code from `homework-5/`, approve the project's MCP servers when asked, and check with `/mcp` that they are connected. The path to the custom server is relative, so starting from another directory will not work.

## 4. Use and test the `read` tool

Ask Claude:

```
Use the lorem-ipsum read tool to get the first 30 words.
```

```
Use the lorem-ipsum read tool with word_count 10.
```

The second request returns:

```
Lorem ipsum dolor sit amet, consectetur adipiscing elit. Sed do
```

| Call | Result |
|---|---|
| `read()` | first 30 words |
| `read(word_count=N)` | first N words |
| N larger than the file (69 words) | the whole text |
| N below 1 | error: `word_count must be at least 1` |

A word is anything between spaces or line breaks, so punctuation stays attached to its word. The words are returned separated by single spaces.

The same content is available as a resource: `lorem://words` (30 words) or `lorem://words?word_count=10`.

## Resources and tools

- **Resources** are URIs that Claude can read from, such as files or API data. Here `lorem://words{?word_count}` exposes the text of `lorem-ipsum.md`.
- **Tools** are actions Claude can call to perform an operation, such as reading a file or running a command. Here `read` performs the read: it fetches the resource above and returns its content.

The word limit is implemented only in the resource, so the two cannot return different results.
