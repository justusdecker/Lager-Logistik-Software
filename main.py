import os
import sqlite3
from datetime import datetime
from typing import Callable, Any, Literal
"""
ADD:
  Protokoll auf Liste schreiben und diese als DIN A4 exportieren
  Artikel:
    Preis/einheit
    MHD
  Inventur
  Nachbestellliste
  Suche & Filter
  Kapazitätsgrenzen
  Storno
  
  Umstieg auf Flask
  Verwalten:
    Artikel
    Lagerplätze
  Löschen:
    Artikel
    Lagerplätze
  
  
"""

def option_menu(p_title: str,
                p_options: list[str],
                p_callbacks: list[Callable],
                p_last_is_exit = True) -> None | Literal[True]:
  """
  Diese Funktion umfasst die Abwicklung eines Menüs.
  
  .. p_title:: Die Überschrift
  .. p_options:: Eine Liste von Strings welche die Optionen enthält
  .. p_callbacks:: Die korrespondierenden Funktionen welche bei Erfolg aufgerufen werden.
  .. p_last_is_exit:: FALSCH BENANNT - Sorgt dafür das der letzte Menüpunkt ein "Abbrechen" ist
  
  Return: None außer exit dann True
  """
  
  # Benötigt für die Exit Funktionalität
  l_slide_index = 0 if not p_last_is_exit else 1
  if l_slide_index:
    p_options.append("Zurück")
  
  # Zeige Optionen
  print(f"\n--- {p_title} ---")
  for idx, option in enumerate(p_options):
    print(f"{idx}. {option}")
    
  # User Input Abfrage
  l_user_input = ""
  while not l_user_input.isdecimal():
    l_user_input = input("Auswahl: ").strip()
    if not l_user_input.isdecimal(): print('Ungültige Eingabe')
  
  if l_slide_index and int(l_user_input) == len(p_options) - 1: return True # Exit Funktionalität
  if int(l_user_input) >= len(p_callbacks):
    print(f"{l_user_input} ist zu groß")
    return
  
  p_callbacks[int(l_user_input)]()

class LagerSystem:

  def __init__(self, db_name="lager.db"):
    self.db_name = db_name
    self.conn = sqlite3.connect(self.db_name)
    self.conn.row_factory = sqlite3.Row
    self.create_tables()
    self.aufzeichnung = []

  def create_tables(self):
    cursor = self.conn.cursor()
    # Artikelstamm
    cursor.execute("""
            CREATE TABLE IF NOT EXISTS artikel (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                sku TEXT UNIQUE NOT NULL,
                name TEXT NOT NULL,
                einheit TEXT DEFAULT 'Stk',
                mindestbestand INTEGER DEFAULT 0
            )
        """)
    # Lagerplätze
    cursor.execute("""
            CREATE TABLE IF NOT EXISTS lagerplaetze (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                code TEXT UNIQUE NOT NULL,
                beschreibung TEXT
                uebergeordneter_container TEXT
                gesperrt TEXT
            )
        """)
    # cursor.execute("""
    #                ALTER TABLE lagerplaetze
    #                ADD gesperrt TEXT
    #                """)
    cursor.execute("""
            CREATE TABLE IF NOT EXISTS bestaende (
                artikel_id INTEGER,
                lagerplatz_id INTEGER,
                menge INTEGER NOT NULL DEFAULT 0,
                PRIMARY KEY (artikel_id, lagerplatz_id),
                FOREIGN KEY (artikel_id) REFERENCES artikel(id),
                FOREIGN KEY (lagerplatz_id) REFERENCES lagerplaetze(id)
            )
        """)
    # Bewegungsprotokoll (Log)
    cursor.execute("""
            CREATE TABLE IF NOT EXISTS bewegungen (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                zeitstempel TEXT NOT NULL,
                typ TEXT NOT NULL,
                sku TEXT NOT NULL,
                menge INTEGER NOT NULL,
                von_platz TEXT,
                nach_platz TEXT,
                notiz TEXT
            )
        """)
    self.conn.commit()

  def create_article(self, sku, name, einheit="Stk", mindestbestand=0):
    try:
      cursor = self.conn.cursor()
      cursor.execute(
          "INSERT INTO artikel (sku, name, einheit, mindestbestand) VALUES (?,"
          " ?, ?, ?)",
          (sku.upper(), name, einheit, mindestbestand),
      )
      self.conn.commit()
      print(f"[OK] Artikel '{sku.upper()} - {name}' angelegt.")
    except sqlite3.IntegrityError:
      print(f"[FEHLER] Artikel mit SKU '{sku.upper()}' existiert bereits.")

  def create_storage_location(self, code, beschreibung="", ucontainer=None):
    try:
      cursor = self.conn.cursor()
      if ucontainer is not None: 
        ucon_exists = cursor.execute(
            "SELECT id FROM lagerplaetze WHERE code = ?",
            (str(ucontainer).upper(),),
        ).fetchall()
        if not ucon_exists:
          print(f'[FEHLER] Übergeordneter Container existiert nicht {code.upper()}')
          return
      
      cursor.execute(
          "INSERT INTO lagerplaetze (code, beschreibung, uebergeordneter_container) VALUES (?, ?, ?)",
          (code.upper(), beschreibung, ucontainer),
      )
      self.conn.commit()
      print(f"[OK] Lagerplatz '{code.upper()}' angelegt.")
    except sqlite3.IntegrityError:
      print(f"[FEHLER] Lagerplatz '{code.upper()}' existiert bereits.")

  def _hole_ids(self, sku, platz_code):
    cursor = self.conn.cursor()
    art = cursor.execute(
        "SELECT id FROM artikel WHERE sku = ?", (sku.upper(),)
    ).fetchone()
    platz = cursor.execute(
        "SELECT id FROM lagerplaetze WHERE code = ?", (platz_code.upper(),)
    ).fetchone()
    if not art:
      raise ValueError(f"Artikel '{sku.upper()}' nicht gefunden.")
    if not platz:
      raise ValueError(f"Lagerplatz '{platz_code.upper()}' nicht gefunden.")
    return art["id"], platz["id"]

  def _protokolliere(self, typ, sku, menge, von_platz=None, nach_platz=None, notiz=""):
    cursor = self.conn.cursor()
    zeit = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    cursor.execute(
        """
            INSERT INTO bewegungen (zeitstempel, typ, sku, menge, von_platz, nach_platz, notiz)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (zeit, typ, sku.upper(), menge, von_platz, nach_platz, notiz),
    )

  def _check_lock(self, code) -> None | Literal[True]:
    cursor = self.conn.cursor()
    gesperrt = cursor.execute(
        "SELECT gesperrt FROM lagerplaetze WHERE code = ?", (code.upper(),)
    ).fetchone()
    
    if gesperrt['gesperrt']:
      print(f'Der Lagerplatz ({code}) ist gesperrt! Abbruch. {gesperrt}')
      return True

  def einlagern(self, sku, platz_code, menge, notiz="Wareneingang"):
    if menge <= 0:
      print("[FEHLER] Menge muss größer als 0 sein.")
      return
    try:
      art_id, platz_id = self._hole_ids(sku, platz_code)
      cursor = self.conn.cursor()
      
      if self._check_lock(platz_code): return
      
      cursor.execute(
          """
                INSERT INTO bestaende (artikel_id, lagerplatz_id, menge)
                VALUES (?, ?, ?)
                ON CONFLICT(artikel_id, lagerplatz_id) 
                DO UPDATE SET menge = menge + excluded.menge
            """,
          (art_id, platz_id, menge),
      )
      self._protokolliere(
          "EINLAGERUNG", sku, menge, nach_platz=platz_code.upper(), notiz=notiz
      )
      self.conn.commit()
      print(f"[OK] {menge}x {sku.upper()} auf Platz {platz_code.upper()} eingelagert.")
    except ValueError as e:
      print(f"[FEHLER] {e}")

  def auslagern(self, sku, platz_code, menge, notiz="Warenausgang"):
    if menge <= 0:
      print("[FEHLER] Menge muss größer als 0 sein.")
      return
    try:
      art_id, platz_id = self._hole_ids(sku, platz_code)
      cursor = self.conn.cursor()
      
      if self._check_lock(platz_code): return
      
      bestand = cursor.execute(
          "SELECT menge FROM bestaende WHERE artikel_id = ? AND lagerplatz_id"
          " = ?",
          (art_id, platz_id),
      ).fetchone()

      aktuell = bestand["menge"] if bestand else 0
      if aktuell < menge:
        print(
            f"[FEHLER] Nicht genug Bestand auf {platz_code.upper()} (Verfügbar:"
            f" {aktuell}, Gefordert: {menge})."
        )
        return

      neue_menge = aktuell - menge
      if neue_menge == 0:
        cursor.execute(
            "DELETE FROM bestaende WHERE artikel_id = ? AND lagerplatz_id = ?",
            (art_id, platz_id),
        )
      else:
        cursor.execute(
            "UPDATE bestaende SET menge = ? WHERE artikel_id = ? AND"
            " lagerplatz_id = ?",
            (neue_menge, art_id, platz_id),
        )

      self._protokolliere(
          "AUSLAGERUNG", sku, menge, von_platz=platz_code.upper(), notiz=notiz
      )
      self.conn.commit()
      print(f"[OK] {menge}x {sku.upper()} von Platz {platz_code.upper()} ausgelagert.")
    except ValueError as e:
      print(f"[FEHLER] {e}")

  def umlagern(self, sku, von_platz, nach_platz, menge, notiz="Interne Umlagerung"):
    if menge <= 0:
      print("[FEHLER] Menge muss größer als 0 sein.")
      return
    if von_platz.upper() == nach_platz.upper():
      print("[FEHLER] Quell- und Ziellagerplatz sind identisch.")
      return

    try:
      art_id, von_id = self._hole_ids(sku, von_platz)
      _, nach_id = self._hole_ids(sku, nach_platz)
      cursor = self.conn.cursor()

      if self._check_lock(von_platz): return
      if self._check_lock(nach_platz): return

      # Bestand am Quellplatz prüfen
      bestand = cursor.execute(
          "SELECT menge FROM bestaende WHERE artikel_id = ? AND lagerplatz_id"
          " = ?",
          (art_id, von_id),
      ).fetchone()
      aktuell = bestand["menge"] if bestand else 0

      if aktuell < menge:
        print(
            f"[FEHLER] Umlagerung abgebrochen. Verfügbar auf"
            f" {von_platz.upper()}: {aktuell}."
        )
        return

      # Abbuchen von Quelle
      if aktuell - menge == 0:
        cursor.execute(
            "DELETE FROM bestaende WHERE artikel_id = ? AND lagerplatz_id = ?",
            (art_id, von_id),
        )
      else:
        cursor.execute(
            "UPDATE bestaende SET menge = menge - ? WHERE artikel_id = ? AND"
            " lagerplatz_id = ?",
            (menge, art_id, von_id),
        )

      # Zubuchen auf Ziel
      cursor.execute(
          """
                INSERT INTO bestaende (artikel_id, lagerplatz_id, menge)
                VALUES (?, ?, ?)
                ON CONFLICT(artikel_id, lagerplatz_id) 
                DO UPDATE SET menge = menge + excluded.menge
            """,
          (art_id, nach_id, menge),
      )

      self._protokolliere(
          "UMLAGERUNG",
          sku,
          menge,
          von_platz.upper(),
          nach_platz.upper(),
          notiz,
      )
      self.conn.commit()
      print(
          f"[OK] {menge}x {sku.upper()} von {von_platz.upper()} nach"
          f" {nach_platz.upper()} umgelagert."
      )
    except ValueError as e:
      print(f"[FEHLER] {e}")

  def lagerplatz_verwalten(self, platz: str):
    cursor = self.conn.cursor()
    

  def zeige_lagerplaetze(self):
    cursor = self.conn.cursor()
    rows = cursor.execute(
      """
      SELECT id, code, beschreibung, uebergeordneter_container, gesperrt
      FROM lagerplaetze
      ORDER BY code
      """
    ).fetchall()
    print("\n--- AKTUELLE LAGERPLÄTZE ---")
    if not rows:
      print("Keine Plätze im Lager vorhanden.")
      return
    print(f"\t{'Code':<18} | {'Beschreibung':<60} | {'Container':<25} | {'Gesperrt':<25}")
    print("-" * 100)
    for r in rows:
      print(
          f"\t{r['code']:<18} | {r['beschreibung']:<60} | {str(r['uebergeordneter_container']):<25} | {str(r['gesperrt'] if r['gesperrt'] else "Nein"):<25}\n"
      )
      
  def zeige_bestaende(self):
    cursor = self.conn.cursor()
    rows = cursor.execute("""
            SELECT a.sku, a.name, a.einheit, l.code AS platz, b.menge
            FROM bestaende b
            JOIN artikel a ON b.artikel_id = a.id
            JOIN lagerplaetze l ON b.lagerplatz_id = l.id
            ORDER BY a.sku, l.code
        """).fetchall()

    print("\n--- AKTUELLE LAGERBESTÄNDE ---")
    if not rows:
      print("Keine Bestände im Lager vorhanden.")
      return
    print(f"\t{'SKU':<30} | {'Artikel':<60} | {'Lagerplatz':<20} | {'Menge':<10}")
    print(f'\t{"-" * 100}')
    for r in rows:
      print(
          f"\t{r['sku']:<30} | {r['name']:<60} | {r['platz']:<20} |"
          f" {r['menge']} {r['einheit']}\n"
      )
      
  def zeige_sortiment(self):
    cursor = self.conn.cursor()
    rows = cursor.execute("""
            SELECT sku, name, einheit
            FROM artikel
            ORDER BY sku
        """).fetchall()

    print("\n--- AKTUELLES LAGERSORTIMENT ---")
    if not rows:
      print("Kein Sortiment vorhanden.")
      return
    print(f"{'SKU':<25} | {'Artikel':<25} | {'Einheit':<10}")
    print("-" * 68)
    for r in rows:
      print(
          f"{r['sku']:<25} | {r['name']:<25} | {r['einheit']}"
      )

  def pruefe_mindestbestaende(self):
    cursor = self.conn.cursor()
    rows = cursor.execute("""
            SELECT a.sku, a.name, a.mindestbestand, a.einheit, COALESCE(SUM(b.menge), 0) AS gesamt
            FROM artikel a
            LEFT JOIN bestaende b ON a.id = b.artikel_id
            GROUP BY a.id
            HAVING gesamt < a.mindestbestand
        """).fetchall()

    print("\n--- WARNUNG: UNTERSCHRITTENE MINDESTBESTÄNDE ---")
    if not rows:
      print("Alle Artikelbestände sind im grünen Bereich.")
      return
    for r in rows:
      print(
          f"[!] {r['sku']} ({r['name']}): Ist = {r['gesamt']} {r['einheit']} |"
          f" Soll (Min) = {r['mindestbestand']} {r['einheit']}"
      )

  def zeige_historie(self, limit=30):
    cursor = self.conn.cursor()
    rows = cursor.execute(
        """
            SELECT * FROM bewegungen ORDER BY id DESC LIMIT ?
        """,
        (limit,),
    ).fetchall()

    print(f"\n--- LETZTE {limit} WARENBEWEGUNGEN ---")
    for r in rows:
      von = r["von_platz"] if r["von_platz"] else "-"
      nach = r["nach_platz"] if r["nach_platz"] else "-"
      def colorizer(col,text):
        col = col[1:] # remove # prefix
        col = int(col[0:2], base = 16), int(col[2:4], base = 16), int(col[4:6], base = 16)
        return f'\033[38;2;{col[0]};{col[1]};{col[2]}m{text}\033[0m'
      typ = r['typ']
      if typ == 'EINLAGERUNG': 
        color = '#00ff00'
      elif typ == 'UMLAGERUNG':
        color = '#0000ff'
      elif typ == 'AUSLAGERUNG':
        color = '#ff0000'
      
      print(
          f"[{r['zeitstempel']}] {colorizer(color, r['typ']):<12} | {r['menge']:>4}x"
          f" {r['sku']:<10} | Von: {von:<8} -> Nach: {nach:<8} | {r['notiz']}"
      )

  def storage_location_lock(self, code, grund):
    cursor = self.conn.cursor()
    row = cursor.execute(
      """
      SELECT id, code, beschreibung, uebergeordneter_container, gesperrt
      FROM lagerplaetze
      WHERE code = ?
      ORDER BY code
      """, (code,)
    ).fetchone()
    print("\n--- AKTUELLE LAGERPLÄTZE ---")
    if not row:
      print("Existiert nicht.")
      return
    old = row['gesperrt']
    
    cursor.execute("""
    UPDATE lagerplaetze SET gesperrt = ? WHERE code = ?
                   """,
                   (grund, code))
    self.conn.commit()
    if not old and grund:
      print(f'Lagerplatz ({code}) gesperrt')
    elif old and not grund:
      print(f'Lagerplatz ({code}) entsperrt')
    elif old and grund:
      print(f'Lagerplatz ({code}) bleibt gesperrt -> Grund geändert')
    else:
      print('Keine Änderung vorgenommen')
    


def load_example_data(lager):
    return
    print("Initialisiere Beispieldaten...")
    lager.create_article("EL-1001", "Schütz 24V DC", "Stk", mindestbestand=10)
    lager.create_article("EL-1002", "Leitungsschutzschalter B16", "Stk", mindestbestand=25)
    lager.create_article("KA-2050", "NYM-J 3x1,5mm² (Ring)", "m", mindestbestand=100)

    lager.create_storage_location("WE-01", "Wareneingang Zone 1")
    lager.create_storage_location("HR-A1", "Hochregal Gang A Fach 1")
    lager.create_storage_location("HR-B4", "Hochregal Gang B Fach 4")

    lager.einlagern("EL-1001", "WE-01", 15, "Lieferung Siemens")
    lager.einlagern("EL-1002", "HR-A1", 20, "Erstbestand")
    lager.einlagern("KA-2050", "HR-B4", 250, "Lieferung Lapp Kabel")
    lager.umlagern("EL-1001", "WE-01", "HR-A1", 15, "Einlagerung ins Hauptregal")
2

def main_menu():
  l_is_new = not os.path.exists("lager.db")
  lager = LagerSystem("lager.db")

  if l_is_new:
    load_example_data(lager)

  while True:
    print("\n==========================================")
    print("       LAGER- & LOGISTIK-VERWALTUNG")
    print("       ©2026 by Justus Decker      ")
    print("==========================================")
    
    
    
    def lagern():
      
      def einlagern():
        sku = input("Artikel-SKU: ")
        platz = input("Ziel-Lagerplatz: ")
        menge = int(input("Menge: "))
        notiz = input("Notiz (optional): ") or "Wareneingang"
        lager.einlagern(sku, platz, menge, notiz)
      def auslagern():
        sku = input("Artikel-SKU: ")
        platz = input("Quell-Lagerplatz: ")
        menge = int(input("Menge: "))
        notiz = input("Notiz (optional): ") or "Warenausgang"
        lager.auslagern(sku, platz, menge, notiz)
      def umlagern():
        sku = input("Artikel-SKU: ")
        von = input("Von Lagerplatz: ")
        nach = input("Nach Lagerplatz: ")
        menge = int(input("Menge: "))
        notiz = input("Notiz (optional): ") or "Umlagerung"
        lager.umlagern(sku, von, nach, menge, notiz)
      
      while 1:
        
        if option_menu(
          'Lager',
          [
            "Einlagern",
            "Auslagern",
            "Umlagern"
          ],
          [einlagern,
          auslagern,
          umlagern]
        ): break
    
    def neu_oder_verwalten():
      def storage_location_lock():
        code = input("Lagerplatz-Code: ")
        grund = input("Grund der Sperrung(leer lassen um zu entsperren): ")
        lager.storage_location_lock(code, grund)
      def create_article():
        sku = input("Neue SKU (z.B. EL-1005): ")
        name = input("Artikelbezeichnung: ")
        einheit = input("Einheit (Stk/m/kg) [Stk]: ") or "Stk"
        min_b = int(input("Mindestbestand [0]: ") or 0)
        lager.create_article(sku, name, einheit, min_b)
      
      def create_storage_location():
        code = input("Lagerplatz-Code (z.B. HR-C2): ")
        beschr = input("Beschreibung: ")
        ucon = input("Container: ")
        ucon = ucon if ucon else None
        lager.create_storage_location(code, beschr, ucon)
      
      while 1:
      
        if option_menu(
          'Neu oder Bearbeiten',
          [
            "Neuen Artikel anlegen",
            "Neuen Lagerplatz anlegen",
            "Lagerplatz sperren / entsperren"
          ],
          [create_article,
          create_storage_location,
          storage_location_lock]
        ):
          break
    
    def information():
      while 1:
      
        if option_menu(
          'Neu oder Bearbeiten',
          [
            "Bestände anzeigen",
            "Mindestbestände prüfen",
            "Bewegungshistorie anzeigen",
            "Lagerplätze anzeigen",
            "Sortiment anzeigen"
          ],
          [lager.zeige_bestaende,
          lager.pruefe_mindestbestaende,
          lager.zeige_historie,
          lager.zeige_lagerplaetze,
          lager.zeige_sortiment]
        ):
          break
    
    while 1:
      
      if option_menu(
        'Hauptmenü',
        [
          "Lagern",
          "Neu anlegen / Bearbeiten",
          "Information"
        ],
        [lagern,
        neu_oder_verwalten,
        information]
      ):
        break
    
    print("Programm beendet.")



if __name__ == "__main__":
  main_menu()