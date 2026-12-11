import json
import logging
import os

import boto3

from db import consultar, parametro

registro = logging.getLogger()
registro.setLevel(logging.INFO)

sqs = boto3.client("sqs")


def anular(reserva, resultado, identificador):
    if (reserva["referencia_pago"] or "").startswith("ANULADO-"):
        return
    sqs.send_message(
        QueueUrl=os.environ["COLA_NOTIFICACIONES"],
        MessageBody=json.dumps(
            {
                "destinatario": reserva["cliente_correo"],
                "asunto": "TerraFleet: cobro anulado",
                "texto": (
                    f"Reserva {resultado['reservaId']}\nEl cobro de S/ {reserva['monto']} se anuló "
                    "porque la reserva ya no estaba vigente"
                ),
            }
        ),
    )
    consultar(
        "UPDATE reservas SET referencia_pago = :referencia WHERE id = :id",
        [identificador, parametro("referencia", f"ANULADO-{resultado['referencia']}")],
    )
    registro.warning("cobro anulado %s", resultado["reservaId"])


def confirmar(resultado):
    if resultado["estado"] not in ("confirmada", "rechazada"):
        raise ValueError("estado no reconocido")
    identificador = parametro("id", resultado["reservaId"], "UUID")
    consultar(
        "UPDATE reservas SET estado = :estado, referencia_pago = :referencia "
        "WHERE id = :id AND estado = 'pendiente'",
        [identificador, parametro("estado", resultado["estado"]), parametro("referencia", resultado["referencia"])],
    )
    filas = consultar(
        "SELECT r.estado, r.cliente_correo, r.fecha_inicio, r.fecha_fin, r.por_horas, r.hora_inicio, r.hora_fin, "
        "r.destino, r.monto, r.aviso_publicado, r.referencia_pago, "
        "e.nombre AS equipo, m.correo AS empresa_correo FROM reservas r "
        "JOIN equipos e ON e.id = r.equipo_id JOIN empresas m ON m.id = e.empresa_id WHERE r.id = :id",
        [identificador],
    )
    if not filas:
        registro.warning("reserva inexistente %s", resultado["reservaId"])
        return
    reserva = filas[0]
    if resultado["estado"] == "confirmada" and reserva["estado"] in ("rechazada", "cancelada"):
        anular(reserva, resultado, identificador)
        return
    if reserva["aviso_publicado"]:
        return
    asunto = f"TerraFleet: reserva {reserva['estado']}"
    texto = (
        f"Reserva {resultado['reservaId']}\nEquipo: {reserva['equipo']}\n"
        + (
            f"El {reserva['fecha_inicio']} de {reserva['hora_inicio']:02d}:00 a {reserva['hora_fin']:02d}:00\n"
            if reserva["por_horas"]
            else f"Del {reserva['fecha_inicio']} al {reserva['fecha_fin']}\n"
        )
        + (f"Obra: {reserva['destino']}\n" if reserva["destino"] else "")
        + f"Monto: S/ {reserva['monto']}\nEstado: {reserva['estado']}"
    )
    if reserva["estado"] == "rechazada" and resultado["referencia"] == "VENCIDA":
        texto += "\nMotivo: no se pagó dentro de los 15 minutos siguientes a la reserva y las fechas quedaron libres"
    for destinatario in (reserva["cliente_correo"], reserva["empresa_correo"]):
        sqs.send_message(
            QueueUrl=os.environ["COLA_NOTIFICACIONES"],
            MessageBody=json.dumps({"destinatario": destinatario, "asunto": asunto, "texto": texto}),
        )
    consultar("UPDATE reservas SET aviso_publicado = TRUE WHERE id = :id", [identificador])


def handler(evento, contexto):
    fallidos = []
    for mensaje in evento["Records"]:
        try:
            confirmar(json.loads(mensaje["body"]))
        except Exception:
            registro.exception("confirmación pendiente %s", mensaje["messageId"])
            fallidos.append({"itemIdentifier": mensaje["messageId"]})
    return {"batchItemFailures": fallidos}
