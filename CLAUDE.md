# z-voice/call

Call family phones from Home Assistant voice satellites. Design: `docs/design.md`. Test results: `docs/test-log.md`.

## Strict typing and validation (mandatory)

- All Python code must pass `pyright` in strict mode with zero errors or warnings.
- Use explicit type annotations on all function parameters, return types, variables, and class attributes.
- Never use `Any`, `cast()`, or `# type: ignore` unless strictly unavoidable and documented with a clear comment.
- Use Pydantic `BaseModel` (with `ConfigDict(strict=True)` where appropriate) for all external data boundaries, JSON payloads, API schemas, and configuration parsing.
- Before finishing any coding task, run `pyright` in the terminal and fix all reported type errors.

Run it with: `uv run pyright` (configuration: `pyrightconfig.json`, strict mode).

When delegating any task to OpenCode or its subagents, include these rules in the task. The project's `AGENTS.md` carries them too, and `opencode.json` loads it.

## Project facts

- Satellites use SIP port 5062, never 5060 (the Echo kernel's SIP helper drops call invites on 5060).
- The Linphone link uses TLS with SRTP. The inbound family check matches the caller's full address, domain included.
- Never print, copy or commit secrets. Test credentials live outside the repository in `~/.config/z-voice/`.
