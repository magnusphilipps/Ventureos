# 0004 — Orchestration: plain Python now, evaluate LangGraph at M5

**Date:** 2026-12-06 · **Status:** accepted (to be revisited at M5)

**Context.** LangGraph (stable since v1.0, October 2025) is a graph-based runtime for agent workflows. It offers durable execution and checkpointing, human-in-the-loop interrupts, parallel nodes and typed state.

**Where it would genuinely help VentureOS:**
- **Research loops (M5–M6).** The research step goes search → read → "is the evidence enough?" → search again. That is a cycle, which is LangGraph's core strength.
- **Founder answers (M9).** Pausing a run to wait for a founder's answer, then resuming, matches LangGraph's interrupt and checkpoint features.
- **Running the Founder, Market and Company engines in parallel** to cut wall-clock time.

**Where it doesn't help yet:**
- M0–M3 involve no LLM and run in a straight line, so there is nothing to orchestrate.
- It adds a layer of abstraction while the main goal is learning how the system works.
- Its checkpoint storage overlaps with our append-only run folders, and we'd have to decide which is the record of truth.

**Decision.**
- Write every stage as a plain function, `run(inputs, upstream) -> PydanticModel`, with explicit typed inputs. That is the shape of a LangGraph node, so adopting LangGraph later means wrapping these functions, not rewriting them.
- At M5 (the first real research loop), build that loop once in plain Python. Adopt LangGraph if its control flow becomes hard to read or to resume.
- If adopted, the Anthropic SDK stays inside the nodes. We don't switch to LangChain model wrappers, and run folders remain the record of truth.
