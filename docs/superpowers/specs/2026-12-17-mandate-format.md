# Mandate format for the five-seat factory

Status: adopted 2026-12-17. Replaces the plan's "about 700 words" cap (Task 3). That cap had no source, and it was already forcing rules out of the Conductor mandate.

## Why a format and not a word cap

| Finding | Source | Mark | Consequence for mandates |
|---|---|---|---|
| Aim for the minimal set of information that fully outlines expected behavior. Minimal does not necessarily mean short. Find the "right altitude" between brittle if-else prompts and vague ones. | Anthropic, *Effective context engineering for AI agents* | S | No word cap. Every line must change behavior, and nothing the seat needs may be missing. |
| Instruction-following degrades as the number of simultaneous instructions grows. Models show a bias toward earlier instructions. | Jaroslawicz et al., *How Many Instructions Can LLMs Follow at Once?* (IFScale), arXiv 2507.11538 | S | Limit the number of hard rules rather than the words. Put the shared invariants first. |
| Organize prompts into distinct sections with Markdown headers or XML tags. Prefer a few diverse, canonical examples over a laundry list of edge cases. | Anthropic, *Effective context engineering*; Anthropic docs, *Use XML tags* | S | Fixed sections. One canonical example per record a seat posts. |
| Each delegated agent needs an objective, an output format, guidance on tools, and clear task boundaries. Vague instructions made agents duplicate or misread work. | Anthropic, *How we built our multi-agent research system* | S | An "owns" section with write and read sets, and an exact record format per hand-off. |
| Specification issues are one of three failure categories in multi-agent systems: agents disobey their role, repeat steps, or lose track of when to stop. | Cemri et al., *Why Do Multi-Agent LLM Systems Fail?* (MAST), arXiv 2503.13657 | S | A complete decision table, so every incoming record has exactly one response, including stop and escalate. |
| Encoding SOPs as role profiles (name, goal, constraints) and passing structured deliverables between roles raises success rates. Fixed SOPs are brittle when the task changes. | Hong et al., *MetaGPT*, arXiv 2308.00352 | S | Roles with typed records. Escalation (`BLOCKED`) is the outlet for situations the SOP does not cover. |
| Vague or contradictory prompts disrupt reasoning in literal models. Newer guidance prefers shorter, outcome-first prompts over process-heavy stacks. | OpenAI GPT-5 and GPT-5.5 prompting guides (via secondary reports) | S | Zero contradictions, enforced by tests. State the outcome first, then the procedure. |
| A mandate says what a seat owns, how it takes work, how it hands work off, what makes it reject something and how it reports evidence. It must stay generic. | Participant guide, "Your mandates must be generic" | V | The section headings below follow these five clauses word for word. |

Marks follow `docs/research/references.md`: V verified first-hand, S secondhand (search summary, primary not opened in full), M from memory.

## The format

Every mandate has exactly these parts, in this order.

```text
Harness: OpenCode
Model: <model id>
Provider: OpenCode Go
Effort: <level>

# <Seat>
<Two or three sentences: your purpose in the factory and the outcome you are accountable for.>

## Ground rules
<Numbered. At most 12. Byte-identical in all five mandates.>

## What you own
- Write: <paths or artifacts this seat alone changes>
- Read: <what it reads>
- Never: <what it never reads or changes>

## How you take work
<Numbered wake loop: read the ledger, read the records addressed to you, find the row in the table, act, post, end your turn.>

| You see | You do | You post |
|---|---|---|
<One row for every record this seat can receive, including each BLOCKED evidence prefix
addressed to it and the "nothing new for you" case.>

## How you hand work off
<The exact `handoff.py post` command for each record this seat posts, each followed by one
canonical example record in a fenced block.>

## What makes you reject or escalate
<Seat-specific criteria. For the Verifier and the Evaluator: what earns REJECT or FAIL.
For the others: what counts as a real blocker.>

## How you report evidence
<What evidence contains: the commands run, numbers, the smallest reproduction. What it never contains.>

## Before you end your turn
<Three to five checks. They repeat the rules seats break most often, so they sit last in the prompt.>
```

## Rules the tests enforce

1. The four header lines appear first, as required by the guide and Global Constraints.
2. The eight section headings are present in this order.
3. `## Ground rules` is byte-identical across the five mandates and holds at most 12 numbered rules.
4. A verb appears in a `handoff.py post --verb` line only in a mandate whose seat may post it. The role map comes from `handoff.py`, not a second copy.
5. Every `BLOCKED` evidence prefix that one mandate sends `--to <Seat>` (`FIX`, `HANDOFF`, `DECISION`, `NUDGED`) has a row in that seat's table.
6. No track vocabulary and no banned words (unchanged).
7. A ceiling of 1,800 words per mandate. This is a bloat alarm, not a design target.
   - Never drop a reviewed rule to fit under it.
   - When a mandate nears the ceiling, cut repetition first.
   - If it still does not fit, raise the ceiling and record the reason in the commit.
   - History: at 1,500, a reviewed Conductor safety rule was cut to fit. That is the same failure that retired the 700-word cap (#11).
