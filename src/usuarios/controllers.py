
from __future__ import annotations

import hashlib
import hmac
import json
import secrets

from pathlib import Path

from src.usuarios.models import Usuario


class ControladorUsuarios:

    def __init__(self):
        raiz = Path(__file__).resolve().parents[2]
        self.ruta_datos = raiz / "data" / "usuarios.json"

        self.ruta_datos.parent.mkdir(parents=True, exist_ok=True)

        if not self.ruta_datos.exists():
            self._crear_usuario_inicial()

    def _crear_hash(self, password: str, salt: str) -> str:
        return hashlib.pbkdf2_hmac(
            "sha256",
            password.encode("utf-8"),
            bytes.fromhex(salt),
            600_000,
        ).hex()

    def _crear_usuario_inicial(self):
        salt = secrets.token_hex(16)

        administrador = Usuario(
            username="admin",
            nombre="Administrador",
            salt=salt,
            password_hash=self._crear_hash("admin123", salt),
            activo=True,
        )

        self._guardar({
            "usuarios": [
                {
                    "username": administrador.username,
                    "nombre": administrador.nombre,
                    "salt": administrador.salt,
                    "password_hash": administrador.password_hash,
                    "activo": administrador.activo,
                }
            ]
        })

    def _cargar(self) -> dict:
        try:
            with self.ruta_datos.open("r", encoding="utf-8") as archivo:
                datos = json.load(archivo)

            if not isinstance(datos.get("usuarios"), list):
                raise ValueError("La estructura de usuarios.json no es válida.")

            return datos

        except (json.JSONDecodeError, OSError) as error:
            raise RuntimeError(
                f"No se pudo leer el archivo de usuarios: {error}"
            ) from error

    def _guardar(self, datos: dict):
        temporal = self.ruta_datos.with_suffix(".tmp")

        with temporal.open("w", encoding="utf-8") as archivo:
            json.dump(datos, archivo, indent=4, ensure_ascii=False)

        temporal.replace(self.ruta_datos)

    def autenticar(self, username: str, password: str) -> Usuario | None:
        username = username.strip().casefold()

        if not username or not password:
            return None

        datos = self._cargar()

        for registro in datos["usuarios"]:
            if registro["username"].casefold() != username:
                continue

            usuario = Usuario.from_dict(registro)

            if not usuario.activo:
                return None

            hash_ingresado = self._crear_hash(
                password,
                usuario.salt,
            )

            if hmac.compare_digest(
                hash_ingresado,
                usuario.password_hash,
            ):
                return usuario

            return None

        return None
