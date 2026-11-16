"""Wrappers around the external ABC toolchain.

- abc2xml: two vendored versions (238 = our export/eval path, 245 = NotaGen/Legato path), loaded in-process
  under distinct module names. Messages printed by abc2xml (syntax warnings) are captured and returned.
- abcm2ps: subprocess; error/warning lines are returned with the same filtering convention as fapvar
  (layout-only hints such as overfull/underfull are dropped).

Neither tool is thread-safe in-process; parallelise with processes, not threads.
"""
from __future__ import annotations

import contextlib
import importlib.util
import io
import os
import re
import subprocess
import tempfile
from dataclasses import dataclass, field
from functools import lru_cache

from omr_agent.config import paths

# abc2xml informational notes that are not errors (layout-only header fields)
_ABC2XML_BENIGN = re.compile(r"skipped header: \(field X|skipped I-field: linebreak|skipped I-field: tuplets")
# abcm2ps layout-only hints (not errors in the music)
_M2PS_LAYOUT = re.compile(r"multi-staves|overfull|underfull|Line too much shrunk|Extra symbol may be misplaced")


@dataclass
class ToolResult:
    ok: bool                     # tool produced output without exception
    output: str | None           # MusicXML text (abc2xml) or None
    messages: list[str] = field(default_factory=list)


@lru_cache(maxsize=None)
def _abc2xml_module(version: str):
    path = paths()["abc2xml"][version]
    spec = importlib.util.spec_from_file_location(f"abc2xml_{version}", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def abc2xml(text: str, version: str = "v238") -> ToolResult:
    mod = _abc2xml_module(version)
    buf = io.StringIO()
    exc = None
    xml = None
    with contextlib.redirect_stderr(buf), contextlib.redirect_stdout(buf):
        try:
            xml = mod.fixDoctype(mod.mxm.parse(text, False, False, False))
        except Exception as e:  # noqa: BLE001 - any failure of the tool is a verdict, not a crash
            exc = repr(e)
    msgs = buf.getvalue().splitlines()
    if hasattr(mod, "getInfo"):
        msgs += mod.getInfo().splitlines()
    msgs = [m.strip() for m in msgs if m.strip() and not _ABC2XML_BENIGN.search(m)]
    if exc:
        msgs.append("exception " + exc)
    if isinstance(xml, bytes):
        xml = xml.decode("utf-8", errors="replace")
    return ToolResult(ok=exc is None and bool(xml), output=xml, messages=msgs)


@lru_cache(maxsize=1)
def _xml2abc_module():
    spec = importlib.util.spec_from_file_location("omr_xml2abc", paths()["xml2abc"])
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def xml2abc(xml: str) -> ToolResult:
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
        abc, messages = _xml2abc_module().vertaal(xml, d=8, c=6, x=1, p="")
    lines = [s for s in (messages + buf.getvalue()).splitlines() if s.strip()]
    return ToolResult(ok=bool(abc), output=abc, messages=lines)


def abcm2ps(text: str, scale: str | None = None, svg_out: str | None = None) -> ToolResult:
    """Render with abcm2ps. Returns error/warning lines (layout-only hints removed).
    If svg_out is given, writes SVG pages with that stem (abcm2ps -g)."""
    exe = paths()["abcm2ps"]
    with tempfile.TemporaryDirectory() as td:
        src = os.path.join(td, "in.abc")
        with open(src, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
        out = svg_out or os.path.join(td, "out.svg")
        cmd = [exe, "-k", "32768", "-g"] + (["-s", scale] if scale else []) + ["-O", out, src]
        p = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", cwd=td)
    lines = []
    for ln in (p.stdout + p.stderr).splitlines():
        if ("rror" in ln or "arning" in ln) and not _M2PS_LAYOUT.search(ln):
            lines.append(re.sub(r"^[^:]*:\d+:\d+:\s*", "", ln).strip())
    return ToolResult(ok=p.returncode == 0, output=None, messages=lines)
