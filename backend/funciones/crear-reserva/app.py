import json
import os
import re
from datetime import date

import boto3

from api import ErrorApi, controlador, cuerpo_json, responder, texto_requerido, usuario
from db import consultar, parametro

sqs = boto3.client("sqs")

CLAVE = re.compile(r"^[A-Za-z0-9-]{8,64}$")
CAMPOS = "id, equipo_id, fecha_inicio, fecha_fin, monto, estado, encolada"


def buscar(cliente_id, clave):
    filas = consultar(
        f"SELECT {CAMPOS} FROM reservas WHERE cliente_id = :cliente AND clave_idempotencia = :clave",
        [parametro("cliente", cliente_id), parametro("clave", clave)],
    )
    return filas[0] if filas else None


def encolar(reserva, correo, token):
    sqs.send_message(
        QueueUrl=os.environ["COLA_RESERVAS"],
        MessageBody=json.dumps(
            {
                "reservaId": reserva["id"],
                "monto": str(reserva["monto"]),
                "correo": correo,
                "tokenPago": token,
            }
        ),
    )
    consultar("UPDATE reservas SET encolada = TRUE WHERE id = :id", [parametro("id", reserva["id"], "UUID")])


@controlador
def handler(evento, contexto):
    persona = usuario(evento)
    if not persona["id"] or not persona["correo"]:
        raise ErrorApi(401, "Sesión inválida")
    datos = cuerpo_json(evento)
    equipo_id = texto_requerido(datos, "equipoId", 64)
    token = texto_requerido(datos, "tokenPago", 200)
    clave = texto_requerido(datos, "claveIdempotencia", 64)
    if not CLAVE.match(clave):
        raise ErrorApi(400, "claveIdempotencia inválida")
    try:
        inicio = date.fromisoformat(texto_requerido(datos, "fechaInicio", 10))
        fin = date.fromisoformat(texto_requerido(datos, "fechaFin", 10))
    except ValueError:
        raise ErrorApi(400, "Las fechas deben tener el formato AAAA-MM-DD")
    if inicio < date.today() or fin < inicio or (fin - inicio).days > 180:
        raise ErrorApi(400, "El rango de fechas no es válido")

    reserva = buscar(persona["id"], clave)
    if not reserva:
        try:
            filas = consultar(
                "INSERT INTO reservas (equipo_id, cliente_id, cliente_correo, fecha_inicio, fecha_fin, "
                "monto, clave_idempotencia) SELECT id, :cliente, :correo, :inicio, :fin, "
                "tarifa_dia * :dias, :clave FROM equipos WHERE id = :equipo AND activo "
                f"RETURNING {CAMPOS}",
                [
                    parametro("cliente", persona["id"]),
                    parametro("correo", persona["correo"]),
                    parametro("inicio", inicio.isoformat(), "DATE"),
                    parametro("fin", fin.isoformat(), "DATE"),
                    parametro("dias", (fin - inicio).days + 1),
                    parametro("clave", clave),
                    parametro("equipo", equipo_id),
                ],
            )
        except Exception as error:
            detalle = str(error)
            if "23P01" in detalle or "reservas_sin_cruce" in detalle:
                raise ErrorApi(409, "El equipo ya está reservado en esas fechas")
            reserva = buscar(persona["id"], clave)
            if not reserva:
                raise
        else:
            if not filas:
                raise ErrorApi(404, "El equipo no existe")
            reserva = filas[0]

    if (reserva["equipo_id"], reserva["fecha_inicio"], reserva["fecha_fin"]) != (
        equipo_id,
        inicio.isoformat(),
        fin.isoformat(),
    ):
        raise ErrorApi(409, "La claveIdempotencia ya se usó en otra solicitud")
    if not reserva["encolada"] and reserva["estado"] == "pendiente":
        encolar(reserva, persona["correo"], token)
    return responder(
        202, {"id": reserva["id"], "estado": reserva["estado"], "monto": reserva["monto"]}
    )
