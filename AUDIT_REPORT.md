# Critical Audit Report for VideoFactory SPEC.md

## Overview
This audit identifies weaknesses, contradictions, missing edge cases, security issues, scalability problems, and implementation gaps in the VideoFactory SPEC.md. The report is structured into **CRITICAL**, **MAJOR**, **MINOR**, and **POSITIVE** sections.

---

## CRITICAL (Must Fix Before Implementation)

### 1. **OAuth Token Storage in `config.toml`**
- **Issue**: The spec allows storing OAuth tokens in `config.toml` (Section 2.1), which is a security risk. Tokens in `config.toml` could accidentally be committed to version control, even if `.env` is gitignored.
- **Recommendation**: Remove the option to store tokens in `config.toml`. Only allow `.env` or environment variables. Update the spec to explicitly forbid storing tokens in `config.toml`.

### 2. **Lack of Atomic Writes for JSON Files**
- **Issue**: The `storage.py` section (Section 4.1) does not specify atomic writes for `topics.json` and `published.json`. Concurrent writes or crashes during writes could corrupt these files.
- **Recommendation**: Implement atomic writes using temporary files and `os.replace()` (or similar). Update the spec to explicitly require atomic writes for all JSON files.

### 3. **No Rate Limiting for YouTube API Calls**
- **Issue**: The `promo_agent.py` section (Section 4.3) does not mention rate limiting for YouTube API calls. The YouTube Data API has strict quota limits (10,000 units/day), and exceeding this could halt the entire pipeline.
- **Recommendation**: Add rate limiting logic to `promo_agent.py` and `youtube_uploader.py`. Use exponential backoff for retries and track quota usage. Document this in the spec.

### 4. **Missing Error Handling for API Failures**
- **Issue**: The `orchestrator.py` section (Section 4.5) does not detail error handling for API failures (e.g., 429, 500, 401). The spec should explicitly define how to handle these cases.
- **Recommendation**: Add detailed error handling for API failures, including:
  - Retry logic for 429 (rate limiting) and 500 (server errors).
  - Token refresh logic for 401 (unauthorized).
  - Permanent failure for 403 (forbidden) or 404 (not found).

### 5. **No Idempotency for Orchestrator Operations**
- **Issue**: The `orchestrator.py` section does not address idempotency. If the orchestrator crashes mid-operation (e.g., during upload), restarting it could lead to duplicate uploads or inconsistent states.
- **Recommendation**: Implement idempotency keys for all operations (e.g., uploads, topic updates). Use a `last_operation_id` field in `topics.json` to track the last successful operation.

---

## MAJOR (Should Fix, Will Cause Problems)

### 6. **Incomplete Data Model for `published.json`**
- **Issue**: The `published.json` schema (Section 3.2) lacks fields for tracking upload failures or partial uploads (e.g., YouTube succeeded but TikTok failed).
- **Recommendation**: Extend the schema to include:
  - `upload_status` per platform (e.g., `"youtube": "success"`, `"tiktok": "failed"`).
  - `error_message` for failed uploads.
  - `retry_count` for retries.

### 7. **No Concurrency Control for Topic Manager**
- **Issue**: The `topic_manager.py` section (Section 4.2) does not mention concurrency control. Multiple instances of the orchestrator could modify `topics.json` simultaneously, leading to race conditions.
- **Recommendation**: Implement file locking (e.g., `fcntl.flock`) for `topics.json` and `published.json`. Document this in the spec.

### 8. **Hardcoded YouTube Category ID**
- **Issue**: The `config.toml` snippet (Section 2.1) hardcodes `default_category = "22"` (People & Blogs). This violates the spec's own rule in Section 12 (Hardcoded Values to Avoid).
- **Recommendation**: Replace the hardcoded value with a configurable field (e.g., `default_category = ""`) and require users to set it explicitly.

### 9. **No Validation for User Input in WebUI**
- **Issue**: The WebUI section (Section 6) does not mention input validation for user-provided data (e.g., topic titles, subtopic counts). This could lead to injection attacks or malformed data.
- **Recommendation**: Add input validation for all user inputs in the WebUI. Sanitize topic titles and enforce limits (e.g., max title length).

### 10. **Missing API Endpoint for Retrying Failed Topics**
- **Issue**: The API endpoints section (Section 5) lacks an endpoint to retry failed topics. Users must manually delete and recreate failed topics.
- **Recommendation**: Add a `POST /v1/factory/topics/{topic_id}/retry` endpoint to reset a failed topic to `pending` status.

---

## MINOR (Nice to Have)

### 11. **No Logging for Promo Agent Decisions**
- **Issue**: The `promo_agent.py` section does not specify logging for topic scoring decisions. This makes it difficult to debug why a topic was rejected.
- **Recommendation**: Log the scoring criteria and weights used for each topic decision in the daily log file.

### 12. **No Support for Custom Thumbnails**
- **Issue**: The `youtube_uploader.py` section mentions `thumbnail_path` as an optional parameter, but the spec does not detail how thumbnails are generated or stored.
- **Recommendation**: Add a section on thumbnail generation (e.g., using Storybeam's existing thumbnail logic) and storage.

### 13. **No Documentation for `.env` File Format**
- **Issue**: The `.env` file format (Section 2.1) is not documented in a `.env.example` file. Users may struggle to set it up correctly.
- **Recommendation**: Add a `.env.example` file to the repository with placeholder values and clear instructions.

### 14. **No Backup Strategy for JSON Files**
- **Issue**: The spec does not mention backups for `topics.json` and `published.json`. Corruption or accidental deletion could lose all data.
- **Recommendation**: Add a backup strategy (e.g., periodic backups to `storage/factory/backups/`).

### 15. **No Health Check Endpoint for Orchestrator**
- **Issue**: The API endpoints section lacks a health check endpoint for the orchestrator (e.g., `/v1/factory/health`).
- **Recommendation**: Add a `GET /v1/factory/health` endpoint to check orchestrator status and dependencies (e.g., YouTube API connectivity).

---

## POSITIVE (Well Done)

### 16. **Clear Separation of Concerns**
- The spec cleanly separates components (e.g., `topic_manager`, `orchestrator`, `promo_agent`) and defines their responsibilities well.

### 17. **Configuration Externalization**
- The spec avoids hardcoding by externalizing all settings to `config.toml` and `.env`. This follows the principle of configuration as code.

### 18. **Comprehensive Data Models**
- The data models for `topics.json` and `published.json` are well-defined and cover most use cases.

### 19. **OAuth Flow Documentation**
- The OAuth flow (Section 4.4) is clearly documented, including token refresh logic.

### 20. **Test Scenarios**
- The spec includes a section on test scenarios (Section 13), which is helpful for validation.

---

## Summary
The VideoFactory SPEC.md is well-structured and covers most aspects of the system. However, it has critical gaps in security (OAuth token storage), concurrency control, error handling, and idempotency. Addressing these issues is essential before implementation. The MAJOR and MINOR issues are also important for robustness and usability.

**Recommendation**: Prioritize fixing CRITICAL issues first, then address MAJOR issues before implementation. MINOR issues can be addressed during development or in future iterations.
