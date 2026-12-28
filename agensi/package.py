"""Rebuild the skill archive from a fixed allowlist with stable timestamps."""
from pathlib import Path
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

folder = Path(__file__).resolve().parent
with ZipFile(folder / "blood-route-skill-v0.2.0.zip", "w") as archive:
    for path in ("SKILL.md", "scripts/route_verify.py", "LICENSE-MIT", "LICENSE-APACHE"):
        entry = ZipInfo("blood-route-check/" + path, date_time=(2026, 12, 28, 0, 0, 0))
        entry.create_system = 3
        entry.external_attr = 0o100644 << 16
        source = folder.parent / path if path.startswith("LICENSE-") else folder / entry.filename
        archive.writestr(entry, source.read_bytes(), compress_type=ZIP_DEFLATED)
