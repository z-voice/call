# z-voice/call: rules for agents

These rules apply to OpenCode and to every OpenCode subagent working in this repository.
The global rules in `~/.config/opencode/AGENTS.md` still apply.

## Strict typing and validation (mandatory)

- All Python code must pass `pyright` in strict mode with zero errors or warnings.
- Use explicit type annotations on all function parameters, return types, variables, and class attributes.
- Never use `Any`, `cast()`, or `# type: ignore` unless strictly unavoidable and documented with a clear comment.
- Use Pydantic `BaseModel` (with `ConfigDict(strict=True)` where appropriate) for all external data boundaries, JSON payloads, API schemas, and configuration parsing.
- Before finishing any coding task, run `pyright` in the terminal and fix all reported type errors.

Run it with: `uv run pyright` (configuration: `pyrightconfig.json`, strict mode).

## Project facts

- The design is in `docs/design.md`; test results are in `docs/test-log.md`. Read both before changing behaviour.
- Satellites use SIP port 5062, never 5060 (the Echo kernel's SIP helper drops call invites on 5060).
- The Linphone link uses TLS with SRTP. The inbound family check matches the caller's full address, domain included.
- Never print, copy or commit secrets. Test credentials live outside the repository in `~/.config/z-voice/`.
