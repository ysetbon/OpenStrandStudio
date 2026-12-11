# OpenStrand Studio 2.1 - Building the Windows installer

One script builds everything: a clean virtual environment, the exe and the
installer. Use only this method: the clean environment is what keeps the exe as
small as it can be. Anaconda or your everyday Python would add every package
they hold to the exe, so they are not used.

## What you need (once)

- **Python 3.13** from https://www.python.org/downloads/windows/ (3.10–3.13 also
  work; **3.14 does not**, PyQt5 crashes on it). Keep "py launcher" ticked in
  the installer.
- **Inno Setup 6** from https://jrsoftware.org/isdl.php (for the installer).
- The repository:
  ```powershell
  git clone --filter=blob:limit=5m https://github.com/ysetbon/OpenStrandStudio
  ```

## Build

In Command Prompt or PowerShell:

```powershell
cd C:\path\to\OpenStrandStudio\src
.\build_with_venv_2_1.bat
```

The script:

1. Makes a fresh virtual environment, `src\build_env_2_1`, and installs only
   what the app needs, from `src\requirements_build_2_1.txt`:
   - PyQt5 (5.15.10 or newer)
   - **numpy**: new in 2.1, for Stretch Group and the knot tools
   - PyInstaller, which builds the exe and is not shipped inside it
2. Builds `src\dist\OpenStrandStudio.exe` from `OpenStrandStudio.spec`.
3. Compiles the installer with Inno Setup:
   `src\dist\OpenStrandStudioSetup_11_Dec_2026_2_1.exe`.

To choose which Python builds it:

```powershell
set PYTHON=C:\Python313\python.exe
.\build_with_venv_2_1.bat
```

If Inno Setup is not installed, the script stops after the exe. To make the
installer yourself, open `src\inno setup\OpenStrand Studio2_1.iss` in Inno
Setup and click **Compile**.

## What makes 2.1 small

- **One file:** `OpenStrandStudio.exe` holds everything: flags, icons,
  pictures, tutorial videos, samples, sounds and numpy. The installer adds only
  the exe and its icon. Up to 2.0 it also copied the folders, so every file was
  in the installer twice. When 2.1 is installed over 2.0, it removes those old
  folders.
- **The agent's data beside the exe:** the OpenStrand agent runs in the
  installed app. Its craft library, samples and guides (about 90 MB) are in
  `agent_data\` next to the exe, not inside it, so the app does not unpack them
  every time it starts. The build writes `dist\agent_data`, and the installer
  installs it.
- **Not in the exe:**
  - cryptography: it only seals what is shared with the developer, which is
    not set up yet.
  - Qt's own translation files. The app has its own texts.
  - tkinter, matplotlib, scipy and pandas.

  These are listed under `EXCLUDES` in `OpenStrandStudio.spec`.

## Before a release

- The date is in the installer's file name: `MyAppDate` in
  `src\inno setup\OpenStrand Studio2_1.iss`. Change it if you release on
  another day.
- What's New shows on the installer's Information page, in the installer's
  language, from `src\inno setup\whats_new_2_1\<language>.txt`. Keep those
  files in step with What's New in the app (`translations.py`);
  `tests/test_whats_new_2_1.py` checks that they match, word for word.
- Try the installer on a clean Windows. Open a sample, use Stretch Group on a
  group (this needs numpy), and play a tutorial video in Settings. Add an API
  key in Settings > Models and send the agent one request.

## Troubleshooting

- **"no supported Python found":** install Python 3.13, or set `PYTHON` to a
  3.10–3.13 `python.exe`.
- **"DLL load failed while importing QtWidgets":** the script was run from an
  Anaconda prompt with Anaconda's Qt on the PATH. Run it from a plain Command
  Prompt.
- **Windows Defender quarantines the new exe:** this sometimes happens with
  unsigned PyInstaller builds. Allow it, or sign the exe and the installer.
