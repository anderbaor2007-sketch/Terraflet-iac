import json
import logging
import os
import time
import urllib.error
import urllib.request
from decimal import Decimal

import boto3

registro = logging.getLogger()
registro.setLevel(logging.INFO)

sqs = boto3.client("sqs")
secretos = boto3.client("secretsmanager")


def credencial():
    return secretos.get_secret_value(SecretId=os.environ["SECRETO_PASARELA"])["SecretString"]


def cobrar(pedido):
    url = os.environ.get("PASARELA_URL", "")
    clave = credencial()
    if time.time() > pedido.get("vence", float("inf")):
        return False, "VENCIDA"
    if not url:
        if pedido["tokenPago"] == "tok_sin_respuesta":
            raise TimeoutError("la pasarela no responde")
        aprobado = pedido["tokenPago"] != "tok_rechazado"
        return aprobado, f"SIM-{pedido['reservaId']}"
    solicitud = urllib.request.Request(
        url,
        data=json.dumps(
            {
                "amount": int(Decimal(pedido["monto"]) * 100),
                "currency_code": "PEN",
                "email": pedido["correo"],
                "source_id": pedido["tokenPago"],
                "metadata": {"reservaId": pedido["reservaId"]},
            }
        ).encode(),
        headers={
            "Authorization": f"Bearer {clave}",
            "Content-Type": "application/json",
            "Idempotency-Key": pedido["reservaId"],
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(solicitud, timeout=15) as respuesta:
            return True, str(json.load(respuesta).get("id", ""))
    except urllib.error.HTTPError as error:
        if error.code in (400, 402):
            return False, f"HTTP-{error.code}"
        raise


def handler(evento, contexto):
    fallidos = []
    for mensaje in evento["Records"]:
        try:
            pedido = json.loads(mensaje["body"])
            aprobado, referencia = cobrar(pedido)
            sqs.send_message(
                QueueUrl=os.environ["COLA_RESULTADOS"],
                MessageBody=json.dumps(
                    {
                        "reservaId": pedido["reservaId"],
                        "estado": "confirmada" if aprobado else "rechazada",
                        "referencia": referencia,
                    }
                ),
            )
        except Exception:
            registro.exception("cobro pendiente %s", mensaje["messageId"])
            fallidos.append({"itemIdentifier": mensaje["messageId"]})
    return {"batchItemFailures": fallidos}
