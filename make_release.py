"""Build the upload zip for plugins.qgis.org and check it against the repository rules.

Usage:
    python make_release.py                      # check + build dist/nsw_spatial_search-<version>.zip
    python make_release.py --gitlab-user NAME   # (only for a fresh copy with the GITLAB_USERNAME placeholder)

SPDX-License-Identifier: GPL-2.0-or-later
"""
import argparse
import configparser
import io
import os
import re
import sys
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
PLUGIN = "nsw_spatial_search"
PLUGIN_DIR = os.path.join(HERE, PLUGIN)
PLACEHOLDER = "GITLAB_USERNAME"
REQUIRED = ["name", "qgisMinimumVersion", "description", "about", "version",
            "author", "email", "repository"]
EXPECTED = ["tracker", "homepage", "icon", "category", "tags", "changelog"]
SKIP_DIRS = {"__pycache__", ".git", "__MACOSX", ".idea", ".vscode"}
SKIP_EXT = {".pyc", ".pyo", ".exe", ".dll", ".so", ".dylib", ".pyd", ".zip"}
TEXT_FILES = ["metadata.txt", "README.md"]


def set_gitlab_user(user):
    if not re.fullmatch(r"[A-Za-z0-9_.\-]+", user):
        sys.exit(f"'{user}' doesn't look like a GitLab username.")
    for path in [os.path.join(PLUGIN_DIR, f) for f in TEXT_FILES] + [os.path.join(HERE, "README.md")]:
        if not os.path.exists(path):
            continue
        with io.open(path, encoding="utf-8") as f:
            text = f.read()
        if PLACEHOLDER in text:
            with io.open(path, "w", encoding="utf-8", newline="\n") as f:
                f.write(text.replace(PLACEHOLDER, user))
            print(f"Links updated in {os.path.relpath(path, HERE)}")


def check():
    problems = []
    meta = configparser.ConfigParser(interpolation=None)
    with io.open(os.path.join(PLUGIN_DIR, "metadata.txt"), encoding="utf-8") as f:
        meta.read_file(f)
    g = meta["general"]
    for key in REQUIRED:
        if not g.get(key, "").strip():
            problems.append(f"metadata.txt: required field '{key}' is missing")
    for key in EXPECTED:
        if not g.get(key, "").strip():
            problems.append(f"metadata.txt: field '{key}' should be set")
    for key in ("description", "about"):
        if re.search(r"<[a-zA-Z/][^>]*>", g.get(key, "")):
            problems.append(f"metadata.txt: '{key}' must not contain HTML")
    for key in ("repository", "tracker", "homepage"):
        if PLACEHOLDER in g.get(key, ""):
            problems.append(f"metadata.txt: '{key}' still has the {PLACEHOLDER} placeholder "
                            f"(run with --gitlab-user NAME)")
    if "supportsQt6" in g:
        problems.append("metadata.txt: remove 'supportsQt6' (no longer recognised)")
    icon = g.get("icon", "")
    if icon and not os.path.exists(os.path.join(PLUGIN_DIR, icon)):
        problems.append(f"icon '{icon}' not found")
    for name in ("__init__.py", "LICENSE", "metadata.txt"):
        if not os.path.exists(os.path.join(PLUGIN_DIR, name)):
            problems.append(f"missing mandatory file {name}")
    if not re.fullmatch(r"[A-Za-z_\-][A-Za-z0-9_\-]*", PLUGIN):
        problems.append("plugin folder name has invalid characters")
    return g, problems


def build(version):
    out_dir = os.path.join(HERE, "dist")
    os.makedirs(out_dir, exist_ok=True)
    out = os.path.join(out_dir, f"{PLUGIN}-{version}.zip")
    count = 0
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zf:
        for root, dirs, files in os.walk(PLUGIN_DIR):
            dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS and not d.startswith("."))
            for name in sorted(files):
                if name.startswith(".") or os.path.splitext(name)[1].lower() in SKIP_EXT:
                    continue
                full = os.path.join(root, name)
                arc = os.path.relpath(full, HERE).replace(os.sep, "/")
                zf.write(full, arc)
                count += 1
    size_mb = os.path.getsize(out) / 1024 / 1024
    if size_mb > 25:
        sys.exit(f"Zip is {size_mb:.1f} MB; the repository limit is 25 MB.")
    print(f"Built {os.path.relpath(out, HERE)} ({count} files, {size_mb * 1024:.0f} KB)")
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--gitlab-user", help="replace the GITLAB_USERNAME placeholder in the links")
    ap.add_argument("--allow-placeholder", action="store_true",
                    help="build a test zip even if the links still have the placeholder")
    args = ap.parse_args()
    if args.gitlab_user:
        set_gitlab_user(args.gitlab_user)
    g, problems = check()
    placeholder_only = all(PLACEHOLDER in p for p in problems)
    for p in problems:
        print("PROBLEM:", p)
    if problems and not (args.allow_placeholder and placeholder_only):
        sys.exit("Fix the problems above before uploading.")
    build(g["version"])
    if not problems:
        print("All checks passed. Upload this zip at https://plugins.qgis.org/plugins/add/")


if __name__ == "__main__":
    main()
