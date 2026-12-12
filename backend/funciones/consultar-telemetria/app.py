import os
from datetime import datetime, timedelta, timezone

import boto3
from boto3.dynamodb.conditions import Key

from api import ErrorApi, consulta, controlador, es_administrador, es_empresa, id_de_ruta, responder, usuario
from db import consultar, parametro

tabla = boto3.resource("dynamodb").Table(os.environ.get("TABLA", "telemetria"))

FORMATO = "%Y-%m-%dT%H:%M:%SZ"


def autorizar(persona, equipo_id):
    if es_administrador(persona):
        return
    equipo = consultar("SELECT empresa_id FROM equipos WHERE id = :id", [parametro("id", equipo_id)])
    if equipo and es_empresa(persona) and equipo[0]["empresa_id"] == persona["empresa_id"]:
        return
    alquiler = consultar(
        "SELECT 1 AS vigente FROM reservas WHERE equipo_id = :id AND cliente_id = :cliente "
        "AND estado = 'confirmada' AND CAST(now() AT TIME ZONE 'America/Lima' AS date) "
        "BETWEEN fecha_inicio AND fecha_fin",
        [parametro("id", equipo_id), parametro("cliente", persona["id"])],
    )
    if not alquiler:
        raise ErrorApi(403, "No tiene permiso para ver este equipo")


def punto(item, marca):
    return {
        "timestamp": marca,
        "latitud": float(item["latitud"]),
        "longitud": float(item["longitud"]),
        "velocidad": float(item["velocidad"]),
        "motor": item.get("motor"),
    }


def leer_marca(texto, defecto):
    if not texto:
        return defecto
    try:
        marca = datetime.fromisoformat(texto.replace("Z", "+00:00"))
    except ValueError:
        raise ErrorApi(400, "Las fechas deben usar el formato ISO 8601")
    if marca.tzinfo is None:
        marca = marca.replace(tzinfo=timezone.utc)
    return marca.astimezone(timezone.utc)


def ultima(equipo_id):
    item = tabla.get_item(Key={"equipoId": equipo_id, "timestamp": "ULTIMA"}).get("Item")
    if not item:
        raise ErrorApi(404, "El equipo aún no envía telemetría")
    obra = consultar(
        "SELECT destino, destino_latitud, destino_longitud FROM reservas WHERE equipo_id = :id "
        "AND estado = 'confirmada' AND destino_latitud IS NOT NULL "
        "AND CAST(now() AT TIME ZONE 'America/Lima' AS date) BETWEEN fecha_inicio AND fecha_fin "
        "ORDER BY fecha_inicio LIMIT 1",
        [parametro("id", equipo_id)],
    )
    destino = (
        {"nombre": obra[0]["destino"], "latitud": float(obra[0]["destino_latitud"]), "longitud": float(obra[0]["destino_longitud"])}
        if obra
        else None
    )
    return responder(
        200,
        {
            "equipoId": equipo_id,
            **punto(item, item["marca"]),
            "fueraGeocerca": item.get("fueraGeocerca", False),
            "ciudad": item.get("ciudad"),
            "distanciaKm": float(item.get("distanciaKm", 0)),
            "sinSenal": item.get("sinSenal", False),
            "fase": item.get("fase", "empresa"),
            "eventos": item.get("eventos", []),
            "destino": destino,
        },
    )


def ruta(equipo_id, filtros):
    hasta = leer_marca(filtros.get("hasta"), datetime.now(timezone.utc))
    desde = leer_marca(filtros.get("desde"), hasta - timedelta(hours=24))
    if not timedelta(0) <= hasta - desde <= timedelta(hours=24):
        raise ErrorApi(400, "La ruta admite periodos de hasta 24 horas")
    opciones = {
        "KeyConditionExpression": Key("equipoId").eq(equipo_id)
        & Key("timestamp").between(desde.strftime(FORMATO), hasta.strftime(FORMATO))
    }
    puntos = []
    while True:
        pagina = tabla.query(**opciones)
        puntos += [punto(item, item["timestamp"]) for item in pagina["Items"]]
        if "LastEvaluatedKey" not in pagina or len(puntos) >= 9000:
            break
        opciones["ExclusiveStartKey"] = pagina["LastEvaluatedKey"]
    return responder(200, {"equipoId": equipo_id, "puntos": puntos})


@controlador
def handler(evento, contexto):
    equipo_id = id_de_ruta(evento)
    autorizar(usuario(evento), equipo_id)
    if evento.get("resource", "").endswith("/ultima"):
        return ultima(equipo_id)
    return ruta(equipo_id, consulta(evento))
