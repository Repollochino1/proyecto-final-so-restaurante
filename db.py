import configparser
import os
import pymysql
from pymysql.cursors import DictCursor


def cargar_config():
    config = configparser.ConfigParser()
    ruta_ini = os.path.join(os.path.dirname(__file__), "config.ini")
    config.read(ruta_ini, encoding="utf-8")
    return config["DATABASE"]


def conectar():
    cfg = cargar_config()
    return pymysql.connect(
        host=cfg.get("host", "192.168.1.10"),
        port=cfg.getint("port", 3306),
        user=cfg.get("user", "cliente_so"),
        password=cfg.get("password", "Proyecto2026!"),
        database=cfg.get("database", "restaurante_so"),
        charset="utf8mb4",
        cursorclass=DictCursor,
        autocommit=True,
        connect_timeout=3,   # si el servidor no responde, no se congela la ventana
        read_timeout=10,
    )


def obtener_todos():
    conn = conectar()
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT id, nombre, fecha_menu, precio, imagen "
                "FROM platos ORDER BY id ASC"
            )
            return cur.fetchall()
    finally:
        conn.close()


def buscar_por_nombre(texto):
    conn = conectar()
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT id, nombre, fecha_menu, precio, imagen "
                "FROM platos WHERE nombre LIKE %s ORDER BY id ASC",
                (f"%{texto}%",),
            )
            return cur.fetchall()
    finally:
        conn.close()


def insertar_plato(nombre, fecha_menu, precio, imagen_bytes):
    conn = conectar()
    try:
        with conn.cursor() as cur:
            sql = (
                "INSERT INTO platos (nombre, fecha_menu, precio, imagen) "
                "VALUES (%s, %s, %s, %s)"
            )
            cur.execute(sql, (nombre, fecha_menu, precio, imagen_bytes))
            return cur.lastrowid
    finally:
        conn.close()


def actualizar_plato(plato_id, nombre, fecha_menu, precio, imagen_bytes=None):
    conn = conectar()
    try:
        with conn.cursor() as cur:
            if imagen_bytes is not None:
                sql = (
                    "UPDATE platos "
                    "SET nombre=%s, fecha_menu=%s, precio=%s, imagen=%s "
                    "WHERE id=%s"
                )
                cur.execute(sql, (nombre, fecha_menu, precio, imagen_bytes, plato_id))
            else:
                sql = (
                    "UPDATE platos "
                    "SET nombre=%s, fecha_menu=%s, precio=%s "
                    "WHERE id=%s"
                )
                cur.execute(sql, (nombre, fecha_menu, precio, plato_id))
    finally:
        conn.close()


def eliminar_plato(plato_id):
    conn = conectar()
    try:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM platos WHERE id=%s", (plato_id,))
    finally:
        conn.close()


def obtener_firma_sincronizacion():
    conn = conectar()
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT COUNT(*) AS total, "
                "COALESCE(MAX(id), 0) AS max_id, "
                "COALESCE(MAX(actualizado_en), '1970-01-01 00:00:00') AS ultimo "
                "FROM platos"
            )
            row = cur.fetchone()
            return (row["total"], row["max_id"], str(row["ultimo"]))
    finally:
        conn.close()
