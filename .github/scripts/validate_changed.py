"""Validate changed source/artifact structure without deploying or using credentials."""
import ast
import json
import os
from pathlib import Path
import subprocess
import sys
import xml.etree.ElementTree as ET
import zipfile

base = os.environ.get("BASE_SHA", "")
if base and set(base) != {"0"}:
    names = subprocess.check_output(["git", "diff", "--name-only", "--diff-filter=ACMR", "-z", base, "HEAD"]).decode().split("\0")
else:
    names = subprocess.check_output(["git", "ls-files", "-z"]).decode().split("\0")
errors = []
checked = 0
for name in names:
    path = Path(name)
    if not name or not path.is_file() or path.is_symlink():
        continue
    try:
        suffix = path.suffix.lower()
        if suffix == ".json":
            json.loads(path.read_text())
        elif suffix == ".py":
            ast.parse(path.read_text(), filename=name)
        elif suffix == ".sh":
            subprocess.run(["bash", "-n", str(path)], check=True)
        elif suffix in (".svg", ".xml"):
            ET.parse(path)
        elif suffix in (".docx", ".xlsx", ".pptx"):
            with zipfile.ZipFile(path) as archive:
                bad = archive.testzip()
                if bad:
                    raise ValueError(f"corrupt ZIP member: {bad}")
                ET.fromstring(archive.read("[Content_Types].xml"))
        elif suffix == ".pdf":
            with path.open("rb") as stream:
                if not stream.read(1024).startswith(b"%PDF-"):
                    raise ValueError("missing PDF header")
        else:
            continue
        checked += 1
    except (ValueError, SyntaxError, OSError, subprocess.CalledProcessError, ET.ParseError, zipfile.BadZipFile, KeyError) as exc:
        errors.append(f"{name}: {exc}")
print(f"Validated {checked} changed structured files; this is structural validation, not application tests.")
for error in errors:
    print(error, file=sys.stderr)
sys.exit(bool(errors))
