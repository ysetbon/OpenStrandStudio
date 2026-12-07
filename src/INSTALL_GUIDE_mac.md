# OpenStrand Studio 2.1 - Building the macOS installer

One command builds everything: a clean virtual environment, the `.app` and the
`.pkg` installer. Use only this method: the clean environment is what keeps the
app as small as it can be. Packages installed in your everyday Python are kept
out of the app.

## What you need (once)

- **Python 3.13**: `brew install python@3.13`, or the installer from
  https://www.python.org/downloads/macos/. 3.10–3.13 also work; **3.14 does
  not**, PyQt5 crashes on it.
- **Xcode Command Line Tools**, for `pkgbuild` and `productbuild`:
  ```bash
  xcode-select --install
  ```
- The repository:
  ```bash
  git clone --filter=blob:limit=5m https://github.com/ysetbon/OpenStrandStudio
  ```

## Build

From the repository root:

```bash
bash src/build_mac_2_1.sh
```

The script:

1. Makes a fresh virtual environment, `src/build_env_mac_2_1`, and installs only
   what the app needs, from `src/requirements_build_2_1.txt`:
   - PyQt5 (5.15.10 or newer)
   - **numpy**: new in 2.1, for Stretch Group and the knot tools
   - PyInstaller, which builds the app and is not shipped inside it
2. Builds `src/dist/OpenStrandStudio.app` from `OpenStrandStudio_mac.spec`.
3. Packages `src/installer_output/OpenStrandStudio_2_1.pkg` with
   `build_installer_2_1.sh`, and opens that folder.

To choose which Python builds it:

```bash
PYTHON=python3.12 bash src/build_mac_2_1.sh
```

### Why a virtual environment on a Mac

- Homebrew's Python, and newer python.org ones, refuse a plain
  `pip3 install` with "externally-managed-environment". A virtual environment
  installs freely, and you do not need `--break-system-packages`.
- PyQt5 5.15.4, the version in the old instructions, has no Apple Silicon
  build, so pip cannot install it on an M-series Mac. The virtual environment
  gets PyQt5 5.15.10 or newer, which has one.
- Anything else you installed stays out of the app.

### Apple Silicon and Intel

The app is built for the Mac it is built on:

- On Apple Silicon (M1 and later), an arm64 app that runs on macOS 11 and later.
- On an Intel Mac, an x86_64 app.

To have an installer for both, build once on each.

## What makes 2.1 small

- Only PyQt5, numpy and the OpenStrand agent's packages (anthropic, keyring,
  Pillow) are in the app, besides Python itself. The agent's craft library,
  samples and guides (about 90 MB) are in the app's `agent_data` folder.
- **Not in the app** (listed under `EXCLUDES` in `OpenStrandStudio_mac.spec`):
  - cryptography: it only seals what is shared with the developer, which is
    not set up yet.
  - Qt's own translation files. The app has its own texts.
  - tkinter, matplotlib, scipy and pandas.
- The folder PyInstaller leaves next to the `.app` (`dist/OpenStrandStudio`)
  holds the same files again. The script deletes it, and the installer never
  ships it.

## Before a release

- `CFBundleShortVersionString` in `OpenStrandStudio_mac.spec` is 2.1, and
  `APP_DATE` in `build_installer_2_1.sh` is the release date.
- Install the `.pkg` on a Mac. Open a sample, use Stretch Group on a group
  (this needs numpy), and play a tutorial video in Settings. Add an API key in
  Settings > Models and send the agent one request; no second app icon should
  appear in the Dock while it works.

## Troubleshooting

- **"no supported Python found":** `brew install python@3.13`, or run with
  `PYTHON=/path/to/python3.13`.
- **"OpenStrandStudio can't be opened because it is from an unidentified
  developer":** the app is not signed. Right-click the app in Applications,
  choose **Open**, then **Open** again.
- **The app quits right away:** run it from Terminal to see the error:
  ```bash
  /Applications/OpenStrandStudio.app/Contents/MacOS/OpenStrandStudio
  ```
