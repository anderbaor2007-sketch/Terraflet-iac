import logging
from urllib.parse import unquote_plus

import boto3

registro = logging.getLogger()
registro.setLevel(logging.INFO)

s3 = boto3.client("s3")


def tipo_real(inicio):
    if inicio.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if inicio.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if inicio[:4] == b"RIFF" and inicio[8:12] == b"WEBP":
        return "image/webp"
    if inicio.startswith(b"%PDF-"):
        return "application/pdf"
    return None


def handler(evento, contexto):
    for entrada in evento["Records"]:
        bucket = entrada["s3"]["bucket"]["name"]
        objeto = entrada["s3"]["object"]
        destino = {"Bucket": bucket, "Key": unquote_plus(objeto["key"])}
        if objeto.get("versionId"):
            destino["VersionId"] = objeto["versionId"]
        archivo = s3.get_object(Range="bytes=0-11", **destino)
        if tipo_real(archivo["Body"].read()) != archivo["ContentType"]:
            s3.delete_object(**destino)
            registro.warning("fotografía eliminada por contenido inválido %s", destino["Key"])
