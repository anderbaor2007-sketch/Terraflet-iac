import base64
import json
import logging
import math
import os
import re
from datetime import datetime, timedelta, timezone
from decimal import Decimal

import boto3
from botocore.exceptions import ClientError

registro = logging.getLogger()
registro.setLevel(logging.INFO)

tabla = boto3.resource("dynamodb").Table(os.environ.get("TABLA", "telemetria"))
sns = boto3.client("sns")

IDENTIFICADOR = re.compile(r"^[A-Za-z0-9_-]{1,64}$")
FORMATO = "%Y-%m-%dT%H:%M:%SZ"
ULTIMA = "ULTIMA"


def numero(datos, campo, minimo, maximo):
    valor = datos.get(campo)
    if isinstance(valor, bool) or not isinstance(valor, (int, float)) or not minimo <= valor <= maximo:
        raise ValueError(f"{campo} inválido")
    return float(valor)


def normalizar(datos):
    equipo = datos.get("equipoId")
    empresa = datos.get("empresaId")
    if not all(isinstance(v, str) and IDENTIFICADOR.match(v) for v in (equipo, empresa)):
        raise ValueError("identificadores inválidos")
    latitud = numero(datos, "latitud", -90, 90)
    longitud = numero(datos, "longitud", -180, 180)
    if latitud == 0 and longitud == 0:
        raise ValueError("coordenadas imposibles")
    marca = datetime.fromisoformat(str(datos.get("timestamp")).replace("Z", "+00:00"))
    if marca.tzinfo is None or marca > datetime.now(timezone.utc) + timedelta(minutes=5):
        raise ValueError("marca de tiempo inválida")
    return {
        "equipoId": equipo,
        "empresaId": empresa,
        "latitud": latitud,
        "longitud": longitud,
        "velocidad": numero(datos, "velocidad", 0, 200),
        "motor": str(datos.get("motor", "desconocido"))[:20],
        "marca": marca.astimezone(timezone.utc),
    }


def distancia_km(latitud_a, longitud_a, latitud_b, longitud_b):
    a, b = math.radians(latitud_a), math.radians(latitud_b)
    seno_latitud = math.sin((b - a) / 2) ** 2
    seno_longitud = math.sin(math.radians(longitud_b - longitud_a) / 2) ** 2
    return 12742 * math.asin(math.sqrt(seno_latitud + math.cos(a) * math.cos(b) * seno_longitud))


def fuera_de_geocerca(lectura):
    return distancia_km(
        float(os.environ["GEOCERCA_LATITUD"]),
        float(os.environ["GEOCERCA_LONGITUD"]),
        lectura["latitud"],
        lectura["longitud"],
    ) > float(os.environ["GEOCERCA_RADIO_KM"])


def alertar(lectura, motivo):
    sns.publish(
        TopicArn=os.environ["TEMA_ALERTAS"],
        Message=json.dumps(
            {
                "destinatario": os.environ["CORREO_ALERTAS"],
                "asunto": f"TerraFleet: alerta del equipo {lectura['equipoId']}",
                "texto": (
                    f"{motivo}\nEquipo: {lectura['equipoId']}\nEmpresa: {lectura['empresaId']}\n"
                    f"Posición: {lectura['latitud']}, {lectura['longitud']}\n"
                    f"Fecha: {lectura['marca'].strftime(FORMATO)}"
                ),
            }
        ),
    )


def guardar(item, **opciones):
    try:
        tabla.put_item(Item=item, **opciones)
    except ClientError as error:
        if error.response["Error"]["Code"] != "ConditionalCheckFailedException":
            raise


def procesar(lectura):
    marca = lectura["marca"].strftime(FORMATO)
    anterior = tabla.get_item(
        Key={"equipoId": lectura["equipoId"], "timestamp": ULTIMA}, ConsistentRead=True
    ).get("Item")
    es_reciente = not anterior or marca > anterior["marca"]
    fuera = fuera_de_geocerca(lectura)
    if es_reciente:
        if fuera and not (anterior and anterior.get("fueraGeocerca")):
            alertar(lectura, "El equipo salió de la geocerca")
        if anterior:
            previa = datetime.strptime(anterior["marca"], FORMATO).replace(tzinfo=timezone.utc)
            silencio = (lectura["marca"] - previa).total_seconds()
            if silencio > int(os.environ["SEGUNDOS_SIN_SENAL"]):
                alertar(lectura, f"El equipo estuvo sin señal durante {int(silencio)} segundos")
    medidas = {
        campo: Decimal(str(lectura[campo])) for campo in ("latitud", "longitud", "velocidad")
    }
    caducidad = int(lectura["marca"].timestamp()) + int(os.environ["DIAS_RETENCION"]) * 86400
    guardar(
        {
            "equipoId": lectura["equipoId"],
            "timestamp": marca,
            "empresaId": lectura["empresaId"],
            "motor": lectura["motor"],
            "ttl": caducidad,
            **medidas,
        },
        ConditionExpression="attribute_not_exists(equipoId)",
    )
    if es_reciente:
        guardar(
            {
                "equipoId": lectura["equipoId"],
                "timestamp": ULTIMA,
                "marca": marca,
                "empresa": lectura["empresaId"],
                "motor": lectura["motor"],
                "fueraGeocerca": fuera,
                **medidas,
            },
            ConditionExpression="attribute_not_exists(equipoId) OR marca < :marca",
            ExpressionAttributeValues={":marca": marca},
        )


def handler(evento, contexto):
    for entrada in evento["Records"]:
        secuencia = entrada["kinesis"]["sequenceNumber"]
        try:
            lectura = normalizar(json.loads(base64.b64decode(entrada["kinesis"]["data"])))
        except (ValueError, TypeError, AttributeError) as error:
            registro.warning("lectura descartada %s: %s", secuencia, error)
            continue
        try:
            procesar(lectura)
        except Exception:
            registro.exception("lectura pendiente %s", secuencia)
            return {"batchItemFailures": [{"itemIdentifier": secuencia}]}
    return {"batchItemFailures": []}
