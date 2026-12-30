"""SQLite: una conexión por pedido web, jugadas en transacción exclusiva."""
import hashlib
import json
import secrets
import sqlite3
from contextlib import contextmanager

from . import config as c
from . import logica

ESQUEMA = """
CREATE TABLE IF NOT EXISTS usuarios (
    id INTEGER PRIMARY KEY,
    token_hash TEXT NOT NULL UNIQUE,
    apodo TEXT NOT NULL,
    creado REAL NOT NULL,
    visto REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS partidas (
    usuario_id INTEGER PRIMARY KEY REFERENCES usuarios(id) ON DELETE CASCADE,
    estado TEXT NOT NULL,
    actualizada REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS grupos (
    id INTEGER PRIMARY KEY,
    semana TEXT NOT NULL,
    liga INTEGER NOT NULL,
    miembros INTEGER NOT NULL DEFAULT 0,
    cerrado INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS grupos_abiertos ON grupos (cerrado, semana, liga);
CREATE TABLE IF NOT EXISTS semanas (
    semana TEXT NOT NULL,
    usuario_id INTEGER NOT NULL REFERENCES usuarios(id) ON DELETE CASCADE,
    grupo_id INTEGER NOT NULL REFERENCES grupos(id),
    puntos INTEGER NOT NULL,
    desde REAL NOT NULL,
    puesto INTEGER,
    resultado TEXT,
    avisado INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (semana, usuario_id)
);
CREATE INDEX IF NOT EXISTS semanas_puntos ON semanas (semana, puntos DESC, desde);
CREATE INDEX IF NOT EXISTS semanas_grupo ON semanas (grupo_id, puntos DESC, desde);
CREATE TABLE IF NOT EXISTS amigos (
    usuario_id INTEGER NOT NULL REFERENCES usuarios(id) ON DELETE CASCADE,
    amigo_id INTEGER NOT NULL REFERENCES usuarios(id) ON DELETE CASCADE,
    PRIMARY KEY (usuario_id, amigo_id)
);
CREATE TABLE IF NOT EXISTS events (
    id INTEGER PRIMARY KEY,
    user_id INTEGER,
    session_id TEXT,
    tipo TEXT NOT NULL,
    datos TEXT NOT NULL DEFAULT '{}',
    fecha REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS events_tipo ON events (tipo, fecha);
CREATE INDEX IF NOT EXISTS events_fecha ON events (fecha);
CREATE INDEX IF NOT EXISTS events_sesion ON events (session_id, tipo);
CREATE TABLE IF NOT EXISTS sesiones (
    id TEXT PRIMARY KEY,
    user_id INTEGER NOT NULL,
    inicio REAL NOT NULL,
    vista REAL NOT NULL,
    cerrada INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS sesiones_abiertas ON sesiones (cerrada, user_id);
CREATE TABLE IF NOT EXISTS dias_activos (
    dia TEXT NOT NULL,
    user_id INTEGER NOT NULL,
    PRIMARY KEY (dia, user_id)
);
CREATE TABLE IF NOT EXISTS llaves (
    token_hash TEXT PRIMARY KEY,
    usuario_id INTEGER NOT NULL REFERENCES usuarios(id) ON DELETE CASCADE,
    creado REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS google_pases (
    estado_hash TEXT PRIMARY KEY,
    usuario_id INTEGER NOT NULL REFERENCES usuarios(id) ON DELETE CASCADE,
    nonce TEXT NOT NULL,
    prueba TEXT NOT NULL,
    creado REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS google_elegir (
    usuario_id INTEGER PRIMARY KEY REFERENCES usuarios(id) ON DELETE CASCADE,
    huella TEXT NOT NULL,
    creado REAL NOT NULL
);
"""

COLUMNAS_FASE_3 = {
    "codigo": "TEXT",
    "liga": "INTEGER NOT NULL DEFAULT 0",
    "puntos": "INTEGER NOT NULL DEFAULT 0",
    "puntos_desde": "REAL NOT NULL DEFAULT 0",
}


def nuevo_codigo():
    return "".join(secrets.choice(c.LETRAS_CODIGO) for _ in range(c.LARGO_CODIGO))


def _migrar(con):
    """Agrega lo que falta a bases de fases anteriores."""
    hay = {f["name"] for f in con.execute("PRAGMA table_info(usuarios)")}
    for columna, tipo in COLUMNAS_FASE_3.items():
        if columna not in hay:
            con.execute(f"ALTER TABLE usuarios ADD COLUMN {columna} {tipo}")
    if "puntos" not in hay:
        con.execute("""UPDATE usuarios SET puntos_desde = visto, puntos = COALESCE(
            (SELECT json_extract(estado, '$.xp') FROM partidas WHERE usuario_id = id), 0)""")
    for f in con.execute("SELECT id FROM usuarios WHERE codigo IS NULL").fetchall():
        con.execute("UPDATE usuarios SET codigo = ? WHERE id = ?", (nuevo_codigo(), f["id"]))
    if "nivel" not in hay:
        con.execute("ALTER TABLE usuarios ADD COLUMN nivel INTEGER NOT NULL DEFAULT 1")
        for f in con.execute("SELECT u.*, p.estado FROM usuarios u "
                             "JOIN partidas p ON p.usuario_id = u.id").fetchall():
            # Lo poco que se sabe de quienes jugaban antes de medir.
            nivel = logica.progreso(json.loads(f["estado"])["xp"])[0]
            con.execute("UPDATE usuarios SET nivel = ? WHERE id = ?", (nivel, f["id"]))
            con.execute("INSERT INTO events (user_id, tipo, datos, fecha) VALUES (?, ?, ?, ?)",
                        (f["id"], "instalacion", '{"origen": "sin dato"}', f["creado"]))
            con.executemany("INSERT OR IGNORE INTO dias_activos VALUES (?, ?)",
                            [(logica.dia(f[x]), f["id"]) for x in ("creado", "visto")])
    if "google_hash" not in hay:
        con.execute("ALTER TABLE usuarios ADD COLUMN google_hash TEXT")
    con.execute("CREATE UNIQUE INDEX IF NOT EXISTS usuarios_google ON usuarios (google_hash)")
    con.execute("CREATE UNIQUE INDEX IF NOT EXISTS usuarios_codigo ON usuarios (codigo)")
    con.execute("CREATE INDEX IF NOT EXISTS usuarios_puntos ON usuarios (puntos DESC, puntos_desde)")


def conectar(ruta):
    con = sqlite3.connect(ruta, timeout=10, isolation_level=None)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    return con


def iniciar(ruta):
    con = conectar(ruta)
    con.execute("PRAGMA journal_mode = WAL")
    con.executescript(ESQUEMA)
    with transaccion(con):
        _migrar(con)
    con.close()


@contextmanager
def transaccion(con):
    """BEGIN IMMEDIATE: dos jugadas simultáneas nunca pisan el mismo estado."""
    con.execute("BEGIN IMMEDIATE")
    try:
        yield
    except BaseException:
        con.execute("ROLLBACK")
        raise
    con.execute("COMMIT")


def _hash(token):
    return hashlib.sha256(token.encode()).hexdigest()


def crear_usuario(con, token, apodo, estado, ahora):
    cur = con.execute(
        "INSERT INTO usuarios (token_hash, apodo, creado, visto, codigo) VALUES (?, ?, ?, ?, ?)",
        (_hash(token), apodo, ahora, ahora, nuevo_codigo()))
    con.execute("INSERT INTO partidas VALUES (?, ?, ?)",
                (cur.lastrowid, json.dumps(estado), ahora))
    return cur.lastrowid


def buscar_usuario(con, token):
    """Por el token con que nació la partida o por uno agregado al recuperarla."""
    h = _hash(token)
    return con.execute("""SELECT * FROM usuarios WHERE token_hash = ?
                          OR id = (SELECT usuario_id FROM llaves WHERE token_hash = ?)""",
                       (h, h)).fetchone()


def cambiar_apodo(con, usuario_id, apodo):
    con.execute("UPDATE usuarios SET apodo = ? WHERE id = ?", (apodo, usuario_id))


def leer_partida(con, usuario_id):
    fila = con.execute("SELECT estado FROM partidas WHERE usuario_id = ?",
                       (usuario_id,)).fetchone()
    return json.loads(fila["estado"])


def guardar_partida(con, usuario_id, estado, ahora):
    con.execute("UPDATE partidas SET estado = ?, actualizada = ? WHERE usuario_id = ?",
                (json.dumps(estado), ahora, usuario_id))
    con.execute("UPDATE usuarios SET visto = ? WHERE id = ?", (ahora, usuario_id))
