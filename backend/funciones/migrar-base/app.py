import json
import os
import time

import boto3

datos = boto3.client("rds-data")
secretos = boto3.client("secretsmanager")


def ejecutar(sql):
    for intento in range(12):
        try:
            return datos.execute_statement(
                resourceArn=os.environ["DB_CLUSTER_ARN"],
                secretArn=os.environ["DB_SECRET_ARN"],
                database=os.environ["DB_NAME"],
                sql=sql,
            )
        except (
            datos.exceptions.AccessDeniedException,
            datos.exceptions.DatabaseResumingException,
            datos.exceptions.ForbiddenException,
            datos.exceptions.ServiceUnavailableError,
        ):
            if intento == 11:
                raise
            time.sleep(10)


def sentencias(archivo):
    with open(os.path.join(os.path.dirname(__file__), archivo), encoding="utf-8") as origen:
        contenido = origen.read().replace("\r\n", "\n")
    contenido = contenido.replace("{{CORREO_EMPRESA}}", os.environ["CORREO_EMPRESA"])
    return [s.strip().rstrip(";") for s in contenido.split(";\n") if s.strip()]


def crear_usuario(secreto_arn):
    secreto = json.loads(secretos.get_secret_value(SecretId=secreto_arn)["SecretString"])
    nombre, clave = secreto["username"], secreto["password"]
    if not ejecutar(f"SELECT 1 FROM pg_roles WHERE rolname = '{nombre}'").get("records"):
        ejecutar(f"CREATE ROLE {nombre} LOGIN")
    ejecutar(f"ALTER ROLE {nombre} WITH PASSWORD '{clave}'")


def handler(evento, contexto):
    for sentencia in sentencias("schema.sql"):
        ejecutar(sentencia)
    crear_usuario(os.environ["SECRETO_LECTURA"])
    crear_usuario(os.environ["SECRETO_ESCRITURA"])
    for archivo in ("permisos.sql", "seed.sql"):
        for sentencia in sentencias(archivo):
            ejecutar(sentencia)
    return {"estado": "ok"}
