import os

import boto3
from botocore.config import Config

from api import ErrorApi, controlador, cuerpo_json, es_administrador, es_empresa, id_de_ruta, responder, usuario
from db import consultar, parametro

TIPOS = {"image/jpeg", "image/png", "image/webp"}
MAXIMO = 5 * 1024 * 1024
MAXIMO_PDF = 10 * 1024 * 1024

region = os.environ["AWS_REGION"]
s3 = boto3.client(
    "s3",
    region_name=region,
    endpoint_url=f"https://s3.{region}.amazonaws.com",
    config=Config(signature_version="s3v4", s3={"addressing_style": "virtual"}),
)


def firmar(llave, tipo, maximo):
    destino = s3.generate_presigned_post(
        Bucket=os.environ["BUCKET_FOTOS"],
        Key=llave,
        Fields={"Content-Type": tipo, "Cache-Control": "no-cache"},
        Conditions=[
            {"Content-Type": tipo},
            {"Cache-Control": "no-cache"},
            ["content-length-range", 1, maximo],
        ],
        ExpiresIn=300,
    )
    return responder(200, {"url": destino["url"], "campos": destino["fields"], "maximoBytes": maximo})


def subir_terminos(persona, empresa_id, evento):
    if not (es_empresa(persona) or es_administrador(persona)):
        raise ErrorApi(403, "Solo una empresa propietaria puede cargar sus términos")
    if not es_administrador(persona) and empresa_id != persona["empresa_id"]:
        raise ErrorApi(403, "La empresa pertenece a otra cuenta")
    if cuerpo_json(evento).get("tipo") != "application/pdf":
        raise ErrorApi(400, "El documento debe ser un PDF")
    if not consultar("SELECT id FROM empresas WHERE id = :id", [parametro("id", empresa_id)]):
        raise ErrorApi(404, "La empresa no está registrada")
    return firmar(f"fotos/terminos/{empresa_id}", "application/pdf", MAXIMO_PDF)


@controlador
def handler(evento, contexto):
    persona = usuario(evento)
    equipo_id = id_de_ruta(evento)
    if evento.get("resource", "").startswith("/empresas"):
        return subir_terminos(persona, equipo_id, evento)
    if not (es_empresa(persona) or es_administrador(persona)):
        raise ErrorApi(403, "Solo una empresa propietaria puede cargar fotografías")
    tipo = cuerpo_json(evento).get("tipo")
    if tipo not in TIPOS:
        raise ErrorApi(400, "El tipo debe ser image/jpeg, image/png o image/webp")
    equipo = consultar("SELECT empresa_id FROM equipos WHERE id = :id AND activo", [parametro("id", equipo_id)])
    if not equipo:
        raise ErrorApi(404, "El equipo no existe")
    if not es_administrador(persona) and equipo[0]["empresa_id"] != persona["empresa_id"]:
        raise ErrorApi(403, "El equipo pertenece a otra empresa")
    return firmar(f"fotos/{equipo_id}", tipo, MAXIMO)
