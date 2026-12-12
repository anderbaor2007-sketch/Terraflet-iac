import json
import logging
import os

import boto3

from db import consultar, parametro

registro = logging.getLogger()
registro.setLevel(logging.INFO)

sqs = boto3.client("sqs")


def handler(evento, contexto):
    atascadas = consultar(
        "SELECT id FROM reservas WHERE estado = 'pendiente' AND NOT encolada "
        "AND creado < now() - make_interval(mins => CAST(:minutos AS int)) ORDER BY creado LIMIT 50",
        [parametro("minutos", int(os.environ["MINUTOS_LIMITE"]))],
    )
    for reserva in atascadas:
        sqs.send_message(
            QueueUrl=os.environ["COLA_RESULTADOS"],
            MessageBody=json.dumps(
                {"reservaId": reserva["id"], "estado": "rechazada", "referencia": "VENCIDA"}
            ),
        )
        registro.warning("reserva vencida sin encolar %s", reserva["id"])
    return {"vencidas": len(atascadas)}
