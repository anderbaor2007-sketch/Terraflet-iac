import json
import os

import boto3
from botocore.config import Config

cliente = boto3.client(
    "rds-data",
    config=Config(connect_timeout=2, read_timeout=4, retries={"max_attempts": 1}),
)


def parametro(nombre, valor, tipo=None):
    if valor is None:
        campo = {"isNull": True}
    elif isinstance(valor, bool):
        campo = {"booleanValue": valor}
    elif isinstance(valor, int):
        campo = {"longValue": valor}
    elif isinstance(valor, float):
        campo = {"doubleValue": valor}
    else:
        campo = {"stringValue": str(valor)}
    resultado = {"name": nombre, "value": campo}
    if tipo:
        resultado["typeHint"] = tipo
    return resultado


def consultar(sql, parametros=None):
    respuesta = cliente.execute_statement(
        resourceArn=os.environ["DB_CLUSTER_ARN"],
        secretArn=os.environ["DB_SECRET_ARN"],
        database=os.environ["DB_NAME"],
        sql=sql,
        parameters=parametros or [],
        formatRecordsAs="JSON",
    )
    return json.loads(respuesta.get("formattedRecords") or "[]")
