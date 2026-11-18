import tkinter as tk
from tkinter import filedialog, messagebox, ttk
import pandas as pd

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
        main_frame = ttk.Frame(self, padding="20")
        main_frame.grid(row=0, column=0, sticky="nsew")
        main_frame.columnconfigure(0, weight=1)
    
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
        """Wird aufgerufen, wenn 'OK' geklickt wird."""
        ausgewaehlte_datei = self.file_path_var.get()
        ofp = Path(self.out_path_var.get())
        collection_date = date.strptime(self.date_var.get(), "%d.%m.%Y").strftime('%Y-%m-%d')
        descr = self.description_var.get()
        print(collection_date, descr)
        
        try:
            sepa_doc = sepa_from_file(ausgewaehlte_datei, descr, collection_date)
            ofp.write_text(sepa_doc)
        except Exception as err:
            print(err.args)
            messagebox.showerror(
                "Fehler", f"SEPA-Datei konnte nicht erstellt werden:\n{err}"
            )
            return  # Fenster offen lassen, damit man es korrigieren kann

        self.destroy()  # Schließt das Fenster nach dem Klick (optional)

    def on_cancel(self):
        """Wird aufgerufen, wenn 'Cancel' geklickt wird."""
        print("Abgebrochen.")
        self.destroy()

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
