import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from tkinter import font as tkfont
import pandas as pd

from decimal import Decimal
import subprocess
import xml.etree.ElementTree as ET

from datetime import datetime, date
import tkinter
from tkcalendar import Calendar, DateEntry
from os import environ
from pathlib import Path
from sys import base_prefix
import platform
from futils.utils import sepa_from_file

def _setup_tcl():
    if not ("TCL_LIBRARY" in environ and "TK_LIBRARY" in environ):
        try:
            tkinter.Tk().destroy()
        except tkinter.TclError:
            tk_dir = "tcl" if platform.system() == "Windows" else "lib"
            tk_path = Path(base_prefix) / tk_dir
            environ["TCL_LIBRARY"] = str(next(tk_path.glob("tcl8.*")))
            environ["TK_LIBRARY"] = str(next(tk_path.glob("tk8.*")))



class App(tk.Tk):

    def __init__(self):
        super().__init__()

        self.title("FVDSR SEPA file generator")
        # Keine feste Höhe: das Fenster wächst mit, wenn ein Pfad umbricht.
        self.minsize(500, 200)

        self.columnconfigure(0, weight=1)
        self.rowconfigure(0, weight=1)

        # Haupt-Frame für Abstände (Padding)
        self.main_frame = ttk.Frame(self, padding="20")
        self.main_frame.grid(row=0, column=0, sticky="nsew")
        self.main_frame.columnconfigure(0, weight=1)

        self.heading_font = tkfont.nametofont("TkDefaultFont").copy()
        self.heading_font.configure(weight="bold")

        # Drei Ansichten im selben Fenster: Formular -> Prüfen -> Ergebnis.
        # Es ist immer nur eine davon sichtbar (siehe _show_view).
        self.form_view = ttk.Frame(self.main_frame)
        self.form_view.grid(row=0, column=0, sticky="nsew")
        self.form_view.columnconfigure(0, weight=1)
        main_frame = self.form_view

        # Erzeugtes Dokument und Zielpfad zwischen "Prüfen" und "Erstellen"
        self._pending: tuple[str, Path] | None = None

        # --- REIHE 1: Datei öffnen ---
        file_frame = ttk.Frame(main_frame)
        file_frame.grid(row=0, column=0, sticky="ew", pady=(0, 15))
        file_frame.columnconfigure(1, weight=1)

        # Je Datei: Button mit Häkchen daneben, darunter der Pfad. Der Pfad
        # bricht an der Fensterbreite um, statt die Buttons zu verdrängen.
        self.file_path_var = tk.StringVar()
        self.member_file_check_icon = tk.StringVar()
        ttk.Button(file_frame, text="Mitgliederdatei auswählen", command=self.open_file_dialog).grid(row=0, column=0, sticky="ew")
        ttk.Label(file_frame, textvariable=self.member_file_check_icon).grid(row=0, column=1, sticky="w", padx=(5, 0))
        member_path = ttk.Label(file_frame, textvariable=self.file_path_var)
        member_path.grid(row=1, column=0, columnspan=2, sticky="w", pady=(2, 10))

        self.out_path_var = tk.StringVar()
        self.out_path_check_icon = tk.StringVar()
        ttk.Button(file_frame, text="Ausgabeordner auswählen", command=self.choose_out_path_dialog).grid(row=2, column=0, sticky="ew")
        ttk.Label(file_frame, textvariable=self.out_path_check_icon).grid(row=2, column=1, sticky="w", padx=(5, 0))
        out_path = ttk.Label(file_frame, textvariable=self.out_path_var)
        out_path.grid(row=3, column=0, columnspan=2, sticky="w", pady=(2, 0))

        def wrap_paths(event):
            for label in (member_path, out_path):
                label.configure(wraplength=event.width)

        file_frame.bind("<Configure>", wrap_paths)

        # --- NEUE REIHE 2: Freitext & Datum ---
        middle_frame = ttk.Frame(main_frame)
        middle_frame.grid(row=1, column=0, sticky="ew", pady=(0, 20))
        middle_frame.columnconfigure(0, weight=3) # Textfeld kriegt mehr Platz
        middle_frame.columnconfigure(1, weight=1) # Datum kriegt weniger Platz

        # Label & Datum (Textbasiert)
        ttk.Label(middle_frame, text="Ausführungsdatum (TT.MM.JJJJ):").grid(row=0, column=0, sticky="w")
        self.date_var = tk.StringVar(value=datetime.now().strftime("%d.%m.%Y"))
        ttk.Entry(middle_frame, textvariable=self.date_var).grid(row=1, column=0, sticky="ew")

        # Label & Textfeld
        ttk.Label(middle_frame, text="Betreff:").grid(row=0, column=1, sticky="w")
        self.description_var = tk.StringVar()
        ttk.Entry(middle_frame, textvariable=self.description_var).grid(row=1, column=1, sticky="ew", padx=(0, 10))

        # --- REIHE 3: OK und Cancel Buttons ---
        button_frame = ttk.Frame(main_frame)
        button_frame.grid(row=2, column=0, sticky="e")

        ttk.Button(button_frame, text="Abbrechen", command=self.destroy).grid(row=0, column=0, padx=(0, 5))
        ttk.Button(button_frame, text="OK", command=self.on_ok).grid(row=0, column=1)

        # --- Ansicht "Prüfen" ---
        self.confirm_view, self.confirm_details = self._make_summary_view(
            "Bitte prüfen, bevor die Datei erstellt wird:",
            [("Zurück", self.show_form), ("Datei erstellen", self.on_confirm)],
        )

        # --- Ansicht "Ergebnis" ---
        reveal_label = "Im Finder zeigen" if platform.system() == "Darwin" else "Ordner öffnen"
        self.result_view, self.result_details = self._make_summary_view(
            "✅  SEPA-Datei erstellt",
            [
                (reveal_label, self.on_reveal),
                ("Neue Datei", self.on_new_file),
                ("Schließen", self.destroy),
            ],
        )

    def _make_summary_view(self, title, buttons):
        """Erzeugt eine (versteckte) Ansicht mit Überschrift, Detailzeilen und Buttons."""
        view = ttk.Frame(self.main_frame)
        view.grid(row=0, column=0, sticky="nsew")
        view.columnconfigure(0, weight=1)

        ttk.Label(view, text=title, font=self.heading_font).grid(row=0, column=0, sticky="w", pady=(0, 10))

        details = ttk.Frame(view)
        details.grid(row=1, column=0, sticky="ew", pady=(0, 20))
        details.columnconfigure(1, weight=1)

        button_frame = ttk.Frame(view)
        button_frame.grid(row=2, column=0, sticky="e")
        for i, (text, command) in enumerate(buttons):
            ttk.Button(button_frame, text=text, command=command).grid(row=0, column=i, padx=(0 if i == 0 else 5, 0))

        view.grid_remove()
        return view, details

    def _fill_details(self, details, rows):
        for child in details.winfo_children():
            child.destroy()
        for i, (key, value) in enumerate(rows):
            ttk.Label(details, text=f"{key}:").grid(row=i, column=0, sticky="nw", padx=(0, 15), pady=2)
            ttk.Label(details, text=value, wraplength=400).grid(row=i, column=1, sticky="w", pady=2)

    def _show_view(self, view):
        for v in (self.form_view, self.confirm_view, self.result_view):
            v.grid_remove()
        view.grid()

    def show_form(self):
        self._pending = None
        self._show_view(self.form_view)

    def open_file_dialog(self):
        """Öffnet den Windows/Mac/Linux-Dateidialog und schreibt den Pfad ins Feld."""
        file_path = filedialog.askopenfilename(
            title="Datei auswählen",
            filetypes=[("Alle Dateien", "*.*"), ("Textdateien", "*.txt")],
        )
        if file_path:
            path = Path(file_path)
            if path.exists() and path.is_file():
                self.file_path_var.set(str(path))
                if _check_member_file(path):
                    self.member_file_check_icon.set("✅")
                else:
                    self.member_file_check_icon.set("⚠️")
            else:
                raise ValueError(f"File not found: {path}")

    def choose_out_path_dialog(self):
        out_path = filedialog.asksaveasfilename(
                title="Datei auswählen",
                defaultextension=".xml",
                filetypes=[("XML", "*.xml")]
        )

        self.out_path_var.set(out_path)
        self.out_path_check_icon.set("✅")

    def on_ok(self):
        """Erzeugt das SEPA-Dokument im Speicher und zeigt die Ansicht 'Prüfen'."""
        ausgewaehlte_datei = self.file_path_var.get()
        out_file = self.out_path_var.get()
        if not ausgewaehlte_datei:
            messagebox.showerror("Fehler", "Bitte eine Mitgliederdatei auswählen.")
            return
        if not out_file:
            messagebox.showerror("Fehler", "Bitte eine Ausgabedatei auswählen.")
            return

        date_str = self.date_var.get().strip()
        try:
            collection_date = date.strptime(date_str, "%d.%m.%Y")
        except ValueError:
            messagebox.showerror("Fehler", f"Ungültiges Datum: „{date_str}“\nBitte im Format TT.MM.JJJJ eingeben.")
            return
        descr = self.description_var.get()

        try:
            sepa_doc = sepa_from_file(ausgewaehlte_datei, descr, collection_date.strftime('%Y-%m-%d'))
            n_members, total = _summarize(sepa_doc)
        except Exception as err:
            print(err.args)
            messagebox.showerror(
                "Fehler", f"SEPA-Datei konnte nicht erstellt werden:\n{err}"
            )
            return  # Fenster offen lassen, damit man es korrigieren kann

        self._pending = (sepa_doc, Path(out_file))
        self._summary_rows = [
            ("Mitglieder", str(n_members)),
            ("Gesamtbetrag", _format_eur(total)),
            ("Betreff", descr or "—"),
            ("Ausführungsdatum", collection_date.strftime("%d.%m.%Y")),
            ("Datei", out_file),
        ]
        self._fill_details(self.confirm_details, self._summary_rows)
        self._show_view(self.confirm_view)

    def on_confirm(self):
        """Schreibt das geprüfte Dokument und zeigt die Ansicht 'Ergebnis'."""
        if self._pending is None:
            return
        sepa_doc, ofp = self._pending
        try:
            ofp.write_text(sepa_doc, encoding="utf-8")
        except OSError as err:
            messagebox.showerror("Fehler", f"Datei konnte nicht geschrieben werden:\n{err}")
            return

        self._written_path = ofp
        self._pending = None
        self._fill_details(self.result_details, self._summary_rows)
        self._show_view(self.result_view)

    def on_reveal(self):
        try:
            _reveal_in_file_manager(self._written_path)
        except OSError as err:
            messagebox.showerror("Fehler", f"Ordner konnte nicht geöffnet werden:\n{err}")

    def on_new_file(self):
        """Zurück zum Formular. Mitgliederdatei, Datum und Betreff bleiben,
        die Ausgabedatei muss neu gewählt werden (kein versehentliches Überschreiben)."""
        self.out_path_var.set("")
        self.out_path_check_icon.set("")
        self.show_form()

    def on_cancel(self):
        """Wird aufgerufen, wenn 'Cancel' geklickt wird."""
        print("Abgebrochen.")
        self.destroy()

def _summarize(sepa_doc: str) -> tuple[int, Decimal]:
    """Anzahl Lastschriften und Gesamtsumme aus dem Gruppen-Header (GrpHdr).

    Das sind dieselben Werte, die die Bank beim Hochladen anzeigt.
    Pro Mitglied wird genau eine Lastschrift erzeugt.
    """
    root = ET.fromstring(sepa_doc)
    header = root.find(".//{*}GrpHdr")
    return int(header.findtext("{*}NbOfTxs")), Decimal(header.findtext("{*}CtrlSum"))


def _format_eur(amount: Decimal) -> str:
    """3150.5 -> '3.150,50 €'"""
    s = f"{amount:,.2f}"
    return s.replace(",", "_").replace(".", ",").replace("_", ".") + " €"


def _reveal_in_file_manager(path: Path):
    system = platform.system()
    if system == "Darwin":
        subprocess.Popen(["open", "-R", str(path)])
    elif system == "Windows":
        subprocess.Popen(["explorer", f"/select,{path}"])
    else:
        subprocess.Popen(["xdg-open", str(path.parent)])


def _check_member_file(path: str | Path):
    path = Path(path)
    try:
        _ = pd.read_csv(path)
        print("FIle OK")
        return True
    except (OSError, ValueError):
        print("File fucked")
        return False

if __name__ == "__main__":
    _setup_tcl()
    app = App()
    app.mainloop()
