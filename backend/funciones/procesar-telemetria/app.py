import base64
import json
import logging
import math
import os
import re
import time
from datetime import datetime, timedelta, timezone
from decimal import Decimal

import boto3
from botocore.exceptions import ClientError

from db import consultar, parametro

registro = logging.getLogger()
registro.setLevel(logging.INFO)

tabla = boto3.resource("dynamodb").Table(os.environ.get("TABLA", "telemetria"))
sns = boto3.client("sns")

IDENTIFICADOR = re.compile(r"^[A-Za-z0-9_-]{1,64}$")
FORMATO = "%Y-%m-%dT%H:%M:%SZ"
ULTIMA = "ULTIMA"
REGISTRO = "#REGISTRO"
CIUDAD = "#CIUDAD"

conocidos = {}
alquileres = {}
EVENTOS = {
    "salida": "El equipo salió de la empresa",
    "llegada": "El equipo llegó a la obra",
    "retorno": "El equipo volvió a la empresa",
}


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
    if marca < datetime.now(timezone.utc) - timedelta(hours=48):
        raise ValueError("lectura demasiado antigua")
    if datos.get("motor") not in ("encendido", "apagado"):
        raise ValueError("estado de motor inválido")
    return {
        "equipoId": equipo,
        "empresaId": empresa,
        "latitud": latitud,
        "longitud": longitud,
        "velocidad": numero(datos, "velocidad", 0, 200),
        "motor": datos["motor"],
        "marca": marca.astimezone(timezone.utc),
    }


def registrado(equipo):
    dato, vence = conocidos.get(equipo, (None, 0))
    if time.monotonic() < vence:
        return dato
    dato = tabla.get_item(Key={"equipoId": REGISTRO, "timestamp": equipo}).get("Item")
    if dato:
        cambio = tabla.get_item(Key={"equipoId": CIUDAD, "timestamp": equipo}).get("Item")
        if cambio:
            dato = {**dato, "ciudad": cambio["ciudad"]}
    conocidos[equipo] = (dato, time.monotonic() + 60)
    return dato


def distancia_km(latitud_a, longitud_a, latitud_b, longitud_b):
    a, b = math.radians(latitud_a), math.radians(latitud_b)
    seno_latitud = math.sin((b - a) / 2) ** 2
    seno_longitud = math.sin(math.radians(longitud_b - longitud_a) / 2) ** 2
    return 12742 * math.asin(math.sqrt(seno_latitud + math.cos(a) * math.cos(b) * seno_longitud))


def distancia_registrada(lectura, ciudad):
    zona = json.loads(os.environ["GEOCERCAS"])[ciudad]
    return distancia_km(zona["latitud"], zona["longitud"], lectura["latitud"], lectura["longitud"])


def alquiler(equipo):
    dato, vence = alquileres.get(equipo, (None, 0))
    if time.monotonic() < vence:
        return dato
    filas = consultar(
        "SELECT m.correo, r.id AS reserva, r.destino, r.destino_latitud, r.destino_longitud "
        "FROM equipos e JOIN empresas m ON m.id = e.empresa_id LEFT JOIN LATERAL ("
        "SELECT id, destino, destino_latitud, destino_longitud FROM reservas WHERE equipo_id = e.id "
        "AND estado = 'confirmada' AND destino_latitud IS NOT NULL "
        "AND CAST(now() AT TIME ZONE 'America/Lima' AS date) BETWEEN fecha_inicio AND fecha_fin "
        "ORDER BY fecha_inicio LIMIT 1) r ON TRUE WHERE e.id = :id",
        [parametro("id", equipo)],
    )
    dato = filas[0] if filas else {}
    alquileres[equipo] = (dato, time.monotonic() + 60)
    return dato


def nueva_fase(anterior, en_empresa, en_obra):
    if en_empresa:
        return "empresa", ["retorno"] if anterior in ("en_camino", "en_obra", "regresando") else []
    if en_obra:
        if anterior == "en_obra":
            return "en_obra", []
        return "en_obra", ["salida", "llegada"] if anterior == "empresa" else ["llegada"]
    if anterior == "empresa":
        return "en_camino", ["salida"]
    return ("regresando" if anterior == "en_obra" else anterior), []


def alertar(lectura, motivo, destinatario=None):
    sns.publish(
        TopicArn=os.environ["TEMA_ALERTAS"],
        Message=json.dumps(
            {
                "destinatario": destinatario or os.environ["CORREO_ALERTAS"],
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


def procesar(lectura, ciudad):
    marca = lectura["marca"].strftime(FORMATO)
    anterior = tabla.get_item(
        Key={"equipoId": lectura["equipoId"], "timestamp": ULTIMA}, ConsistentRead=True
    ).get("Item")
    es_reciente = not anterior or marca > anterior["marca"]
    distancia = distancia_registrada(lectura, ciudad)
    radio = float(os.environ["RADIO_BASE_KM"])
    contrato = alquiler(lectura["equipoId"])
    correo = contrato.get("correo")
    obra = None
    if contrato.get("reserva"):
        obra = distancia_km(
            float(contrato["destino_latitud"]), float(contrato["destino_longitud"]), lectura["latitud"], lectura["longitud"]
        )
    previa_fase = (anterior or {}).get("fase", "empresa")
    fase, sucesos = nueva_fase(previa_fase, distancia <= radio, obra is not None and obra <= radio)
    fuera = fase != "empresa" and obra is None
    eventos = list((anterior or {}).get("eventos", []))
    if es_reciente:
        for suceso in sucesos:
            texto = EVENTOS[suceso]
            if obra is not None and suceso != "retorno":
                texto += f" (obra: {contrato['destino']})"
            elif obra is None and suceso == "salida":
                texto += " sin un alquiler vigente"
            eventos.append({"tipo": suceso, "texto": texto, "marca": marca})
            alertar(lectura, texto, correo)
        if fuera and "salida" not in sucesos and not (anterior and anterior.get("fueraGeocerca")):
            alertar(lectura, f"El equipo está fuera de la empresa sin un alquiler vigente, a {distancia:.1f} km", correo)
        if anterior:
            previa = datetime.strptime(anterior["marca"], FORMATO).replace(tzinfo=timezone.utc)
            silencio = (lectura["marca"] - previa).total_seconds()
            if silencio > int(os.environ["SEGUNDOS_SIN_SENAL"]):
                alertar(lectura, f"El equipo recuperó la señal tras {int(silencio)} segundos sin reportar", correo)
            salto = distancia_km(
                float(anterior["latitud"]), float(anterior["longitud"]), lectura["latitud"], lectura["longitud"]
            )
            if salto > 1 and salto * 3600 > 200 * silencio:
                alertar(lectura, f"Salto imposible de {salto:.0f} km en {int(silencio)} segundos: revisar el GPS", correo)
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
                "ciudad": ciudad,
                "distanciaKm": Decimal(str(round(distancia, 1))),
                "fase": fase,
                "eventos": eventos[-10:],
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
            dato = registrado(lectura["equipoId"])
            if not dato or dato["empresa"] != lectura["empresaId"]:
                registro.warning("lectura rechazada %s: equipo o empresa no registrados", secuencia)
                continue
            procesar(lectura, dato["ciudad"])
        except Exception:
            registro.exception("lectura pendiente %s", secuencia)
            return {"batchItemFailures": [{"itemIdentifier": secuencia}]}
    return {"batchItemFailures": []}
