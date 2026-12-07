
from dataclasses import dataclass


@dataclass
class Usuario:
    username: str
    nombre: str
    salt: str
    password_hash: str
    activo: bool = True

    def to_public_dict(self) -> dict:
        """Devuelve los datos públicos del usuario."""
        return {
            "username": self.username,
            "nombre": self.nombre,
            "activo": self.activo,
        }

    @classmethod
    def from_dict(cls, datos: dict):
        return cls(
            username=datos["username"],
            nombre=datos["nombre"],
            salt=datos["salt"],
            password_hash=datos["password_hash"],
            activo=datos.get("activo", True),
        )
