"""Copia la base sin frenar el juego: python respaldar.py [origen] [carpeta]"""
import os
import sqlite3
import sys
from datetime import datetime

origen = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("PARRILLA_DB", "instance/parrilla.db")
carpeta = sys.argv[2] if len(sys.argv) > 2 else "respaldos"
if not os.path.exists(origen):
    sys.exit(f"No existe {origen}")
os.makedirs(carpeta, exist_ok=True)
destino = os.path.join(carpeta, f"parrilla-{datetime.now():%Y%m%d-%H%M%S}.db")
with sqlite3.connect(origen) as de, sqlite3.connect(destino) as a:
    de.backup(a)
print(destino)
