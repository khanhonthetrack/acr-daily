"""Start ACR Daily (python run.py, or the built ACR-Daily.exe)."""
import sys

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
