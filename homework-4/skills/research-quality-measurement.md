---
name: research-quality-measurement
description: Defines how to check bug research against the source code and which quality level to assign.
---

# Research Quality Measurement

## What to check

Split the research into claims. Each claim is one of:

- **Reference:** a `file:line` reference points to the code it describes.
- **Snippet:** the quoted code matches the source exactly, ignoring only leading indentation.
- **Root cause:** the explanation follows from the code and accounts for the reported symptom.

Check every claim against the current source file. Mark it **Correct** or **Incorrect**. A claim that cannot be checked is Incorrect. A line number that is off by one is Incorrect.

Accuracy = correct claims / all claims, as a percentage.

## Levels

Use the first level whose conditions are all met.

| Level | Accuracy | Root causes | Result |
|---|---|---|---|
| **EXCELLENT** | 100% | all correct | PASS |
| **GOOD** | at least 80% | all correct | PASS |
| **WEAK** | at least 50% | at least one correct | FAIL |
| **UNRELIABLE** | any | any | FAIL |

The minimum level for planning a fix is **GOOD**. If the research does not cover every problem in the bug report, the level is WEAK at best.

## How to report

State the level, the number of correct and total claims, the accuracy and the reason for the level. For every incorrect claim, give the claimed value, the actual value and the effect on the fix.
