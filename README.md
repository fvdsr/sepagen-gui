# sepagen-gui

A small window that turns a member export (CSV) into a SEPA direct debit
file (pain.008.001.02, via `futils` and `sepasurfer`).

## Development

```sh
uv sync
uv run python main.py
```

tkinter needs a working Tcl/Tk. Some older uv-managed Python builds
(3.14.0, for example) can't find it inside a virtual environment ("Can't
find a usable init.tcl"). If the window doesn't open, run
`uv python upgrade 3.14` and recreate the environment with
`uv venv --clear && uv sync`.

## The macOS app

For people without uv or Python, the GUI is packaged with PyInstaller as
`SepaGen.app` (macOS only):

```sh
uv run --group build pyinstaller packaging/sepagen.spec --noconfirm
dist/SepaGen.app/Contents/MacOS/SepaGen --smoke-test /tmp/smoke   # check it
```

The smoke test opens the window hidden, turns a synthetic member export
into a SEPA file in the given folder and exits with status 0, or 1 with the
traceback in `smoke-test.log`.

The workflow *App* (`.github/workflows/app.yml`) builds the app on GitHub:
run it by hand under *Actions → App → Run workflow* and download the zip
from the run, or push a tag `v*` to attach it to a release. The job runs
the app's smoke test after building it.

The app is not signed by Apple, so the first start needs one extra step:
unzip, move `SepaGen.app` to *Applications* and open it. macOS refuses the
first time; then open *System Settings → Privacy & Security*, click
*Open Anyway* next to the message about SepaGen and confirm (on macOS 14
and older: right-click the app → *Open*). If macOS says the app is
damaged, run `xattr -dr com.apple.quarantine /Applications/SepaGen.app`
once.
