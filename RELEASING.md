# Releasing

Releases are published to PyPI by `.github/workflows/publish.yml` when a GitHub
Release is published. It uses PyPI trusted publishing, so no token is stored.

## One-time setup (free)

1. Create an account at https://pypi.org and enable 2FA.
2. Go to https://pypi.org/manage/account/publishing/ and add a **pending publisher**:
   - PyPI project name: `nba-mcp-server`
   - Owner: `SergioCastro02`
   - Repository: `nba-mcp-server`
   - Workflow: `publish.yml`
   - Environment: `pypi`
3. In the GitHub repo: Settings → Environments → New environment → `pypi`.

## Each release

1. Bump `version` in `pyproject.toml` and `src/nba_mcp/__init__.py`.
2. Move the entries under "Unreleased" in `CHANGELOG.md` to the new version.
3. Merge to `main`.
4. Create a GitHub Release with tag `vX.Y.Z` — the workflow tests, builds, runs
   `twine check`, and publishes.

## Check a build locally

```bash
pip install build twine
python -m build
twine check dist/*
```
