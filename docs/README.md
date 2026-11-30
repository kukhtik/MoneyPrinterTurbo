# Storybeam documentation

| Document | Contents |
|---|---|
| [Architecture](ARCHITECTURE.md) | Components, request flow, storage layout, security boundaries, limits |
| [API](API.md) | Auth, endpoint table, `VideoParams`, task lifecycle, curl examples |
| [Configuration](CONFIGURATION.md) | `config.toml` reference: access, pipeline, providers, publishing, proxy |
| [Operations](OPERATIONS.md) | Install, build, run, logs, tests, Docker, troubleshooting |
| [Verification](VERIFICATION.md) | Live audit: API, UI, auth, zero-cost end-to-end render |
| [GPU Docker](GPU_DOCKER_DEPLOYMENT.md) | GPU acceleration and Docker deployment |
| [Web UI plan](PHASE3_WEBUI_PLAN.md) | React rewrite decisions and milestones |

## Analysis archive

| Document | Contents |
|---|---|
| [Dead code inventory](analysis/DEAD_CODE_INVENTORY.md) | REST surface and unused/legacy code |
| [Security audit](analysis/SECURITY_AUDIT.md) | Static code-level security review |
| [Shorts vs long economics](analysis/ECONOMICS_SHORTS_VS_LONG.md) | Cloud API cost model |

## Root-level historical documents

- [`../SPEC.md`](../SPEC.md) — VideoFactory design specification (roadmap, not all implemented).
- [`../AUDIT_REPORT.md`](../AUDIT_REPORT.md) — audit of that specification.
- [`../BASELINE.md`](../BASELINE.md) — environment baseline captured during migration.

## Conventions

- Secrets live only in `config.toml` or environment variables; never in docs.
- Commands assume the repository root and `.venv/`.
- “Free path” means Pexels/Pixabay + Edge TTS + ffmpeg, with `video_script` and
  `video_terms` supplied by the caller.
