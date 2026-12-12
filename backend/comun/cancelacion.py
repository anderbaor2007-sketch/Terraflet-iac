import json
import os

import boto3

from db import consultar, parametro

sqs = boto3.client("sqs")

MOTIVOS_RESERVA = {
    "falla_equipo": "Falla o daño del equipo que impide entregarlo",
    "fuerza_mayor": "Caso fortuito o fuerza mayor (desastre natural, emergencia, paralización)",
    "fraude": "Pago irregular o sospecha de fraude",
    "incumplimiento": "Incumplimiento grave de los términos por el cliente o la empresa",
    "autoridad": "Orden de una autoridad competente",
}


def notificar(destinatario, asunto, texto):
    sqs.send_message(
        QueueUrl=os.environ["COLA_NOTIFICACIONES"],
        MessageBody=json.dumps({"destinatario": destinatario, "asunto": f"TerraFleet: {asunto}", "texto": texto}),
    )


def cancelar_reserva(reserva_id, autor, motivo):
    filas = consultar(
        "UPDATE reservas r SET estado = 'cancelada', aviso_publicado = TRUE, modificado_por = :autor, "
        "modificado = now(), motivo_cancelacion = :motivo, "
        "reembolso = CASE WHEN r.estado = 'confirmada' THEN r.monto END, "
        "reembolso_referencia = CASE WHEN r.estado = 'confirmada' THEN 'REEMB-' || COALESCE(r.referencia_pago, r.id::text) END "
        "FROM equipos e JOIN empresas m ON m.id = e.empresa_id "
        "WHERE r.id = :id AND e.id = r.equipo_id AND r.estado IN ('pendiente', 'confirmada') "
        "RETURNING r.id, r.reembolso, r.cliente_correo, e.nombre AS equipo, m.correo AS empresa_correo",
        [parametro("id", reserva_id, "UUID"), parametro("autor", autor), parametro("motivo", motivo)],
    )
    if not filas:
        return None
    fila = filas[0]
    devolucion = (
        f"\nSe devolvió S/ {fila['reembolso']} a la tarjeta con la que pagó."
        if fila["reembolso"]
        else "\nNo se había realizado ningún cobro."
    )
    texto = f"Reserva {fila['id']}\nEquipo: {fila['equipo']}\nMotivo: {motivo}\nLas fechas quedaron libres."
    notificar(fila["cliente_correo"], "reserva cancelada", texto + devolucion)
    notificar(fila["empresa_correo"], "reserva cancelada", texto)
    return fila
