import json
import logging
import os
from datetime import datetime, timezone

import boto3
from boto3.dynamodb.conditions import Key
from botocore.exceptions import ClientError

registro = logging.getLogger()
registro.setLevel(logging.INFO)

tabla = boto3.resource("dynamodb").Table(os.environ.get("TABLA", "telemetria"))
sns = boto3.client("sns")

FORMATO = "%Y-%m-%dT%H:%M:%SZ"


def equipos_registrados():
    opciones = {"KeyConditionExpression": Key("equipoId").eq("#REGISTRO")}
    while True:
        pagina = tabla.query(**opciones)
        yield from pagina["Items"]
        if "LastEvaluatedKey" not in pagina:
            return
        opciones["ExclusiveStartKey"] = pagina["LastEvaluatedKey"]


def revisar(equipo_id, empresa_id, ahora):
    ultima = tabla.get_item(Key={"equipoId": equipo_id, "timestamp": "ULTIMA"}).get("Item")
    if not ultima or ultima.get("sinSenal"):
        return False
    marca = datetime.strptime(ultima["marca"], FORMATO).replace(tzinfo=timezone.utc)
    silencio = int((ahora - marca).total_seconds())
    if silencio <= int(os.environ["SEGUNDOS_SIN_SENAL"]):
        return False
    sns.publish(
        TopicArn=os.environ["TEMA_ALERTAS"],
        Message=json.dumps(
            {
                "destinatario": os.environ["CORREO_ALERTAS"],
                "asunto": f"TerraFleet: equipo {equipo_id} sin señal",
                "texto": (
                    f"El equipo no envía datos desde hace {silencio} segundos\n"
                    f"Equipo: {equipo_id}\nEmpresa: {empresa_id}\n"
                    f"Última posición: {ultima['latitud']}, {ultima['longitud']}\n"
                    f"Última señal: {ultima['marca']}"
                ),
            }
        ),
    )
    try:
        tabla.update_item(
            Key={"equipoId": equipo_id, "timestamp": "ULTIMA"},
            UpdateExpression="SET sinSenal = :si",
            ConditionExpression="marca = :marca",
            ExpressionAttributeValues={":si": True, ":marca": ultima["marca"]},
        )
    except ClientError as error:
        if error.response["Error"]["Code"] != "ConditionalCheckFailedException":
            raise
    return True


def handler(evento, contexto):
    ahora = datetime.now(timezone.utc)
    alertas = sum(
        revisar(equipo["timestamp"], equipo["empresa"], ahora) for equipo in equipos_registrados()
    )
    registro.info("alertas de falta de señal: %s", alertas)
    return {"alertas": alertas}
