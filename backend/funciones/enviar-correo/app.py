import json
import logging
import os

import boto3

from db import consultar, parametro

registro = logging.getLogger()
registro.setLevel(logging.INFO)

correo = boto3.client("sesv2")


def guardar(aviso, origen):
    asunto = aviso["asunto"].removeprefix("TerraFleet: ")
    texto = " · ".join(linea for linea in aviso["texto"].splitlines() if linea.strip())
    try:
        consultar(
            "INSERT INTO notificaciones (tipo, destinatario, texto, origen) VALUES ('aviso', lower(:destinatario), :texto, :origen) "
            "ON CONFLICT (origen) DO NOTHING",
            [
                parametro("destinatario", aviso["destinatario"]),
                parametro("texto", f"{asunto[:1].upper()}{asunto[1:]}: {texto}"[:600]),
                parametro("origen", origen),
            ],
        )
    except Exception:
        registro.exception("no se guardó la notificación %s", origen)


def handler(evento, contexto):
    fallidos = []
    for mensaje in evento["Records"]:
        try:
            aviso = json.loads(mensaje["body"])
            guardar(aviso, mensaje["messageId"])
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
