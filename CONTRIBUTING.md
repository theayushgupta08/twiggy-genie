# Contributing

Start with the local Docker Compose stack in the [README](README.md). Use a dedicated test database. Never run the test suite against a shared or hosted database.

1. Add a regression test close to the changed code. When an intent fails, check the actual menu price, diet, availability and ETA before changing the expected outcome.
2. For a new MCP tool, define typed inputs and outputs in the registry, reuse the authenticated commerce operation and exercise it in scripts/check_mcp.py. Check ownership using two independent profiles.
3. For new order journeys edit checks/make_journeys.py and regenerate the JSON. See the [conversation checks](checks/README.md). Never publish real conversation logs.
4. Run the checks in [.github/workflows/ci.yml](.github/workflows/ci.yml). Include the failing case, fix, test evidence and any deployment settings in the pull request. Review the preview at phone and desktop widths before merging.

The browser test uses installed Chrome or Chromium. Against a running local stack use `uv run --no-project --with playwright==1.56.0 python scripts/browser.py`. It creates temporary identities and stops at a cart preview.
