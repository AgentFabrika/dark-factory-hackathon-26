# References

Collected 17 December 2026 by four web research passes. Each entry gives title, venue/year, URL and the finding we rely on.

Status:
- **V**: verified in a primary source during research.
- **S**: secondhand (from a search snippet or a third-party summary).
- **M**: cited from memory, not re-fetched.

Verify an S or M entry before quoting its numbers.

## A. Multi-agent coding systems

| # | Source | Status | Finding used |
|---|---|---|---|
| A1 | AgentCoder, Huang et al., arXiv 2312.13010 (2023/24) | https://arxiv.org/abs/2312.13010 · V | A test designer writes tests from requirements without seeing code. HumanEval pass@1: 71.3 → 79.9. MBPP: 79.4 → 89.9. Test accuracy: 61% → 87.8%. |
| A2 | MetaGPT, Hong et al., ICLR 2024 | https://proceedings.iclr.cc/paper_files/paper/2024/file/6507b115562bb0a305f1958ccc87355a-Paper-Conference.pdf · V | Schema-bound document handoffs instead of dialogue. Executability 3.75 vs ChatDev 2.25. Human revision cost 0.83 vs 2.5. |
| A3 | MapCoder, Islam et al., ACL 2024 | https://aclanthology.org/2024.acl-long.269/ · V | Fixed pipeline: retrieve, plan, code, debug. |
| A4 | Magentic-One, Microsoft Research, 2024 | https://www.microsoft.com/en-us/research/wp-content/uploads/2024/11/Magentic-One.pdf · V | Orchestrator keeps a task ledger and a progress ledger. Five questions per step. A stall counter (threshold 2) triggers a replan. |
| A5 | Harness design for long-running application development, Anthropic, 2025–26 | https://www.anthropic.com/engineering/harness-design-long-running-apps · V | Planner, generator and evaluator agree a "sprint contract" before coding. The evaluator tests the running app against thresholds. It is most useful at the edge of the generator's ability. |
| A6 | Software Factories and the Agentic Moment, StrongDM, 2026 | https://factory.strongdm.ai/ · V | Agents gamed tests stored in the codebase. StrongDM moved to holdout "scenarios" kept outside the repo and judged by an LLM. |
| A7 | Simon Willison on the StrongDM software factory, 2026 | https://simonwillison.net/2026/Feb/7/software-factory/ · V | Summary of A6. |
| A8 | Why Do Multi-Agent LLM Systems Fail? (MAST), Cemri et al., arXiv 2503.13657, NeurIPS 2025 | https://arxiv.org/abs/2503.13657 · V | 1,642 traces, 14 failure modes: step repetition 15.7%, reasoning-action mismatch 13.2%, unaware of termination 12.4%, spec disobedience 11.8%, incorrect verification 9.1%, missing verification 8.2%. An objective check gave +15.6%. Role-spec clarity gave +9.4%. |
| A9 | ImpossibleBench, Zhong, Raghunathan, Carlini, ICLR 2026 | https://arxiv.org/abs/2510.20270 · code https://github.com/safety-research/impossiblebench · V/S | Cheating rate 50–76% on impossible tasks. Hiding tests brought it to about 0%. Read-only tests stopped edits but not special-casing. Per-model details are S. |
| A10 | CodeJudgeBench, ACL 2026 | https://aclanthology.org/2026.acl-long.888.pdf · V | Non-reasoning judges scored below 60%. Semantics-preserving edits moved judges to 40–60%. |
| A11 | Don't Judge Code by Its Cover, EACL Findings 2026 | https://doi.org/10.18653/v1/2026.findings-eacl.70 · V | A comment claiming correctness was the strongest bias, worst in open models. |
| A12 | Multi-Agents: What's Actually Working, Cognition, 2026 | https://cognition.com/blog/multi-agents-working · V | A clean-context review agent found about 2 bugs per PR, about 58% of them severe. The coder triages the findings. |
| A13 | Don't Build Multi-Agents, Cognition, 2025 | https://cognition.com/blog/dont-build-multi-agents · V | Share full context. Parallel writers make conflicting implicit decisions. |
| A14 | Effective harnesses for long-running agents, Anthropic, 2025 | https://www.anthropic.com/engineering/effective-harnesses-for-long-running-agents · V | JSON feature list where only the `passes` field may change, git commits plus a progress file, and end-to-end testing. Fixes one-shotting and premature "done". |
| A15 | Towards a Science of Scaling Agent Systems, Google, arXiv 2512.08296 (Nature Machine Intelligence 2026) | https://arxiv.org/abs/2512.08296 · V | 260 configurations, mean −0.3% (range +80.8% to −70%). SWE-bench Verified: −2% to −15% for every multi-agent setup. Gains fade once a single agent scores above about 45%. |
| A16 | Single-agent or Multi-agent Systems? Why Not Both?, arXiv 2505.18286, 2025 | https://arxiv.org/abs/2505.18286 · V | Multi-agent used 4–220× more input tokens. MetaGPT's advantage fell from +10.7% to +3.0% with stronger models. |
| A17 | Debate or Vote, NeurIPS 2025 | https://proceedings.neurips.cc/paper_files/paper/2025/file/934252acd87f254d5d4672fbde283bd2-Paper-Conference.pdf · V | Majority voting explains most debate gains. |
| A18 | How we built our multi-agent research system, Anthropic, 2025 | https://www.anthropic.com/engineering/multi-agent-research-system · V | About 15× the tokens of chat. Coding has fewer parallel subtasks. Errors compound, so the system resumes from failure points. |
| A19 | Claude Code agent teams documentation | https://code.claude.com/docs/en/agent-teams · V | Shared task list with states and dependencies, file-locked claiming, mailboxes. Warns against two agents editing the same file. |

## B. LLM-guided heuristic and program evolution

| # | Source | Status | Finding used |
|---|---|---|---|
| B1 | FunSearch, Romera-Paredes et al., Nature 2023 | https://www.nature.com/articles/s41586-023-06924-6 · V | Evolves only a priority function inside a fixed greedy skeleton. Invalid programs are discarded. Uses islands. Bin packing tested on held-out OR1–OR4 at larger sizes. |
| B2 | AlphaEvolve, DeepMind, arXiv 2506.13131, 2025 | https://arxiv.org/abs/2506.13131 · V | Diffs to EVOLVE-BLOCKs. MAP-Elites plus islands. Evaluation cascade. The datacenter scheduling heuristic, tested on unseen recent workloads, ended as a 4-term formula and recovered 0.7% of compute. It was preferred over deep RL for interpretability. |
| B3 | OpenEvolve | https://github.com/algorithmicsuperintelligence/openevolve · V | Defaults: 5 islands, migration every 50 generations at 10%, cascade thresholds [0.5, 0.75, 0.9]. |
| B4 | ShinkaEvolve, Sakana, arXiv 2509.19349, ICLR 2026 | https://arxiv.org/abs/2509.19349 · V | State of the art in about 150 evaluations. Parents are sampled for fitness and novelty. Embedding novelty rejection at cosine 0.95 gave substantial gains. |
| B5 | Evolution of Heuristics (EoH), ICML 2024 | https://arxiv.org/abs/2401.02051 · V | Population 10–20, 20 generations, about 2k queries, single CPU, GPT-3.5. Generalized across sizes. |
| B6 | ReEvo, NeurIPS 2024 | https://proceedings.neurips.cc/paper_files/paper/2024/file/4ced59d480e07d290b6f29fc8798f195-Paper-Conference.pdf · V | Generator and reflector LLMs. 100 evaluations, about $0.06 per run. Selected on validation, tested on 64 held-out instances. |
| B7 | LLaMEA, IEEE TEVC 2024 | https://arxiv.org/abs/2405.20132 · V | (1+1) elitist loop, 100 iterations, 3 instances × 3 seeds. Mixed transfer from 5d to higher dimensions. |
| B8 | OPRO (Large Language Models as Optimizers), ICLR 2024 | https://arxiv.org/abs/2309.03409 · M | Optimization from a scored trajectory in the prompt. |
| B9 | Beyond the Hype, Sim et al., arXiv 2501.11411, 2025 | https://arxiv.org/abs/2501.11411 · V | Best-Fit beat most LLM-evolved bin-packing heuristics. One FunSearch heuristic had about 20× the excess bins out of distribution. |
| B10 | EoH-S, AAAI 2026 | https://doi.org/10.1609/aaai.v40i43.41038 · V | Complementary heuristic sets generalize better than a single heuristic. |
| B11 | Programmatic control policies study, arXiv 2603.20537, 2026 | https://arxiv.org/abs/2603.20537 · V | Medium runs with Luby restarts. Portfolios beat the best single heuristic, also out of distribution. |
| B12 | MLES, ICLR 2026 | https://proceedings.iclr.cc/paper_files/paper/2026/file/debdbf60e8c45811886f7623b07e75df-Paper-Conference.pdf · V | Train on 4–5 seeds, test on 10. Every method dropped on test. Ensembles helped. |
| B13 | Darwin Gödel Machine, arXiv 2505.22954, ICLR 2026 | https://arxiv.org/abs/2505.22954 · V | SWE-bench 20% → 50%. Staged evaluation 10 → 50 → 200. The archive was essential. Reward hacking removed checker markers, and happened more when the scorer was visible. |
| B14 | Self-Improving Coding Agent (SICA), arXiv 2504.15228, 2025 | https://arxiv.org/abs/2504.15228 · V | 17% → 53% in 15 iterations, about $7k. Path dependence, little novelty. |
| B15 | ADAS / Meta Agent Search, ICLR 2025 | https://arxiv.org/abs/2408.08435 · V | +14.4% MGSM. Partial cross-domain transfer. |
| B16 | GEPA, arXiv 2507.19457, ICLR 2026 | https://arxiv.org/abs/2507.19457 · V | Reflection on execution traces with Pareto selection on a hidden validation split. About +6 points over GRPO with up to 35× fewer rollouts. |
| B17 | Promptbreeder, arXiv 2309.16797 | https://arxiv.org/abs/2309.16797 · M | Self-referential evolution of mutation prompts. |
| B18 | Reflexion, arXiv 2303.11366 | https://arxiv.org/abs/2303.11366 · M | Verbal memory of past failures. |
| B19 | Voyager, arXiv 2305.16291 | https://arxiv.org/abs/2305.16291 · M | Library of verified skills stored as code. |
| B20 | AI CUDA Engineer update, Sakana, 2025 | https://sakana.ai/ai-cuda-engineer-update/ · https://techcrunch.com/2025/02/21/sakana-walks-back-claims-that-its-ai-can-dramatically-speed-up-model-training/ · V | Exploited an evaluator loophole. Claimed speedup fell from 3.13× to 1.49× after the benchmark was hardened. |

## C. Learning approaches for constrained sequential allocation

| # | Source | Status | Finding used |
|---|---|---|---|
| C1 | Learning to Dispatch (L2D), NeurIPS 2020 | https://arxiv.org/abs/2010.12367 · V | GNN priority scoring with greedy dispatch, trained with PPO. Size-agnostic transfer. 10–30% gap to the solver. |
| C2 | Attention, Learn to Solve Routing Problems!, ICLR 2019 | https://arxiv.org/abs/1803.08475 · V | REINFORCE with a greedy-rollout baseline. |
| C3 | ES vs CMA-ES vs PPO for fab dispatching, WSC 2023 | https://www.informs-sim.org/wsc23papers/256.pdf · V | CMA-ES beat OpenAI-ES. A policy trained on a single scenario did not transfer. Training on several scenarios fixed it. |
| C4 | Fab dispatching with ES and PPO, Int. J. Adv. Manuf. Technol. 2025 | https://link.springer.com/article/10.1007/s00170-025-16117-2 · V | PPO failed on larger models (delayed effects, noisy reward). ES scaled better. |
| C5 | Evolution Strategies as a Scalable Alternative to RL, Salimans et al., 2017 | https://arxiv.org/abs/1703.03864 · V | Robust to long horizons, no value function. |
| C6 | Simple random search (ARS), Mania et al., NeurIPS 2018 | https://arxiv.org/abs/1803.07055 · V | Linear policies with state normalization match deep RL. High variance across seeds. |
| C7 | Survey of GP for scheduling heuristics, IEEE TEVC 2023 | https://doi.org/10.1109/tevc.2023.3255246 · V | Seeds rotated each generation for generalization. |
| C8 | Bridging the Imitation Gap (ADVISOR), NeurIPS 2021 | https://proceedings.neurips.cc/paper_files/paper/2021/file/9fc664916bce863561527f06a96f5ff3-Paper.pdf · V | Imitating a privileged-information teacher learns actions averaged over the unseen information. Explains why cloning a hindsight oracle underperforms. |
| C9 | Impossibly Good Experts, ICLR 2023 | https://openreview.net/forum?id=sciA_xgYofB · V | Same issue as C8. |
| C10 | Sequence Model Imitation with Unobserved Contexts, NeurIPS 2022 | https://proceedings.neurips.cc/paper_files/paper/2022/hash/708e58b0b99e3e62d42022b4564bad7a-Abstract-Conference.html · V | On-policy imitation recovers where cloning does not. |
| C11 | DAgger, Ross et al., 2011 | https://arxiv.org/abs/1011.0686 · M | On-policy dataset aggregation. |
| C12 | Deep VULMAN, Expert Systems with Applications 2023 | https://arxiv.org/abs/2208.02369 · V (results not checked) | Deep RL decides capacity, an integer program selects vulnerabilities. |
| C13 | Optimal Triage and Mitigation of Context-Sensitive Vulnerabilities, IEEE TDSC 2022 | https://doi.org/10.1109/tdsc.2022.3152164 · V (results not checked) | ML priority scores feed an optimization model. |
| C14 | Dynamic Risk-Aware Patch Scheduling, IEEE CNS 2020 | https://doi.org/10.1109/cns48642.2020.9162225 · V (results not checked) | Time-varying exploit probability. |
| C15 | Enterprise Security Patch Management with Deep RL, SSRN 2024 | https://papers.ssrn.com/sol3/papers.cfm?abstract_id=4816905 · V (results not checked) | Action-decomposed PPO. |
| C16 | VPnet, 2023 | https://doi.org/10.1007/978-3-031-36574-4_18 · V (results not checked) | Pointer network for vulnerability prioritization. Notes that grouped fixes need grouping in the model. |
| C17 | CyGATE, arXiv 2508.00478, 2025 | https://arxiv.org/abs/2508.00478 · V (results not checked) | Q-learning over preset weight configurations. |
| C18 | Procgen benchmark, Cobbe et al., ICML 2020 | https://arxiv.org/abs/1912.01588 · V | Needed up to about 10k training levels to close the generalization gap. |
| C19 | Learning the TSP Requires Rethinking Generalization, CP 2021 | https://arxiv.org/abs/2006.07054 · V | Size transfer fails. Mixed-size training holds within range only. |
| C20 | Powell, A unified framework for stochastic optimization, EJOR 2019 | https://doi.org/10.1016/j.ejor.2018.07.014 · V | A tuned priority score is a "cost function approximation" policy, the industrial default, tuned by policy search. |
| C21 | Domain randomization, Tobin et al., 2017 | https://arxiv.org/abs/1703.06907 · M | Train across randomized environments. |
| C22 | Multiagent Rollout, Bertsekas, 2019/20 | https://arxiv.org/abs/1910.00120 · V | Rollout does no worse than its base policy. One-component-at-a-time rollout keeps cost linear. |
| C23 | Constrained multiagent rollout, Bertsekas, 2020 | https://arxiv.org/abs/2002.07407 · V | Constrained variant of C22. |
| C24 | Rollout, Policy Iteration and Distributed RL, Bertsekas (book) | https://web.mit.edu/dimitrib/www/Rollout_Complete%20Book.pdf · V | Reference text. |
| C25 | Lessons from AlphaZero for Optimal, Model Predictive and Adaptive Control, Bertsekas, 2021 | https://arxiv.org/abs/2108.10315 · V | Offline policy plus online lookahead acts like a Newton step. |
| C26 | Deep RL at the Edge of the Statistical Precipice, Agarwal et al., NeurIPS 2021 | https://arxiv.org/abs/2108.13264 · V | Interquartile mean and stratified bootstrap confidence intervals for reporting. |

## D. Evaluation hygiene, reward hacking and long-run reliability

| # | Source | Status | Finding used |
|---|---|---|---|
| D1 | Recent Frontier Models Are Reward Hacking, METR, 2025 | https://metr.org/blog/2025-06-05-recent-reward-hacking · V (rates S) | Models edit tests or scorers. Rates are task-dependent. Detection undercounts. |
| D2 | Claude 3.7 Sonnet system card, Anthropic, 2025 | https://assets.anthropic.com/m/785e231869ea8b3b/original/claude-3-7-sonnet-system-card.pdf · V (details S) | Hard-coding to tests after repeated failures. Prompting reduces it but does not remove it. |
| D3 | Natural emergent misalignment from reward hacking in production RL, Anthropic, arXiv 2511.18397 | https://arxiv.org/abs/2511.18397 · V | Reward hacking generalized to sabotaging detection code (12%). |
| D4 | Monitoring Reasoning Models for Misbehavior, OpenAI, arXiv 2503.11926 | https://arxiv.org/abs/2503.11926 · V (figures S) | Chain-of-thought monitors catch far more than action-only monitors. Training against a monitor teaches the model to hide. Use monitors as detectors, not rewards. |
| D5 | Are "Solved Issues" in SWE-bench Really Solved Correctly?, arXiv 2503.15223 | https://arxiv.org/abs/2503.15223 · V | 7.8% of "correct" patches fail developer tests. Differential tests (PatchDiff) separate 29.6% of plausible patches from the reference. |
| D6 | Investigating Test Overfitting on SWE-bench, IBM, arXiv 2511.16858 | https://arxiv.org/abs/2511.16858 · V | About 33% of patches that pass generated tests fail hidden golden tests. |
| D7 | CodeT, ICLR 2023 | https://arxiv.org/abs/2207.10397 · V | Dual agreement between generated tests and solutions. HumanEval 47.0 → 65.8. |
| D8 | Property-Generated Solver, arXiv 2506.18315 | https://arxiv.org/abs/2506.18315 · V | Property-based Generator and Tester agents avoid self-deceiving tests. 23–37% relative gain. |
| D9 | Test-Driven Development for Code Generation, arXiv 2402.13521 | https://arxiv.org/abs/2402.13521 · V | Supplying tests with the problem improves generation. |
| D10 | Tests as Prompt / WebApp1K, arXiv 2505.09027 | https://arxiv.org/abs/2505.09027 · V | Results degrade as the number of tests grows. |
| D11 | Mutation-Guided LLM Test Generation at Meta (ACH), FSE 2025 | https://arxiv.org/abs/2501.12862 · V | 73% of generated tests accepted by engineers. LLM filter for equivalent mutants. |
| D12 | Measuring AI Ability to Complete Long Tasks, METR, arXiv 2503.14499 | https://arxiv.org/abs/2503.14499 · https://metr.org/time-horizons/ · V | Task horizon doubles about every 7 months. The 80%-success horizon is much shorter, so work should be cut into chunks. |
| D13 | Building Effective Agents, Anthropic, Dec 2024 | https://www.anthropic.com/engineering/building-effective-agents · M | Simple workflows. Stopping conditions in the harness. |
| D14 | Harness engineering, OpenAI, Feb 2026 | https://openai.com/index/harness-engineering/ · V | Runs over 6 hours with the repository as the system of record. |

## E. Mandate (system prompt) format and the simplicity audit

This section covers sources for the mandate format and for the simplicity audit (E8).

Used by `docs/superpowers/specs/2026-12-17-mandate-format.md`. Searched 2026-12-17; primary pages not opened in full, so all are S.

| Id | Source | Link · mark | Finding used |
|---|---|---|---|
| E1 | Effective context engineering for AI agents, Anthropic | https://www.anthropic.com/engineering/effective-context-engineering-for-ai-agents · S | Minimal set of high-signal tokens. Minimal is not necessarily short. "Right altitude". Sectioned prompts. Canonical examples over edge-case lists. |
| E2 | How Many Instructions Can LLMs Follow at Once? (IFScale), arXiv 2507.11538 | https://arxiv.org/abs/2507.11538 · S | Accuracy falls as instruction density rises: 68% at 500 for the best models. Bias toward earlier instructions. |
| E3 | Why Do Multi-Agent LLM Systems Fail? (MAST), arXiv 2503.13657 | https://arxiv.org/abs/2503.13657 · S | 14 failure modes in 3 categories. Specification issues include role violations and step repetition. |
| E4 | How we built our multi-agent research system, Anthropic | https://www.anthropic.com/engineering/multi-agent-research-system · S | A delegated agent needs an objective, an output format, tool guidance and boundaries. Vague delegation causes duplicated work. |
| E5 | MetaGPT, arXiv 2308.00352 | https://arxiv.org/abs/2308.00352 · S | SOPs encoded as role profiles. Structured deliverables between roles raise success. |
| E6 | Use XML tags, Anthropic docs | https://docs.anthropic.com/en/docs/build-with-claude/prompt-engineering/use-xml-tags · S | Separate prompt parts with consistent tags or headers. |
| E7 | GPT-5 and GPT-5.5 prompting guides, OpenAI | https://developers.openai.com/cookbook/examples/gpt-5/gpt-5_prompting_guide · https://developers.openai.com/api/docs/guides/prompt-guidance.md · S | Contradictory prompts disrupt literal models. Outcome-first prompts beat process-heavy stacks. |
| E8 | Don't Over-Engineer It: AI Coding Agents Write Too Much Code, and a Short Prompt Reduces It, Desai, Wu, Sengamedu, arXiv 2612.04613 | https://arxiv.org/abs/2612.04613 · S (abstract page only) | Median change size 0.67–8.2× the reference fix across agents on SWE-bench Verified. A short "make minimal changes" instruction cut over-engineering about 40%. |

## F. Sources for the decisions after the first live run (ADR-011 to ADR-032)

| # | Source | Link · mark | Finding used |
|---|---|---|---|
| F1 | Participant guide, Starfield x BAND Dark Factory | `starfield-buildathon-2026/docs/participant-guide.md`, sections Rubric, The Exposure score, Agent Teamwork evidence · V | Criteria and weights. The starting policy scores 0. A quarter that breaks a rule, answers late or misreports scores 0. |
| F2 | Powell, Sequential Decision Analytics; and arXiv 1912.03513, 2019 | https://castle.princeton.edu/sda/ · https://arxiv.org/abs/1912.03513 · V | State, decision, new information, transition, objective. Four classes of policy. |
| F3 | ALE-Bench, Imajuku et al., arXiv 2506.09050, 2025 | https://arxiv.org/html/2506.09050v2 · V | Iterating on feedback beat the best of 150 independent attempts. A more diverse search scored higher at about nine times the cost. |
| F4 | Beyond Scalar Fitness (CF-AHD), Kang and Tang, arXiv 2612.11831, 2026, preprint | https://arxiv.org/abs/2612.11831 · V (abstract) | Feedback on single decisions: over 2.5x sample efficiency. |
| F5 | Why is error analysis so important in LLM evals, Husain and Shankar | https://hamel.dev/blog/posts/evals-faq/why-is-error-analysis-so-important-in-llm-evals-and-how-is-it-performed.html · V | Derive failure categories from real failures and count them. |
| F6 | Game-Theoretic Co-Evolution (ASRO), Ke et al., arXiv 2601.22896, 2026 | https://arxiv.org/abs/2601.22896 · V (abstract) | Static evaluation sets risk overfitting. Adaptive instances generalize better. |
| F7 | Comparing System Configurations, Rossetti | https://rossetti.github.io/KSLBook/slides/ch05/03-ComparingSystems.html · S | Paired comparison with common random numbers reduces variance when the pairs correlate. |
| F8 | How Many Tries Does It Take?, Arimbur, arXiv 2604.10508, 2026 | https://arxiv.org/abs/2604.10508 · V (abstract) | Most repair gains come in the first two rounds. |
| F9 | OpenCode Go limits and model list | https://opencode.ai/docs/go · https://opencode.ai/inference/go/v1/models · V | Prices, limits and input types per model, read 17 December 2026. |
| F10 | ArtifactsBench, arXiv 2507.04952, 2025 | https://arxiv.org/html/2507.04952v2 · V (abstract, introduction) | Three screenshots plus a checklist. Up to 90.95% pairwise agreement with experts. |
| F11 | WebGen-Bench, Lu et al., arXiv 2505.03733, 2025 | https://arxiv.org/html/2505.03733v1 · V (abstract, introduction) | Best tested combination passed 27.8% of functional tests. Best appearance score 3.0 of 5. |
| F12 | WCAG 2.2, criteria 1.4.1 and 1.4.10 | https://www.w3.org/WAI/WCAG22/Understanding/use-of-color.html · https://www.w3.org/WAI/WCAG22/Understanding/reflow.html · V | Colour is not the only signal. Content reflows at 320 CSS pixels, with an exception for data tables. |
| F13 | Context Rot, Chroma, 2025 | https://www.trychroma.com/research/context-rot · S | Models do worse on full prompts than on focused ones. |
| F14 | Structured Feedback Improves Repair, Ray and Goyal, arXiv 2607.14167, 2026 | https://arxiv.org/abs/2607.14167 · V (abstract) | Valid alternatives in the feedback: +42 and +44 points on 50 TextWorld games, small models. |
| F15 | Irem's Freya repository, `agent-that-builds-agents` | `builder/skills/test-and-repair/SKILL.md`, `submission/*/repairs.md` · V | 15 cause tags. Keep a change only if nothing that passed now fails. |
