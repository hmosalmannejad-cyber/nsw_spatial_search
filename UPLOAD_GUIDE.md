# Publishing "Spatial Portal Search" on plugins.qgis.org

Everything in this folder is ready for the QGIS plugin repository. Only the
steps that need **your own accounts** are left. Do them in this order.

## What was prepared

| Requirement (QGIS repository rules) | Status |
|---|---|
| Licence compatible with GPL v2+ | Changed from CC BY 4.0 to **GPL-2.0-or-later**: full text in `LICENSE`, licence header in every `.py` file |
| `LICENSE` file (no extension) inside the zip | Done |
| `metadata.txt` required fields: name, qgisMinimumVersion, description, about, version, author, email, repository | Done |
| tracker, homepage, changelog, tags, category, icon | Done (GitHub repo, issues and README) |
| No HTML in description/about, English text, UTF-8 | Done |
| Listed as "QGIS 4 ready" (`qgisMaximumVersion=4.99`), Qt6-safe imports | Done (`QAction` import works on Qt5 and Qt6) |
| Zip has one top-level folder, no `__pycache__`, `.pyc`, `.git` or binaries, under 25 MB | Done by `make_release.py` (24 KB) |
| README with install instructions and bug-report link | Done |
| Name not already taken | Checked: no existing plugin called "Spatial Portal Search" or `nsw_spatial_search` |
| Works without crashing | Tested in QGIS 3.44 (headless): loads, searches the NSW portal, adds Feature Service, Map Service and GeoJSON layers, reads WMS, unloads cleanly |

Version is set to **1.0.0** and `experimental=False`, so it shows to all users.
If you'd rather start as experimental (hidden unless users tick "Show also
experimental plugins"), change both in `metadata.txt` before building.

## Step 1: Create the public GitHub repository

1. Sign in at https://github.com as **hmosalmannejad-cyber**.
2. Open https://github.com/new
   - Repository name: `nsw_spatial_search`
   - Visibility: **Public** (QGIS requires public source code)
   - Leave "Add a README", ".gitignore" and "license" **unticked** (we already have them).
3. Click **Create repository**. Issues are on by default; the metadata links to them.

## Step 2: The zip (already built)

The links already point to
`https://github.com/hmosalmannejad-cyber/nsw_spatial_search`, and
`dist\nsw_spatial_search-1.0.0.zip` passed every check. Rebuild after any change with:

```powershell
python make_release.py
```

## Step 3: Push the code to GitHub

A local git repository with the first commit is already set up in this folder.
After creating the GitHub repository, push it:

```powershell
git push -u origin main
```

The first push opens a GitHub sign-in window in your browser. The code in
the repository must match the zip you upload.
Optionally tag the release: `git tag v1.0.0` then `git push --tags`.

## Step 4: Get an OSGeo ID

Uploading needs an OSGeo user ID (free):
https://www.osgeo.org/community/getting-started-osgeo/osgeo_userid/

## Step 5: Upload

1. Sign in at https://plugins.qgis.org/accounts/login/ with your OSGeo ID.
2. Go to https://plugins.qgis.org/plugins/add/ (**Upload a plugin**).
3. Choose `dist\nsw_spatial_search-1.0.0.zip` and submit.
4. The site runs an automated security scan, then a volunteer reviews it.
   Approval usually takes from a few minutes to a few days (weekday uploads are faster).
   Reviewers may contact you through your OSGeo email, so watch for messages.

After approval, anyone can install it from **Plugins → Manage and Install
Plugins → All** by searching "Spatial Portal Search".

## Releasing updates later

1. Change the code in `nsw_spatial_search\`.
2. In `metadata.txt` raise `version` (e.g. 1.0.1) and add a line at the top of `changelog`.
   The repository refuses a version number it has already received.
3. `python make_release.py`, commit and push, then on the plugin's page on
   plugins.qgis.org choose **Add version** and upload the new zip.

## Notes

- `email` in `metadata.txt` is your Gmail address. On plugins.qgis.org it is shown
  only to signed-in users and in the QGIS Plugin Manager after install. Change it
  first if you'd prefer a different public contact address.
- The copy installed in your own QGIS profile
  (`%APPDATA%\QGIS\QGIS3\profiles\default\python\plugins\nsw_spatial_search`)
  is still the old CC BY version. Install the new zip over it
  (Plugins → Install from ZIP) to stay in sync.
- Not tested on a real QGIS 4 install (the QGIS 4 folders on this PC are only
  leftovers from an uninstall) or on macOS/Linux. The code uses the Qt5/Qt6-safe
  `qgis.PyQt` imports throughout.
