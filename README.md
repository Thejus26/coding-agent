# 06. Coding agent

**Level:** Intermediate

## Goal
An agent that writes code, runs tests in a sandbox (Docker), reads the errors, and fixes them.

## You'll learn
Iterative self-correction with a concrete, measurable feedback loop.

## Notes: what failed / what I learned
- Known limit: a typo in the `LLM_BASE_URL` host is not detected by config validation, so the API key would be sent to that host.
- Old run workspaces pile up under `data/` and are cleared by hand.

