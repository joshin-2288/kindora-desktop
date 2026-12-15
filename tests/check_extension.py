"""The optional browser buddy has to load everywhere and ask for very little.

Run this after touching `extension/`. It checks the manifest, the permission
list, the generated icons, the privacy promises in the source, and that both
scripts still parse. It does not open a browser.
"""
from __future__ import annotations

import json
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from kindora import buddy  # noqa: E402

EXT = ROOT / "extension"
JSC = Path("/System/Library/Frameworks/JavaScriptCore.framework/Versions/A/Helpers/jsc")
FAILS: list[str] = []


def fail(message: str) -> None:
    FAILS.append(message)
    print("FAIL: " + message)


def check_files() -> None:
    expected = {
        "manifest.json",
        "content.js",
        "popup.html",
        "popup.js",
        "make_icons.py",
        "icons/icon-16.png",
        "icons/icon-32.png",
        "icons/icon-48.png",
        "icons/icon-128.png",
    }
    found = {p.relative_to(EXT).as_posix() for p in EXT.rglob("*") if p.is_file()}
    missing = expected - found
    extra = found - expected
    if missing:
        fail(f"missing from extension/: {sorted(missing)}")
    if extra:
        fail(f"unexpected file in extension/: {sorted(extra)}")
    junk = [p.name for p in EXT.rglob("*") if p.name in (".DS_Store", "Thumbs.db", "__MACOSX")]
    if junk:
        fail(f"Finder clutter in the package: {sorted(junk)}")
    print(f"extension files: {len(found)}")


def check_manifest() -> dict:
    manifest = json.loads((EXT / "manifest.json").read_text(encoding="utf-8"))
    allowed = {
        "manifest_version", "name", "version", "description", "permissions",
        "icons", "action", "content_scripts", "browser_specific_settings",
        "minimum_chrome_version",
    }
    unknown = set(manifest) - allowed
    if unknown:
        fail(f"unexpected manifest keys: {sorted(unknown)}")
    if manifest.get("manifest_version") != 3:
        fail("manifest is not version 3")
    if not str(manifest.get("version", "")).startswith("1."):
        fail("version does not look like a release")
    if manifest.get("permissions") != ["storage", "activeTab"]:
        fail(f"permissions changed: {manifest.get('permissions')!r}")
    if "host_permissions" in manifest:
        fail("the extension asks for host permissions it does not need")
    gecko = manifest.get("browser_specific_settings", {}).get("gecko", {})
    if gecko.get("id") != "buddy@kindora.local":
        fail("Firefox needs a stable add-on id")
    scripts = manifest.get("content_scripts") or []
    if len(scripts) != 1:
        fail("expected exactly one content script entry")
    else:
        entry = scripts[0]
        if entry.get("js") != ["content.js"]:
            fail("the content script was renamed or split")
        matches = entry.get("matches") or []
        if not any(m.startswith("http://") for m in matches) or not any(
            m.startswith("https://") for m in matches
        ):
            fail(f"the buddy does not match ordinary pages: {matches}")
    print("manifest ok: MV3, storage + activeTab, firefox id")
    return manifest


def check_icons(manifest: dict) -> None:
    for key, name in (manifest.get("icons") or {}).items():
        path = EXT / name
        if not path.exists():
            fail(f"icon {name} referenced but missing")
            continue
        data = path.read_bytes()
        if data[:8] != b"\x89PNG\r\n\x1a\n":
            fail(f"{name} is not a PNG")
            continue
        width, height = struct.unpack(">II", data[16:24])
        if (width, height) != (int(key), int(key)):
            fail(f"{name} is {width}x{height}, expected {key}")
    print("icons ok")


def check_privacy() -> None:
    source = (EXT / "content.js").read_text(encoding="utf-8")
    for forbidden in ("fetch(", "XMLHttpRequest", "eval(", "new Function", "WebSocket"):
        if forbidden in source:
            fail(f"content.js uses {forbidden}; the buddy must stay local")
    # The artwork test is the same one the unit tests run: the page buddy and
    # the toolbar buddy are the same character, not two similar drawings.
    for path in (buddy.HANDLE, buddy.CASE, buddy.CORE, buddy.BELLY, *buddy.FEET):
        if path not in source:
            fail("the extension no longer draws the app's mascot")
    if 'class="buddy-eye' not in source:
        fail("the extension mascot lost its eyes")
    if "speechSynthesis" not in source or "SpeechSynthesisUtterance" not in source:
        fail("the buddy no longer speaks")
    if "data-kindora-buddy" not in source:
        fail("the page cannot tell that the extension buddy is present")
    for needed in ("renderChat", "REPLIES", "ACTIVITY", "QUESTS", "3600", "quest-later"):
        if needed not in source:
            fail(f"the extension lost part of its chat or quest: {needed}")
    print("privacy and behaviour ok")


def check_javascript() -> None:
    if not JSC.exists():
        print("JavaScriptCore not available; skipped the syntax check")
        return
    for name in ("content.js", "popup.js"):
        source = (EXT / name).read_text(encoding="utf-8")
        with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False) as handle:
            handle.write(source)
            path = handle.name
        runner = Path(path + ".run.js")
        runner.write_text(
            f"try{{ new Function(readFile({path!r})); print('ok'); }}"
            "catch(e){ print('ERR ' + e); }"
        )
        try:
            result = subprocess.run([str(JSC), str(runner)], capture_output=True, text=True, timeout=30)
        finally:
            Path(path).unlink(missing_ok=True)
            runner.unlink(missing_ok=True)
        if "ok" not in result.stdout:
            fail(f"{name} does not parse: {result.stdout}{result.stderr}")
    print("JavaScript parses: content.js, popup.js")


def main() -> int:
    if not EXT.is_dir():
        fail("extension/ is missing")
        return 1
    manifest = check_manifest()
    check_files()
    check_icons(manifest)
    check_privacy()
    check_javascript()
    if FAILS:
        print(f"\n{len(FAILS)} extension check(s) failed")
        return 1
    print("\nextension checks pass")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
