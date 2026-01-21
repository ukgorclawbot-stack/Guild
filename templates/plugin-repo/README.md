# Example AAS Plugin

This repo is a template for an out-of-process AAS plugin.

## Development

Create a virtual environment and install dependencies:

```
python -m venv .venv
.venv/bin/python -m pip install -U pip
.venv/bin/python -m pip install aas-plugin-sdk
# If developing inside the AAS monorepo, you can install the local SDK instead:
# .venv/bin/python -m pip install -e ../sdk
.venv/bin/python -m pip install -e .
```

## Build

```
python -m pip install -U build
python -m build
```

The release workflow builds wheels on tag and uploads artifacts to GitHub Releases.
