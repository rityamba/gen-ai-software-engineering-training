# Homework 6: Build a personal AI development harness

Build a reusable development harness that takes a task from a written request to a tested change and a pull request (PR) ready for review. Your harness includes the instructions, agents, skills, tools, permissions, and project memory that guide the work.

Your final task is to give the harness a real assignment: **Build the Transaction Processing Pipeline**. The agents develop the application. The finished application runs as independent microservices that exchange JSON files. A reviewer must be able to stop the development harness, run the application, and use an MCP client to read the final transactions.

Use the coding assistant, language, and framework of your choice. Submit your harness configuration and the application it builds.

## Task 1. Configure the harness and its permissions

Create a project instruction file such as `AGENTS.md`. Define the responsibilities of the specification, implementation, testing, and documentation agents. For each agent, identify the input it reads, the tools it can use, the output it produces, and who uses that output next.

Configure baseline permissions in your coding tool. Record the settings in the repository so another student can reproduce them.

| Action | Baseline permission |
| :--- | :--- |
| Read project files and memory, edit files on the task branch, run local tests and coverage | Allow the agents that need these actions to perform them. |
| Look up framework documentation | Allow the implementation agent to query Context7 through the Model Context Protocol (MCP). |
| Install dependencies, push a branch, or publish a PR | Require your approval. The harness can prepare the PR locally. |
| Read credentials, write outside the project workspace, or push directly to the main branch | Block these actions. |

Document how to start the harness and change its permissions. Demonstrate one allowed action and one blocked action. For the blocked action, use a harmless test file or a permission preview.

## Task 2. Build the development workflow

Create a command or entry point that accepts a task description. Connect the agents through reusable skills. Document the command and each handoff so a reviewer can follow one task through the workflow.

1. **Write the specification.** Read project memory and inspect the relevant files. Use the [Homework 3 specification template](../homework-3/specification-TEMPLATE-example.md) to create `specification.md` before editing application code. Include the objective, testable requirements, implementation notes, starting and ending states, and a list of implementation tasks. For each task, record the prompt, target file, entry point, and expected behavior.
2. **Implement the change.** Work through the specification on a task branch. Use Context7 to check the chosen framework. Record at least two queries in `research-notes.md`, with the library ID and the decision each answer informed.
3. **Write and run tests.** Derive tests from the acceptance criteria. Fix failures and rerun the tests. Configure a hook that blocks a push when unit test coverage is below 80%. Aim for 90%.
4. **Document and review.** Update the project documentation. Compare the changes and test results with the specification. Identify any unmet requirement before marking the task complete.
5. **Prepare the PR.** Generate a title and description with the original task, the changes, instructions for verification, and test results. Include links to the specification, documentation, and supporting evidence. Leave the PR ready for your review.

## Task 3. Give the harness persistent project memory

Create a versioned location such as `memory/`. Start with the project facts you can verify and a list of open questions. Configure the harness to read this memory at the start of each task.

At the end of each implementation, have the harness update memory with the features now available, their contracts, the decisions that affect later work, and lessons from the tests. Link each new or corrected fact to its source, such as a file, test, or specification. Keep credentials and transaction records out of memory.

Document how to inspect a memory update. Include a way to start a fresh session and check that it can use a fact recorded by an earlier run.

## Final task. Use your harness to build the Transaction Processing Pipeline

Start from the supplied [sample transactions](sample-transactions.json). Save your task request and invoke the development entry point from Task 2. Give it the application requirements below. Record the command or prompt you used and the specification it produced. Let the harness implement the application, run its tests, update its documentation and memory, and prepare the PR.

### Build three or more microservices

Give each service its own process and start command. Name services for the work they do. A runner loads the sample array, writes one JSON file per transaction, starts the services, and reports when every input has a final result.

| Order | Microservice | Required behavior |
| :--- | :--- | :--- |
| 1 | Validation | Check required fields, amount rules, and ISO 4217 currency codes. Write a final result with a reason for each rejected transaction. Pass valid transactions to fraud detection. |
| 2 | Fraud detection | Assign a risk score. Specify rules for high amounts, unusual times, and cross-border activity. Document which fields each rule requires and what happens when the input lacks that information. Pass the score and reasons to the next service. |
| 3 | Compliance, settlement, or reporting | Choose at least one of these services. Define its decision in the specification and write the final transaction with its outcome. |

Use exact decimal arithmetic for amounts. Write audit entries with an ISO 8601 timestamp, service name, transaction ID, and outcome. Keep names and account numbers out of logs.

### Exchange files between services

Use the shared file system for every handoff. Each service claims a complete input file, processes it, and publishes a complete JSON file for the next service or the results directory. Document how services avoid reading a partial file or processing the same file twice.

| Directory | Purpose |
| :--- | :--- |
| `shared/input/` | The runner places a file here for validation. |
| `shared/processing/<service>/` | A service moves the file here when it claims the work. |
| `shared/output/<next-service>/` | The producer publishes a record here. The named service reads it as input. |
| `shared/results/` | The service that makes the final decision writes one final record per transaction ID. |

Use this envelope for messages between services. Preserve the transaction ID through every handoff.

```json
{
  "message_id": "914515f5-4e8c-492c-ac97-ddd8b49cb259",
  "timestamp": "2026-03-16T10:00:00Z",
  "source_stage": "validation",
  "target_stage": "fraud_detection",
  "message_type": "transaction",
  "data": {
    "transaction_id": "TXN001",
    "amount": "1500.00",
    "currency": "USD",
    "status": "validated"
  }
}
```

### Make the final transactions available through MCP

Build a read-only results server with FastMCP or an equivalent MCP framework for your stack. Register it alongside Context7 in `mcp.json` or your tool's equivalent. Have it read the completed files in `shared/results/`.

| MCP interface | Expected response |
| :--- | :--- |
| Tool `get_transaction_status(transaction_id)` | Return the final transaction record for that ID, including its outcome and any rejection reason. Return a clear response when no final record exists. |
| Tool `list_pipeline_results()` | Return all final transaction records, including rejected transactions. |
| Resource `pipeline://summary` | Return the latest run summary with the total number of transactions and counts by outcome. |

Build a simple front end that shows results and rejection reasons. Prefer a web page. A formatted CLI is acceptable if a web interface is impractical. Add a `run-pipeline` skill that runs the application and reports outcomes, and a `validate-transactions` skill that checks the input without starting the other services.

### Verify the final run and submit your PR

- Run unit tests for each service. Run an integration test in a temporary directory that starts the services, passes files through them, and checks the final records through MCP.
- Run the application on all eight supplied transactions. Check that the input IDs, the final file IDs, and the IDs returned by MCP match exactly, with one result per ID. Show that `TXN006` is rejected for its invalid currency and that the MCP summary agrees with the files.
- Inspect the memory change from this run. Start a fresh harness session and ask it which service rejects an invalid currency and where to find the test. Include its answer and the memory entry it used.
- Include your name, a description of the harness, the application stack, and a diagram of the file handoffs in your submission README. In `HOWTORUN.md`, give the commands to start the harness, run each service or the full application, open the front end, query MCP, and run tests.
- Save screenshots in `docs/screenshots/` showing the pipeline run, front end, coverage, run skill, coverage hook, and MCP calls. Include both a Context7 lookup and a query for final results.
- Review the PR prepared by the harness and submit it on your fork. Link the kickoff request, specification, memory change, permission check, screenshots, and a short presentation in `docs/presentation.pdf`. The presentation should show the harness workflow, application architecture, demo results, and one lesson the harness saved for future tasks.
