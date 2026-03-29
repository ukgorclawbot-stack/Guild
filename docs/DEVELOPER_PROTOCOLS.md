# Developer Protocols

This document outlines the standard operating procedures and release protocols for the Aaroneous Automation Suite (AAS).

## 1. Branching Strategy
- **`main`**: The stable branch. All commits here should pass CI.
- **Feature Branches**: Branch off `main` for new features or bug fixes. Use descriptive names (e.g., `feat/agent-gateway`, `fix/nats-startup`).
- **Pull Requests**: Required for merging into `main`. Ensure all linting, type-checking, and tests pass before requesting review.

## 2. CI/CD & Automated Testing
Our GitHub Actions pipelines automatically enforce standards:
- **Linting & Types**: We enforce strict static typing and clean code standards.
- **Contract Verification**: Component-to-component schemas are enforced via JSON Schema and validated in CI.
- **Smoke Tests**: Before any release, the system spins up local agents to verify core initialization logic.

## 3. Release Protocol (Cross-Platform)
AAS is distributed as a set of compiled runtimes for both Windows and Linux, bundling necessary dependencies (such as the NATS messaging bus) to provide a zero-friction installation experience.

### How to trigger a release:
Releases are handled entirely via GitHub Actions (`.github/workflows/release-runtime-package.yml`).

**Option A: Tag-based release (Recommended)**
1. Ensure the code is stable on `main`.
2. Tag the commit with the new version (e.g., `v1.2.0`).
3. Push the tag to GitHub: `git push origin v1.2.0`.
4. The CI will automatically build Windows (ZIP + Installer) and Linux (.tar.gz) artifacts and attach them to a new GitHub Release.

**Option B: Manual Dispatch**
1. Navigate to the **Actions** tab in GitHub.
2. Select the **Runtime Release Package** workflow.
3. Click **Run workflow**, specify the version (e.g. `1.2.0`), channel (`stable`), and check "Publish GitHub release".

### Artifacts Delivered:
- `AASHubRuntime-<version>-windows-x64.zip`
- `AASHubSetup-<version>-windows-x64.exe`
- `AASHubRuntime-<version>-linux-x64.tar.gz`
- Cryptographic manifests & signatures for self-updating components.

## 4. Code Standards
- Adhere strictly to the existing file structures.
- Don't push `.venv` or local configuration overrides (`.env`).
- Always create comprehensive docstrings for new Core modules.
