"""Failure boundaries that must hold on a clean source checkout."""
import os
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

from omr_agent.abc import tools
from omr_agent.data import pdmx_native_renderer as renderer


def test_abcm2ps_timeout_is_explicit_failure(monkeypatch):
    def hang(command, **kwargs):
        assert kwargs["timeout"] == 2
        raise subprocess.TimeoutExpired(command, 2)
    monkeypatch.setattr(tools, "paths", lambda: {"abcm2ps": "fake"})
    monkeypatch.setattr(tools.subprocess, "run", hang)
    result = tools.abcm2ps("K:C\nC|", timeout_seconds=2)
    assert result.ok is False
    assert "timeout" in result.messages[0]


@pytest.mark.parametrize("value", [0, -1, float("nan"), float("inf"), -float("inf"), True, "2", None])
def test_abcm2ps_rejects_invalid_timeout_before_configuration(value, monkeypatch):
    def unexpected_configuration():
        raise AssertionError("invalid timeout reached configuration")
    monkeypatch.setattr(tools, "paths", unexpected_configuration)
    with pytest.raises(ValueError, match="finite positive"):
        tools.abcm2ps("K:C\nC|", timeout_seconds=value)


def test_explicit_runtime_path_is_portable(tmp_path, monkeypatch):
    source = tmp_path / "input.abc"
    source.write_text("K:C\nC|", encoding="utf8")
    engine = tmp_path / "engine"
    engine.write_bytes(b"fixture")
    runtime = tmp_path / "runtime"
    runtime.mkdir()
    seen = {}
    def run(args, **kwargs):
        seen.update(kwargs)
        return SimpleNamespace(stdout="", stderr="", returncode=0)
    monkeypatch.setattr(renderer.subprocess, "run", run)
    renderer.render_development(source, tmp_path / "out", engine=engine, runtime_bin=runtime)
    assert seen["env"]["PATH"].split(os.pathsep)[0] == str(runtime.resolve())
    assert seen["timeout"] == 90


def test_roundtrip_rejection_survives_python_optimization():
    code = """
from types import SimpleNamespace
from omr_agent.data import pdmx_layout_variant as module
module.parse_abc = lambda _: SimpleNamespace(voices=[SimpleNamespace(voice_id='1', measures=['C'])])
module.norm_measure = lambda text: text
try:
    module.verify_precompletion_roundtrip('unused', {'pages': []})
except ValueError as error:
    if str(error) != 'precompletion_music_roundtrip_failed':
        raise
else:
    raise RuntimeError('music validation disappeared under -O')
"""
    root = Path(__file__).resolve().parents[1]
    env = dict(os.environ, PYTHONPATH=str(root / "src") + os.pathsep + str(root))
    result = subprocess.run([sys.executable, "-O", "-c", code], cwd=root, env=env,
                            capture_output=True, text=True, timeout=30)
    assert result.returncode == 0, result.stderr


def test_layout_variant_injects_rasterizer_without_source_copy(monkeypatch):
    from omr_agent.data import pdmx_layout_variant as module
    seen = {}
    monkeypatch.setattr(module, "svg_dimensions", lambda *a, **kw: (100, 100))
    monkeypatch.setattr(module, "parse_abc", lambda _: SimpleNamespace(measure_count=1))
    monkeypatch.setattr(module, "_source_systems", lambda _: [1])
    def check(*args, **kwargs):
        seen.update(kwargs)
        return {"hard": {"single_page": True}}
    monkeypatch.setattr(module.qa, "check_page", check)
    result = module.check_svg("unused.svg", paper_mm=(100, 100), engine="abcm2ps",
                              abc_text="unused", planned=[1], actual=[1])
    assert result["ok"] is True
    assert seen["rasterizer"] is module.expanded_raster


@pytest.mark.parametrize("paper", [(float("nan"), 100), (100, float("inf")),
                                    (0, 100), (-1, 100), (100,), None, "12"])
def test_invalid_declared_paper_rejected_before_read(tmp_path, paper):
    from omr_agent.data.pdmx_layout_variant import svg_dimensions
    with pytest.raises(ValueError, match="invalid_declared_paper"):
        svg_dimensions(tmp_path / "does_not_exist.svg", paper_mm=paper, engine="abcm2ps")


@pytest.mark.parametrize("width", ["0", "9" * 400])
def test_nonpositive_or_overflow_svg_canvas_rejected(tmp_path, width):
    from omr_agent.data.pdmx_layout_variant import svg_dimensions
    svg = tmp_path / "canvas.svg"
    svg.write_text('<svg width="' + width + 'px" height="100px"></svg>', encoding="utf8")
    with pytest.raises(ValueError, match="invalid_svg_dimensions"):
        svg_dimensions(svg, paper_mm=(100, 100), engine="abcm2ps")
