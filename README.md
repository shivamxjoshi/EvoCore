# EvoCore

EvoCore is a small Python capability organism. Independent reasoning lobes look for useful gaps, consult public permissively licensed repositories for high-level inspiration, and produce one proposal each. A local verification gate checks proposed code and tests before registering it as a new ability.

```text
                  daily schedule / manual dispatch
                               |
             +-----------------+-----------------+
             |                 |                 |
       algorithms         automation        data_science
        lobe agent          lobe agent          lobe agent
             |                 |                 |
             +---------- proposal artifacts ----+
                               |
                 static safety + Ruff + pytest
                               |
                  registry + evolution log
                         |             |
                   Git commit      GitHub Pages
```

## What evolves

Abilities are standalone modules exposing `run(payload: dict) -> dict` and a `METADATA` mapping. `abilities/registry.json` is the authoritative index. The seeded `text_analyzer` and `json_diff` abilities make the project usable immediately. New code is never copied from repositories; the scout supplies license-filtered metadata and bounded README excerpts as inspiration to Gemini, then OpenRouter's free model, before the assimilation gate checks the generated proposal.

The gate parses source before execution, rejects unsafe operations and non-allowlisted imports, and runs Ruff plus the proposal's pytest file in a temporary, resource-limited Python process with a timeout. Registered abilities can compose one another through `abilities.*` imports. The internal router records autonomous calls and last-use times in the registry and evolution log. Do not treat generated source as trusted: review changes in repository history and keep the GitHub Actions token scoped to the permissions declared in the workflow.

The self-healer diagnoses labeled `self-heal` issues and failed proposal checks. A targeted model-generated patch is staged in a temporary repository copy and applied only after Ruff, pytest, and `node --check web/app.js` pass. Successful repairs are recorded in `metrics/healed_errors.json`; labeled issue repairs are committed to `main` before the issue is commented on and closed.

## Run locally

```bash
python -m pip install -r requirements.txt
ruff check .
pytest -q
python -m core.lobe_agent --lobe algorithms --offline
python -m core.assimilator
python evo_run.py --list
python evo_run.py text_analyzer --input '{"text": "hello world"}'
python core/daemon.py --interval 60
```

Offline mode uses deterministic local repository fixtures and the built-in fallback ability generator. For online scouting and model synthesis, set `GITHUB_TOKEN` for public repository search and optionally `GEMINI_API_KEY` and `OPENROUTER_API_KEY` for model failover. Model keys are read from the environment and are never written to files.

## Continuous evolution and dashboard

`.github/workflows/parallel_evolution.yml` starts three independent lobe jobs every 30 minutes, responds to opened/labeled issues, and supports manual dispatch with an optional capability name. Lobes can propose new abilities or tested upgrades to registered ones. The assimilation job downloads their proposal artifacts, applies the same local gate, commits only verified abilities and registry/log updates to `main`, copies modules into `web/abilities/`, and deploys `web/` to GitHub Pages. Enable Pages for the repository with GitHub Actions as the build source. The workflow token needs the declared `contents: write`, `issues: write`, Pages, and OIDC permissions. Configure the `GEMINI_API_KEY` and `OPENROUTER_API_KEY` Actions secrets for model failover.

The Dashboard v5 displays the generation count, verified ability total, last evolution time, inspiration repositories, test status, and each ability's self-use count from `web/evolution_log.json`. Select any ability to execute its Python module in Pyodide. Browser errors include a one-tap link to open a prefilled `self-heal` issue. The CLI runner only executes registered modules. Run the daemon from the repository root for continuous local cycles; pass `--offline` to use local fallback proposals or `--once` to run a single cycle.
