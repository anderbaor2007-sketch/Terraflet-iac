import json
import logging
import os

import boto3

registro = logging.getLogger()
registro.setLevel(logging.INFO)

correo = boto3.client("sesv2")


def handler(evento, contexto):
    fallidos = []
    for mensaje in evento["Records"]:
        try:
            aviso = json.loads(mensaje["body"])
            correo.send_email(
                FromEmailAddress=os.environ["REMITENTE"],
                Destination={"ToAddresses": [aviso["destinatario"]]},
                Content={
                    "Simple": {
                        "Subject": {"Data": aviso["asunto"], "Charset": "UTF-8"},
                        "Body": {"Text": {"Data": aviso["texto"], "Charset": "UTF-8"}},
                    }
                },
            )
        except Exception:
            registro.exception("correo pendiente %s", mensaje["messageId"])
            fallidos.append({"itemIdentifier": mensaje["messageId"]})
    return {"batchItemFailures": fallidos}
