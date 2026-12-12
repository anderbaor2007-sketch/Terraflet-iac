import json
import os
import re
from datetime import date
from decimal import Decimal

import boto3

from api import (
    ErrorApi,
    controlador,
    cuerpo_json,
    destino_de,
    es_administrador,
    exigir_obra_cercana,
    horario,
    hoy,
    responder,
    texto_requerido,
    usuario,
)
from db import consultar, parametro

sqs = boto3.client("sqs")

MEDIOS = {"tok_credito", "tok_debito", "tok_rechazado", "tok_sin_respuesta"}
CLAVE = re.compile(r"^[A-Za-z0-9-]{8,64}$")
CAMPOS = (
    "id, equipo_id, fecha_inicio, fecha_fin, monto, estado, encolada, "
    "CAST(extract(epoch FROM creado) AS bigint) AS creado_epoch"
)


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
                "vence": reserva["creado_epoch"] + int(os.environ["MINUTOS_VENCIMIENTO"]) * 60,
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
    token = datos.get("tokenPago")
    clave = texto_requerido(datos, "claveIdempotencia", 64)
    if not CLAVE.match(clave):
        raise ErrorApi(400, "claveIdempotencia inválida")
    if token is not None and token not in MEDIOS:
        raise ErrorApi(400, "Solo se acepta tarjeta de crédito o débito")
    try:
        inicio = date.fromisoformat(texto_requerido(datos, "fechaInicio", 10))
        fin = date.fromisoformat(texto_requerido(datos, "fechaFin", 10))
    except ValueError:
        raise ErrorApi(400, "Las fechas deben tener el formato AAAA-MM-DD")
    if fin < inicio or (fin - inicio).days > 180:
        raise ErrorApi(400, "El rango de fechas no es válido")
    if inicio <= hoy():
        raise ErrorApi(400, "Las reservas se hacen con al menos un día de anticipación: elige desde mañana")
    if (inicio - hoy()).days > 365:
        raise ErrorApi(400, "Solo se puede reservar con un año de anticipación como máximo")
    if datos.get("aceptaCondiciones") is not True:
        raise ErrorApi(400, "Debe aceptar los términos y condiciones de la empresa")
    lugar, latitud, longitud = destino_de(datos)

    if "empresas" in persona["grupos"]:
        raise ErrorApi(403, "Las cuentas de empresa publican equipos, no reservan")
    if es_administrador(persona):
        raise ErrorApi(403, "El administrador supervisa la plataforma y no reserva equipos")
    if datos.get("clienteCorreo"):
        raise ErrorApi(403, "Solo se reserva para la propia cuenta")

    reserva = buscar(persona["id"], clave)
    if not reserva:
        equipo = consultar(
            "SELECT e.tarifa_dia, e.unidad, e.ciudad, e.mantenimiento_desde, e.mantenimiento_hasta, m.dias_minimos, "
            "m.dias_maximos, m.hora_apertura, m.hora_cierre FROM equipos e JOIN empresas m ON m.id = e.empresa_id "
            "WHERE e.id = :equipo AND e.activo AND NOT m.suspendida",
            [parametro("equipo", equipo_id)],
        )
        if not equipo:
            raise ErrorApi(404, "El equipo no existe")
        reglas = equipo[0]
        por_horas = reglas["unidad"] == "hora"
        exigir_obra_cercana(reglas["ciudad"], latitud, longitud)
        desde, hasta = horario(datos, por_horas, inicio, fin, reglas["hora_apertura"], reglas["hora_cierre"])
        if not por_horas and not reglas["dias_minimos"] <= (fin - inicio).days + 1 <= reglas["dias_maximos"]:
            raise ErrorApi(400, f"La empresa alquila de {reglas['dias_minimos']} a {reglas['dias_maximos']} días")
        taller = reglas["mantenimiento_hasta"]
        if taller and inicio.isoformat() <= taller and fin.isoformat() >= reglas["mantenimiento_desde"]:
            raise ErrorApi(409, f"El equipo está en mantenimiento hasta el {taller}; elige fechas posteriores")
        unidades = hasta - desde if por_horas else (fin - inicio).days + 1
        maximo = Decimal(os.environ["MONTO_MAXIMO"])
        if Decimal(str(reglas["tarifa_dia"])) * unidades > maximo:
            raise ErrorApi(400, f"El monto supera el máximo de S/ {maximo} por reserva; reduzca el tiempo")
        try:
            filas = consultar(
                "INSERT INTO reservas (equipo_id, cliente_id, cliente_correo, fecha_inicio, fecha_fin, por_horas, "
                "hora_inicio, hora_fin, destino, destino_latitud, destino_longitud, monto, clave_idempotencia) "
                "SELECT id, :cliente, :correo, :inicio, :fin, :por_horas, :desde, :hasta, :destino, :latitud, "
                ":longitud, tarifa_dia * :unidades, :clave FROM equipos WHERE id = :equipo AND activo "
                f"RETURNING {CAMPOS}",
                [
                    parametro("cliente", persona["id"]),
                    parametro("correo", persona["correo"]),
                    parametro("inicio", inicio.isoformat(), "DATE"),
                    parametro("fin", fin.isoformat(), "DATE"),
                    parametro("por_horas", por_horas),
                    parametro("desde", desde),
                    parametro("hasta", hasta),
                    parametro("destino", lugar),
                    parametro("latitud", f"{latitud:.6f}", "DECIMAL"),
                    parametro("longitud", f"{longitud:.6f}", "DECIMAL"),
                    parametro("unidades", unidades),
                    parametro("clave", clave),
                    parametro("equipo", equipo_id),
                ],
            )
        except Exception as error:
            detalle = str(error)
            if "23P01" in detalle or "reservas_sin_cruce" in detalle:
                raise ErrorApi(409, "El equipo ya está reservado en ese horario")
            if "limite_vigentes" in detalle:
                raise ErrorApi(409, "Llegó al máximo de 10 reservas vigentes")
            if "limite_pendientes" in detalle:
                raise ErrorApi(409, "Ya tiene 3 reservas pendientes; espere a que se procesen")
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
    if token and not reserva["encolada"] and reserva["estado"] == "pendiente":
        encolar(reserva, persona["correo"], token)
    minutos = int(os.environ["MINUTOS_VENCIMIENTO"])
    return responder(
        202,
        {
            "id": reserva["id"],
            "estado": reserva["estado"],
            "monto": reserva["monto"],
            "vence": reserva["creado_epoch"] + minutos * 60,
            "minutosPago": minutos,
        },
    )
