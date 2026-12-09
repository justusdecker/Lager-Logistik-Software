import os
import sqlite3
from datetime import datetime
from typing import Callable, Any, Literal
from src.Log import log, LogTypes
from enum import Enum

# import io
# import barcode
# from barcode.writer import ImageWriter
# from reportlab.pdfgen import canvas
# from reportlab.lib.pagesizes import A4
# from reportlab.lib.units import mm
# from reportlab.lib.utils import ImageReader
# from reportlab.lib import colors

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

"""
ARTIKEL:
  Kategorie
  Code128-Barcode
  EK-Preis
  MwSt. Satz
  Währung
KATEGORIE:
  id
  name
HERSTELLER:
  id
  name
Basiseinheit:
  id
  name
  short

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

def print_table(
    title: str,
    header: list[str],
    rows: list[dict],
    spacings: list[int],
    *,
    keys: list[str] | None = None,
    alignments: list[str] | None = None,
    missing: str = "",
) -> None:
    """Gibt eine formatierte ASCII-Tabelle mit dynamischen Spaltenbreiten aus."""
    if len(header) != len(spacings):
        raise ValueError("header und spacings müssen gleich lang sein.")

    # Falls keine eigenen Keys übergeben werden, Header-Namen als Dict-Keys nutzen
    row_keys = keys if keys is not None else header
    if len(row_keys) != len(header):
        raise ValueError("keys muss dieselbe Länge wie header haben.")

    # Standard-Ausrichtung: linksbündig ('<') für jede Spalte
    aligns = alignments if alignments is not None else ["<"] * len(header)
    if len(aligns) != len(header):
        raise ValueError("alignments muss dieselbe Länge wie header haben.")

    def format_line(values: list[object]) -> str:
        cells = []
        for val, width, align in zip(values, spacings, aligns):
            text = missing if val is None else str(val)
            # Falls Text länger als width ist, abschneiden (oder entfernen, falls Umbruch gewünscht)
            if len(text) > width:
                text = text[: max(0, width - 1)] + "…" if width > 1 else text[:width]
            cells.append(f"{text:{align}{width}}")
        return " | ".join(cells)

    header_line = format_line(header)
    separator_line = "-+-".join("-" * width for width in spacings)

    print(f"\n--- {title}")
    print(header_line)
    print(separator_line)

    for row in rows:
        values = [row[key] for key in row_keys]
        print(format_line(values))

class SQLFetchTypes(Enum):
  ALL = 0
  ONE = 1
  MANY = 2

def sql_execute(cursor_callback: sqlite3.Cursor, query: str, fetch_type: SQLFetchTypes, parameters: tuple[Any] | None = None) -> sqlite3.Cursor:
  cursor = cursor_callback.execute(query, parameters if parameters is not None else ())
  if fetch_type.value == 0: return cursor.fetchall()
  elif fetch_type.value == 1: return cursor.fetchone()
  elif fetch_type.value == 2: return cursor.fetchmany()
  else: raise NotImplementedError('SQLFetchTypes Error')

class LagerSystem:

  def __init__(self, db_name="lager.db"):
    self.db_name = db_name
    self.conn = sqlite3.connect(self.db_name)
    self.conn.row_factory = sqlite3.Row
    self.create_tables()
  
  def quit(self):
    self.conn.close()

  def create_tables(self):
    
    cursor = self.conn.cursor()
    # Artikelstamm
    cursor.execute("""
            CREATE TABLE IF NOT EXISTS artikel (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                sku TEXT UNIQUE NOT NULL,
                name TEXT NOT NULL,
                einheit TEXT DEFAULT 'Stk',
                mindestbestand INTEGER DEFAULT 0,
                kategorie TEXT,
                barcode TEXT,
                preis INTEGER,
                image_url TEXT
            )
        """)
    
    # cursor.execute("""
    #                ALTER TABLE lagerplaetze
    #                ADD type TEXT

    #                """)
    # Lagerplätze
    cursor.execute("""
            CREATE TABLE IF NOT EXISTS lagerplaetze (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                code TEXT UNIQUE NOT NULL,
                beschreibung TEXT
                uebergeordneter_container TEXT
                gesperrt TEXT
                type TEXT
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

  def create_article(self, 
                     sku, 
                     name, 
                     einheit="Stk", 
                     mindestbestand=0,
                     barcode = None,
                     kategorie = None,
                     preis = 0,
                     hersteller = None):
    try:
      cursor = self.conn.cursor()
      cursor.execute(
          "INSERT INTO artikel (sku, name, einheit, mindestbestand, barcode, kategorie, preis, hersteller) VALUES (?,"
          " ?, ?, ?, ?, ?, ?, ?)",
          (sku.upper(), name, einheit, mindestbestand, barcode, kategorie, int(preis * 100), hersteller),
      )
      self.conn.commit()
      log(
          'Artikel $ - $ angelegt',
          [sku.upper(), name],
          LogTypes.info
      )
      
    except sqlite3.IntegrityError:
      print(f"[FEHLER] Artikel mit SKU '{sku.upper()}' existiert bereits.")

  def create_storage_location(self, 
                              code, 
                              beschreibung="", 
                              ucontainer=None,
                              type = None,
                              gesperrt = None):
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
          "INSERT INTO lagerplaetze (code, beschreibung, uebergeordneter_container, type, gesperrt) VALUES (?, ?, ?, ?, ?)",
          (code.upper(), beschreibung, ucontainer, type, gesperrt),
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
    
  def show_storage_locations(self):
    """
    Shows all storage locations and its inner values:
    code, beschreibung, uebergeordneter_container, gesperrt
    
    Sorted by code
    """
    
    LC_GET_STORAGE_LOCATIONS = """
    SELECT id, code, beschreibung, uebergeordneter_container, gesperrt
    FROM lagerplaetze
    ORDER BY code
    """
    
    rows = sql_execute(self.conn.cursor(),
                LC_GET_STORAGE_LOCATIONS, SQLFetchTypes.ALL)
    
    if not rows:
      log(
          'Keine Plätze im Lager vorhanden.',
          [],
          LogTypes.warning
      )
      return
    
    print_table(
      title="Lagerplätze",
      header=["Code", "Beschreibung", "Container", "Gesperrt"],
      rows=rows,
      spacings=[18, 60, 25, 25],
      alignments=["<", "<", "<", "<"],
      keys=['code', 'beschreibung', 'uebergeordneter_container', 'gesperrt']
    )

    log(
          '$ Lagerpätze vorhanden',
          [len(rows)],
          LogTypes.info
      )
      
  def show_stock(self):
    """
    Shows all items that are in stock and its inner values:
    sku, name, einheit, code / platz, menge
    
    Sorted by sku, code
    """
    
    LC_GET_ITEMS = """
          SELECT a.sku, a.name, a.einheit, l.code AS platz, b.menge, a.kategorie
          FROM bestaende b
          JOIN artikel a ON b.artikel_id = a.id
          JOIN lagerplaetze l ON b.lagerplatz_id = l.id
          ORDER BY a.sku, l.code
      """
      
    rows = sql_execute(self.conn.cursor(),
                LC_GET_ITEMS, SQLFetchTypes.ALL)

    if not rows:
      print("Kein Bestand vorhanden.")
      return

    print_table(
      title="Lagerbestand",
      header=["SKU", "Artikel", "Lagerplatz", "Menge", "Einheit"],
      rows=rows,
      spacings=[30, 60, 20, 10, 4],
      alignments=["<", "<", "<", ">", "<"],
      keys=['sku', 'name', 'platz', 'menge', 'einheit']
    )
 
  def show_collection(self):
    """
    Shows all items that are saved in the collection and its inner values:
    sku, name, einheit
    
    Sorted by sku
    """
    
    LC_GET_COLLECTION = """
    SELECT sku, name, einheit
    FROM artikel
    ORDER BY sku
    """
    rows = sql_execute(self.conn.cursor(),
                LC_GET_COLLECTION, SQLFetchTypes.ALL)

    if not rows:
      print("Kein Sortiment vorhanden.")
      return

    print_table(
      title="Lagersortiment",
      header=["SKU", "Artikel", "Einheit"],
      rows=rows,
      spacings=[30, 60, 5],
      alignments=["<", "<", "<"],
      keys=['sku', 'name', 'einheit']
    )

  def check_minimum_stock_level(self):
    """
    Shows only items ( if `ist` < `soll`) and its inner values:
    sku, name, einheit, mindestbestand, gesamt
    """
    LC_GET_ITEMS_WITZ_MIN_STOCK_LEVEL_NOT_OKAY = """
            SELECT a.sku, a.name, a.mindestbestand, a.einheit, COALESCE(SUM(b.menge), 0) AS gesamt
            FROM artikel a
            LEFT JOIN bestaende b ON a.id = b.artikel_id
            GROUP BY a.id
            HAVING gesamt < a.mindestbestand
        """
        
    rows = sql_execute(self.conn.cursor(),
                LC_GET_ITEMS_WITZ_MIN_STOCK_LEVEL_NOT_OKAY, SQLFetchTypes.ALL)

    if not rows:
      print("Alle Artikelbestände sind im grünen Bereich.")
      return

    print_table(
      title="Mindestbestände unterschritten",
      header=["SKU", "Artikel", "Ist", "Soll", "Einheit"],
      rows=rows,
      spacings=[30, 60, 7, 7, 5],
      alignments=["<", "<", ">", ">", "<"],
      keys=['sku', 'name', 'gesamt', 'mindestbestand', 'einheit']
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

  def get_minimum_stock_levels(self):
    LC_GET_ITEMS_WITZ_MIN_STOCK_LEVEL_NOT_OKAY_AMOUNT = """
            SELECT a.sku, a.name, a.mindestbestand, a.einheit, COALESCE(SUM(b.menge), 0) AS gesamt
            FROM artikel a
            LEFT JOIN bestaende b ON a.id = b.artikel_id
            GROUP BY a.id
            HAVING gesamt < a.mindestbestand
        """
    rows = sql_execute(self.conn.cursor(),
                LC_GET_ITEMS_WITZ_MIN_STOCK_LEVEL_NOT_OKAY_AMOUNT, SQLFetchTypes.ALL)
    return rows

  def get_minimum_stock_level_amount(self):
    LC_GET_ITEMS_WITZ_MIN_STOCK_LEVEL_NOT_OKAY_AMOUNT = """
            SELECT a.mindestbestand, COALESCE(SUM(b.menge), 0) AS gesamt
            FROM artikel a
            LEFT JOIN bestaende b ON a.id = b.artikel_id
            GROUP BY a.id
            HAVING gesamt < a.mindestbestand
        """
    rows = sql_execute(self.conn.cursor(),
                LC_GET_ITEMS_WITZ_MIN_STOCK_LEVEL_NOT_OKAY_AMOUNT, SQLFetchTypes.ALL)
    return len(rows)
  
  def get_out_of_stock_amount(self):
    LC_GET_ITEMS_WITZ_MIN_STOCK_LEVEL_NOT_OKAY_AMOUNT = """
            SELECT COALESCE(SUM(b.menge), 0) AS gesamt
            FROM artikel a
            LEFT JOIN bestaende b ON a.id = b.artikel_id
            GROUP BY a.id
            HAVING gesamt = 0
        """
    rows = sql_execute(self.conn.cursor(),
                LC_GET_ITEMS_WITZ_MIN_STOCK_LEVEL_NOT_OKAY_AMOUNT, SQLFetchTypes.ALL)
    return len(rows)
  
  def get_history(self):
    LC_GET_HISTORY = """SELECT * FROM bewegungen ORDER BY id DESC LIMIT ?"""
    rows = sql_execute(self.conn.cursor(),
                LC_GET_HISTORY, SQLFetchTypes.ALL,
                (5,))
    return rows

  def get_collection(self):
    LC_GET_COLLECTION_AMOUNT = """
    SELECT * FROM artikel
    """
    rows = sql_execute(self.conn.cursor(),
                LC_GET_COLLECTION_AMOUNT, SQLFetchTypes.ALL)
    return rows

  
  def get_collection_amount(self):
    LC_GET_COLLECTION_AMOUNT = """
    SELECT id FROM artikel
    """
    rows = sql_execute(self.conn.cursor(),
                LC_GET_COLLECTION_AMOUNT, SQLFetchTypes.ALL)
    return len(rows)
  
  def get_storage_locations(self):
    LC_GET_STORAGE_LOCATION_AMOUNT = """
    SELECT * FROM lagerplaetze
    """
    rows = sql_execute(self.conn.cursor(),
                LC_GET_STORAGE_LOCATION_AMOUNT, SQLFetchTypes.ALL)
    return rows
  
  def get_storage_location_amount(self):
    LC_GET_STORAGE_LOCATION_AMOUNT = """
    SELECT id FROM lagerplaetze
    """
    rows = sql_execute(self.conn.cursor(),
                LC_GET_STORAGE_LOCATION_AMOUNT, SQLFetchTypes.ALL)
    return len(rows)
  
  def get_stock(self):
    
    LC_GET_ITEMS = """
      SELECT
        a.sku,
        a.name,
        a.einheit,
        COALESCE(l.code, 'Ohne Platz') AS platz,
        COALESCE(b.menge, 0) AS menge,
        a.kategorie,
        (COALESCE(b.menge, 0) < a.mindestbestand) AS min,
        (COALESCE(b.menge, 0) = 0) AS empty
      FROM artikel a
      LEFT JOIN bestaende b ON b.artikel_id = a.id
      LEFT JOIN lagerplaetze l ON b.lagerplatz_id = l.id
      ORDER BY a.sku, platz;
      """
      
    rows = sql_execute(self.conn.cursor(),
                LC_GET_ITEMS, SQLFetchTypes.ALL)

    return rows
  
  # @staticmethod
  # def create_barcode_a4_pdf(codes: list[str],
    # output_filename: str = "barcodes_din_a4.pdf",
    # barcode_type: str = "code128",
    # cols: int = 3,
    # rows: int = 8,
    # margin_x_mm: float = 10.0,
    # margin_y_mm: float = 12.0,
    # sort_codes: bool = True,
    # draw_cut_lines: bool = True,):
    # """
    # Generates Barcodes and sorts them into a Grid on DIN-A4-Pages. For Cutting out later.
    # """
    # if sort_codes:
    #   codes = sorted(codes)
    
    
    # # init pdf-canvas(DIN-A4 210mm x 297mm)
    # c = canvas.Canvas(output_filename, pagesize=A4)
    # page_width, page_height = A4

    # margin_x = margin_x_mm * mm
    # margin_y = margin_y_mm * mm
    
    
    # # useable area and cell-size calc
    # usable_width = page_width - 2 * margin_x
    # usable_height = page_height - 2 * margin_y
    # cell_width = usable_width / cols
    # cell_height = usable_height / rows
    
    # padding_x = 4 * mm
    # padding_y = 3 * mm
    # max_img_width = cell_width - 2 * padding_x
    # max_img_height = cell_height - 2 * padding_y
    
    # barcode_class = barcode.get_barcode_class(barcode_type)

    # writer_options = {
    #     "module_width": 0.3,  # mm
    #     "module_height": 12.0,  # mm
    #     "font_size": 10,
    #     "text_distance": 3.5,
    #     "quiet_zone": 2.0,  # white border left / right from the Barcode
    #     "dpi": 300,
    # }
    #! Weiter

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
        
        try:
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
        except KeyboardInterrupt:
          log(
            'Keyboard Interupt. Kehre zum Lagermenü zurück',
            [],
            LogTypes.info
          )
    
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
        barcode = input('Barcode (z.B. Code128, EAN13): ')
        kategorie = input('Kategorie (Werkzeug[WZ]...): ')
        preis = float(input('Preis je Einheit') or "0")
        hersteller = input('Hersteller (WAGO, SIEMENS, ...): ')
        lager.create_article(
          sku, 
          name, 
          einheit, 
          min_b,
          barcode,
          kategorie,
          preis,
          hersteller)
      
      def create_storage_location():
        code = input("Lagerplatz-Code (z.B. HR-C2): ")
        beschr = input("Beschreibung: ")
        ucon = input("Container: ")
        ucon = ucon if ucon else None
        lager.create_storage_location(code, beschr, ucon)
        
      def edit_storage_location():
        code = input("Lagerplatz-Code: ")
        cursor = lager.conn.cursor()
        
        beschr = input("Beschreibung: ")
        ucon = input("Container: ")
        locked= input('Gesperrt:')
      
      while 1:
        try:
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
        except KeyboardInterrupt:
          log(
            'Keyboard Interupt. Kehre zum Neu oder Bearbeiten Menü zurück',
            [],
            LogTypes.info
          )
    
    def information():
      while 1:
        try:
          if option_menu(
            'Information',
            [
              "Bestände anzeigen",
              "Mindestbestände prüfen",
              "Bewegungshistorie anzeigen",
              "Lagerplätze anzeigen",
              "Sortiment anzeigen"
            ],
            [lager.show_stock,
            lager.check_minimum_stock_level,
            lager.zeige_historie,
            lager.show_storage_locations,
            lager.show_collection]
          ):
            break
        except KeyboardInterrupt:
          log(
            'Keyboard Interupt. Kehre zum Informationsmenü zurück',
            [],
            LogTypes.info
          )
    
    while 1:
      try:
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
      except KeyboardInterrupt:
          log(
            'Keyboard Interupt. Kehre zum Hauptmenü zurück',
            [],
            LogTypes.info
          )
    
    print("Programm beendet.")

if __name__ == "__main__":
  main_menu()