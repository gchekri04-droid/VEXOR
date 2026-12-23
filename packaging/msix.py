"""Lay out the Microsoft Store package: the built app + logos + manifest. makeappx then packs the folder.

Usage: python packaging/msix.py 1.0.12.0      (after PyInstaller has made dist/VEXOR)

STORE_NAME, STORE_PUBLISHER and STORE_PUBLISHER_NAME come from Partner Center (Product identity) and are
set as GitHub repository variables. Until then, placeholders are used: good for testing, not for the Store.
"""
import os
import shutil
import sys
from xml.sax.saxutils import escape

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LOGOS = {"StoreLogo.png": 50, "Square44.png": 44, "Square150.png": 150}
# python-docx ships an unzipped copy of its default.docx that it never reads. It contains a file called
# [Content_Types].xml, a name MSIX reserves for itself, so makeappx refuses the whole package.
UNUSED = [os.path.join("_internal", "docx", "templates", "default-docx-template")]


def manifest(version, env=os.environ):
    parts = version.split(".")
    if len(parts) != 4 or parts[0] == "0" or parts[3] != "0" or not all(p.isdigit() for p in parts):
        raise ValueError(f"the Store needs a version like 1.2.3.0, not {version}")
    values = {
        "NAME": env.get("STORE_NAME") or "ZYLEN.VEXOR.Test",
        "PUBLISHER": env.get("STORE_PUBLISHER") or "CN=VEXOR-TEST",
        "PUBLISHER_NAME": env.get("STORE_PUBLISHER_NAME") or "ZYLEN",
        "VERSION": version,
    }
    with open(os.path.join(ROOT, "packaging", "AppxManifest.xml"), encoding="utf-8") as f:
        text = f.read()
    for key, value in values.items():
        text = text.replace("{" + key + "}", escape(value, {'"': "&quot;"}))
    return text


def build(version):
    from PIL import Image
    out = os.path.join(ROOT, "dist", "msix")
    shutil.rmtree(out, ignore_errors=True)
    shutil.copytree(os.path.join(ROOT, "dist", "VEXOR"), out)
    for folder in UNUSED:
        shutil.rmtree(os.path.join(out, folder), ignore_errors=True)
    os.makedirs(os.path.join(out, "Assets"))
    logo = Image.open(os.path.join(ROOT, "assets", "vexor.png")).convert("RGBA")
    for name, size in LOGOS.items():
        logo.resize((size, size), Image.LANCZOS).save(os.path.join(out, "Assets", name))
    with open(os.path.join(out, "AppxManifest.xml"), "w", encoding="utf-8") as f:
        f.write(manifest(version))
    print(out)


if __name__ == "__main__":
    build(sys.argv[1])
