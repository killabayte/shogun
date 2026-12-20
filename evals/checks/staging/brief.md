# Shinobi research

`readiness_probe` already controls the probe in each environment.

## Findings

- **Requirement** [T1] Production stays as it is. Limit the change to staging.
- **Alternative, full coverage** [T1, L1, L2] The setting `readiness_probe` turns the probe on. It is off in both environments, because `config/base.toml` sets it to false and neither environment overrides it. Check: compare the settings that `settings.py` prints for both environments.

## Evidence

- [T1] User message 1
- [L1] repo 1, settings.py lines 1–23
- [L2] repo 1, config/base.toml lines 1–3
