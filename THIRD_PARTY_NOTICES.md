# Third-party notices and credits

## X1nput

X1nput by araghon007 — https://github.com/araghon007/X1nput

The supplied MADHaptics hardware route is described in its source as an independently implemented Win32 HID output route inspired by X1nput, not the upstream hook or DLL. The upstream project identifies its license as MIT (see https://github.com/araghon007/X1nput/blob/master/LICENSE). Retain the original upstream copyright and license for any reused upstream code. No upstream X1nput DLL is included in this source package.

## Dependencies

The Windows builder installs dependencies locally. They are not vendored in this source package. The following direct dependency versions were recorded in the supplied Windows build log:

| Dependency | Version |
| --- | --- |
| Frida | 17.27.6 |
| hidapi | 0.15.0 |
| PySide6 | 6.12.0 |
| PyInstaller | 6.22.3 |
| winrt-Windows.Gaming.Input (optional) | 4!10.0.28000.2957 |
| websocket-client (optional developer helper) | 1.9.2 |

Python/Tcl/Tk, Frida, hidapi, PySide6/Qt, optional WinRT bindings, optional SDL3, websocket-client and PyInstaller have their own terms. The builder copies available installed dependency license files into each Windows distribution. These notices do not replace the full license texts or satisfy all redistribution obligations on their own. Before distributing frozen packages, confirm the actual bundled modules, their terms, required notices and any applicable source availability obligations (particularly Qt/PySide6). Optional SDL3 is not included here.

## Project license and artwork

The repository's MIT license covers the original project code, not third-party components or game imagery. User-supplied artwork has been retained. Verify rights to distribute artwork and demo recordings independently of the code.
