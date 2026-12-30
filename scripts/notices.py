"""Write THIRD_PARTY_NOTICES from the packages the app ships (runtime dependencies only)."""
import re
import sys
from importlib.metadata import PackageNotFoundError, distribution
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXTRAS = {"pdf", "docx", "pptx", "xlsx", "xls", "outlook"}


def walk(name, extras, seen):
    try:
        dist = distribution(name)
    except PackageNotFoundError:
        return
    name = dist.metadata["Name"].lower()
    if name in seen:  # "a-b" and "a.b" are one package, and packages may require each other
        return
    seen[name] = dist
    for req in dist.requires or []:
        spec, _, marker = req.partition(";")
        wanted = re.findall(r"extra == ['\"]([^'\"]+)", marker)
        if wanted and not set(wanted) & extras:
            continue
        match = re.match(r"\s*([A-Za-z0-9_.-]+)(?:\[([^\]]*)\])?", spec)
        child = match[1].lower().replace("_", "-")
        if child not in seen:
            walk(child, set((match[2] or "").split(",")), seen)


seen = {}
walk("markitdown", EXTRAS, seen)
walk("pywebview", set(), seen)
walk("markdown-it-py", set(), seen)
walk("pywhispercpp", set(), seen)
if sys.platform == "darwin":
    walk("pyobjc-framework-vision", set(), seen)
else:
    for name in re.findall(r"^(winrt-[\w.-]+)==", (ROOT / "requirements.txt").read_text(encoding="utf-8"), re.M):
        walk(name.lower().replace(".", "-"), set(), seen)

parts = ["Third-party software in NRVL MID\n"]
for name, dist in sorted(seen.items()):
    meta = dist.metadata
    license_name = meta.get("License-Expression") or "; ".join(
        c.split(" :: ")[-1] for c in meta.get_all("Classifier", []) if c.startswith("License")
    ) or (meta.get("License") or "see text").splitlines()[0]
    texts = [f.locate().read_text(encoding="utf-8", errors="replace") for f in dist.files or []
             if (re.search(r"(LICEN[CS]E|COPYING|NOTICE)", f.name, re.I) or "dist-info/licenses/" in str(f)) and f.suffix not in {".py", ".pyc"}]
    if not texts:  # texts for packages whose wheel ships none
        fallback = ROOT / "scripts" / "licenses" / ("winrt.txt" if name.startswith("winrt-") else f"{name}.txt")
        if not fallback.exists():
            sys.exit(f"No license text for {name}. Add scripts/licenses/{name}.txt")
        texts = [fallback.read_text(encoding="utf-8")]
    print(f"{name:40} {dist.version:12} {license_name[:60]}")
    parts.append(f"\n{'=' * 70}\n{name} {dist.version}\nLicense: {license_name}\n\n" + "\n".join(texts))

parts.append(f"\n{'=' * 70}\n" + (ROOT / "scripts" / "licenses" / "whisper.cpp.txt").read_text(encoding="utf-8"))
base = Path(sys.base_prefix)  # Windows keeps LICENSE.txt at the top, Unix under lib/
python_license = base / "LICENSE.txt"
if not python_license.exists():
    python_license = base / "lib" / f"python{sys.version_info[0]}.{sys.version_info[1]}" / "LICENSE.txt"
parts.append(f"\n{'=' * 70}\nPython {sys.version.split()[0]}\n\n" + python_license.read_text(encoding="utf-8"))
if sys.platform == "win32":  # pywebview bundles Microsoft's WebView2 DLLs without their license
    parts.append(f"\n{'=' * 70}\n" + (ROOT / "scripts" / "licenses" / "webview2.txt").read_text(encoding="utf-8"))
(ROOT / "nrvl_mid" / "THIRD_PARTY_NOTICES.txt").write_text("".join(parts), encoding="utf-8")
