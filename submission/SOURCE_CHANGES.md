# Delivery version relative to the original campaign

The selected model weights are unchanged. The task, observation/action order, reward, training method and normal inference behavior used by the campaign are retained. The original source and its manifest are in `evidence/training_source/` and `evidence/source-sha256.json`.

Changes made while preparing delivery:

- `ros_bridge.py`: give stale observations a distinct `DroneTransportError` type; verify that the core reset ends physically airborne as well as in state 1. No extra wait or command was added after the official core sequence.
- `test.py`: retry only explicit transport errors/reset timeouts at episode level, preserving the same goal and keeping partial attempt logs. Normal policy failures are scored and never retried. Added unique/in-range index validation. Greedy model selection and command computation are unchanged.
- `test_core.py`: added a regression proving that transport interruption is retried while a subsequent real out-of-bounds failure remains a failure.
- `train.py`: default `CUBLAS_WORKSPACE_CONFIG=:4096:8` before importing Torch. The original campaign supplied this exact setting externally; this makes direct CLI GPU training work without that supervisor.
- `part1/fly_straight.py`: added a runnable CLI wrapper around the existing, unchanged classical law.
- Added portable launch/preflight/audit/plot tools, documentation, evidence, report and pinned Iron evaluation dependencies. Original training versions are separately recorded.

The original Humble 99% metric comes from the frozen campaign version. The additional Iron result uses the delivery version and is reported separately with its own seed and environment.

The original snapshot manifest also lists four generated Python 3.14 `__pycache__` binaries. Those are intentionally excluded from delivery; the audit verifies all 13 source/configuration files against the unchanged original manifest and explicitly counts the four omitted caches.

## Chinese reading notes added on 2026/11/23

Added Chinese comments to the ten main Part 1/Part 2 Python files and expanded `READING_GUIDE.md` with submission requirements, completed experiments, the episode flow and a code map. The Python abstract syntax trees before and after the comment edits are identical. Model weights, experiment records and the historical training source snapshot are unchanged. The manifest, packaging audit and ZIP are regenerated for this annotated delivery.

## Report wording revised on 2026/11/23

Rewrote the report in plainer Chinese, replaced displayed Double DQN/reward equations with prose and a reward table, and kept launch/evaluation commands in README rather than in the PDF. Retained the required method settings, evaluation protocol, measurements, failure analysis, appendices, references and AI acknowledgement. The report remains eight A4 pages; code, model weights and raw experiment data are unchanged by this report revision.

Removed running headers and the header rule; the footer now shows only the current page number.

Explicitly set body text, author information, captions, tables and reference entries to regular weight; bold is reserved for the title and the two heading levels.

## Consolidated report revision on 2026/11/23

Changed the report title to `Task A — Precision Hover under Disturbance`, used Microsoft JhengHei for Chinese and Arial for English, and changed main headings to Chinese numerals. Reworked the literature review and discussion into direct descriptions of the methods and measured results, with experiment scope stated in the relevant method rather than repeated cautionary sentences. Kept both required appendices and the user's specified concise AI acknowledgement. Updated the README font instructions to match the TeX source. Code, model weights and raw data remain unchanged.
