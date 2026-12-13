from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]


def test_build_context_is_allowlisted_and_excludes_credentials():
    dockerfile = (ROOT / "Dockerfile").read_text()
    ignore = (ROOT / ".dockerignore").read_text().splitlines()
    assert "COPY requirements.txt ." in dockerfile
    assert "COPY bot.py ./" in dockerfile
    assert "COPY src/ ./src/" in dockerfile
    assert "COPY cogs/ ./cogs/" in dockerfile
    patterns = [line for line in ignore if line and not line.startswith("#")]
    assert patterns == [
        "*",
        "!Dockerfile",
        "!requirements.txt",
        "!requirements-youtube.txt",
        "!bot.py",
        "!src/**/*.py",
        "!cogs/**/*.py",
    ]
    assert "configs.yml" not in dockerfile
    assert ".env" not in dockerfile


def test_ghcr_publish_is_manual_and_scoped():
    workflow = yaml.load((ROOT / ".github/workflows/publish.yml").read_text(), Loader=yaml.BaseLoader)
    assert set(workflow["on"]) == {"workflow_dispatch"}
    assert workflow["permissions"] == {"contents": "read", "packages": "write"}
    assert workflow["jobs"]["publish"]["steps"][-1]["with"]["push"] == "true"
    assert "ghcr.io/qdarkrex/kabarine" in str(workflow)
