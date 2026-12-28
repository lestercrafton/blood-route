"""Compile but never run probes for two forbidden core capabilities."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
os.environ.update(BLOOD_TOOLCHAIN_AUTO="0", BLOOD_OFFLINE="1")
with tempfile.TemporaryDirectory() as tmp:
    d = Path(tmp)
    shutil.copytree(ROOT/"core",d/"core")
    (d/"workspace.blood").write_text((ROOT/"workspace.blood").read_text().replace(', "cli"', ''))
    manifest = d/"core/package.blood"
    manifest.write_text(manifest.read_text().replace("caps: []", 'entry: "core.main"\n    caps: []'))
    for name, body in [
        ("control", 'pub fn main() -> u8 { 0u8 }'),
        ("stdio", 'pub fn main() -> u8 needs { std.sys.Stdio } { std.sys.Stdio.eprintln("probe"); 0u8 }'),
        ("fs", 'pub fn main() -> u8 needs { std.sys.Fs } { let _ = std.sys.Fs.read_text("unused") ?? ""; 0u8 }'),
    ]:
        (d/"core/src/probe.blood").write_text("namespace core\n"+body+"\n")
        result = subprocess.run(["blood","--json","check"],cwd=d,capture_output=True)
        if result.returncode not in (0,1):
            raise SystemExit(result.stderr)
        info = json.loads(result.stdout)
        codes = {"service_wiring"} if "rejected service_wiring:" in str(info["diagnostics"]) else set()
        if (name == "control" and not info["ok"]) or (name != "control" and
            (info["ok"] or "service_wiring" not in codes)):
            raise SystemExit(result.stdout[:900])
        print(name, "ok" if info["ok"] else "rejected:", *codes)
