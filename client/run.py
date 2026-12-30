"""Start ACR Daily (python run.py, or the built ACR-Daily.exe)."""
import sys

if getattr(sys, 'frozen', False) and sys.platform == 'win32':
    # PyInstaller makes its _internal folder the first place Windows looks for a program's DLLs, and every program started from here gets
    # that too: Steam opened by DRIVE, and each game Steam then starts. The game took our VCRUNTIME140.dll, and UPDATE ended with "one of its
    # files is in use" for as long as it ran (issue #224, 30 Dec 2026). The app itself finds its own without it.
    import ctypes
    ctypes.windll.kernel32.SetDllDirectoryW(None)

if __name__ == '__main__' and '--joys' in sys.argv:    # (the controllers' own process, joys.py: nothing else of the app in it)
    from acr_daily import joys
    sys.exit(joys.serve())

if __name__ == '__main__':
    from acr_daily import keeper
    if keeper.wanted() and keeper.run():               # (Linux: this one only waits for the app it opened, keeper.py)
        sys.exit()

from acr_daily import i18n  # noqa: E402

if __name__ == '__main__':
    i18n.first_start()                 # the language (Windows' own the first time), before the app's words are made
    from acr_daily.app import main
    main()
