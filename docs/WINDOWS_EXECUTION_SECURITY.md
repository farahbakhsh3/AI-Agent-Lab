# Stage 8-B: Windows-native execution security plan

## Current state

Arbitrary code execution is disabled. The application does not use eval, exec, subprocess, PowerShell, CMD, or another process launcher for generated code. Docker and WSL2 are not required.

The API exposes /api/v1/execution/capabilities so clients can discover that execution is unavailable. This is a fail-closed foundation, not a sandbox implementation.

## Required security boundary before enabling execution

The future Windows backend must not run generated code as the interactive user. It must establish and test all of the following:

1. A dedicated, non-administrative execution identity with no access to the user's profile, browser data, SSH keys, application secrets, or unrelated directories.
2. A Windows AppContainer or equivalently strong restricted-token boundary. ACLs must grant access only to a per-run temporary directory and explicitly required runtime files.
3. Network access denied by default. Any later network capability must be a separately approved capability.
4. A Windows Job Object configured before untrusted code starts, with kill-on-job-close, process-count, memory, CPU-time, and active-process limits.
5. No inherited handles, credentials, environment secrets, or writable application/database paths.
6. A disposable per-run working directory, cleaned after success, failure, timeout, or application shutdown.
7. A parent watchdog and deterministic termination of the complete process tree.
8. Adversarial tests for path traversal, user-profile reads, environment secrets, child processes, network access, resource exhaustion, and persistence outside the run directory.

## Implementation gates

- Gate A: implement the native Windows process launcher and isolation setup.
- Gate B: verify token/AppContainer identity and ACLs from inside the child.
- Gate C: verify Job Object limits and reliable process-tree termination.
- Gate D: run adversarial tests on supported Windows versions.
- Gate E: only then enable the execution capability flag.

A timeout or memory limit without the isolation boundary above is not a security sandbox. If AppContainer/restricted-token isolation cannot be reliably established, keep execution disabled rather than falling back to the user's account.
