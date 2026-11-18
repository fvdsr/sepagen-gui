"""Entry script of the PyInstaller app; see ``sepagen.spec``.

``SepaGen --smoke-test OUTPUT_DIR`` checks a built app without anyone
clicking: it opens the window hidden, loads a synthetic member export,
goes through OK and "Datei erstellen", writes the SEPA file into
``OUTPUT_DIR`` and exits with status 0, or 1 with
the traceback in ``OUTPUT_DIR/smoke-test.log``. The app build workflow runs
it on every build, because a frozen app can miss modules or data files that
the source tree has.
"""

import sys
import traceback
from pathlib import Path

#: A made-up member export: one active member and one who has left but
#: still pays until the end of the membership.
SMOKE_TEST_MEMBERS = """\
Vorname,Nachname,Status,Zahlungsart,Mitgliedsbeitrag,Mitglied seit,Mitglied bis,IBAN,BIC,Mandatsreferenz,Erteilt am,Gültig bis
Erika,Beispiel,Aktiv,per Lastschrift,24.00,2020-01-01,,DE89 3704 0044 0532 0130 00,COBADEFFXXX,M-0001,2020-01-01,
Max,Muster,Ehemalig,per Lastschrift,36.00,2021-05-01,2099-12-31,DE02 1203 0000 0000 2020 51,BYLADEM1001,M-0002,2021-05-01,
"""

#: Number of direct debits the smoke test export must yield.
SMOKE_TEST_DEBITS = 2


def smoke_test(output_dir: str) -> int:
    output = Path(output_dir)
    output.mkdir(parents=True, exist_ok=True)
    log = output / "smoke-test.log"
    members = output / "Mitglieder.csv"
    members.write_text(SMOKE_TEST_MEMBERS, encoding="utf8")
    sepa_file = output / "sepa.xml"
    try:
        import tkinter
        from tkinter import messagebox
        from xml.etree import ElementTree

        from main import App

        # An error dialog would wait for a click forever.
        def showerror(title, message, **options):
            raise RuntimeError(f"{title}: {message}")

        messagebox.showerror = showerror

        app = App()  # Tcl/Tk is bundled and found.
        app.withdraw()
        app.file_path_var.set(str(members))
        app.out_path_var.set(str(sepa_file))
        app.date_var.set("01.12.2026")
        app.description_var.set("Mitgliedsbeitrag 2026")
        app.on_ok()  # builds the document and shows the check view
        if sepa_file.exists():
            raise RuntimeError("file written before confirmation")
        shown = dict(app._summary_rows)
        if shown["Mitglieder"] != str(SMOKE_TEST_DEBITS):
            raise RuntimeError(f"check view shows {shown['Mitglieder']} members")
        app.on_confirm()  # writes the file and shows the result view
        app.destroy()

        debits = [
            element
            for element in ElementTree.parse(sepa_file).iter()
            if element.tag.endswith("}DrctDbtTxInf")
        ]
        if len(debits) != SMOKE_TEST_DEBITS:
            raise RuntimeError(
                f"{len(debits)} direct debits, expected {SMOKE_TEST_DEBITS}"
            )
        log.write_text(
            f"SepaGen (Tk {tkinter.TkVersion}): OK\n"
            f"{sepa_file.name}: {len(debits)} direct debits\n",
            encoding="utf8",
        )
        return 0
    except BaseException:  # noqa: BLE001 (report everything, then fail)
        log.write_text(traceback.format_exc(), encoding="utf8")
        return 1


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--smoke-test":
        sys.exit(smoke_test(sys.argv[2]))

    from main import App

    App().mainloop()
