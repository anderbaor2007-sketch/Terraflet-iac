import base64
import functools
import json
import logging
import re

registro = logging.getLogger()
registro.setLevel(logging.INFO)

ID_EQUIPO = re.compile(r"^[A-Za-z0-9_-]{1,64}$")


class ErrorApi(Exception):
    def __init__(self, estado, mensaje):
        super().__init__(mensaje)
        self.estado = estado
        self.mensaje = mensaje


def responder(estado, cuerpo):
    return {
        "statusCode": estado,
        "headers": {"Content-Type": "application/json", "Cache-Control": "no-store"},
        "body": json.dumps(cuerpo, ensure_ascii=False, default=str),
    }


def controlador(funcion):
    @functools.wraps(funcion)
    def envoltura(evento, contexto):
        try:
            return funcion(evento, contexto)
        except ErrorApi as error:
            return responder(error.estado, {"mensaje": error.mensaje})
        except Exception:
            registro.exception("error no controlado")
            return responder(503, {"mensaje": "Servicio temporalmente no disponible"})

    return envoltura


def usuario(evento):
    datos = ((evento.get("requestContext") or {}).get("authorizer") or {}).get("claims") or {}
    grupos = datos.get("cognito:groups") or ""
    if isinstance(grupos, list):
        grupos = " ".join(grupos)
    return {
        "id": datos.get("sub"),
        "correo": datos.get("email"),
        "empresa_id": datos.get("custom:empresa_id"),
        "grupos": set(grupos.strip("[]").replace(",", " ").split()),
    }


def es_administrador(persona):
    return "administradores" in persona["grupos"]


def es_empresa(persona):
    return "empresas" in persona["grupos"] and bool(persona["empresa_id"])


def cuerpo_json(evento, maximo=50000):
    texto = evento.get("body") or ""
    if evento.get("isBase64Encoded"):
        texto = base64.b64decode(texto).decode("utf-8", errors="replace")
    if len(texto.encode("utf-8")) > maximo:
        raise ErrorApi(413, "La solicitud es demasiado grande")
    try:
        datos = json.loads(texto)
    except ValueError:
        raise ErrorApi(400, "El cuerpo debe ser JSON válido")
    if not isinstance(datos, dict):
        raise ErrorApi(400, "El cuerpo debe ser un objeto JSON")
    return datos


def texto_requerido(datos, campo, maximo=120):
    valor = datos.get(campo)
    if not isinstance(valor, str) or not valor.strip() or len(valor.strip()) > maximo:
        raise ErrorApi(400, f"El campo {campo} es obligatorio y admite hasta {maximo} caracteres")
    return valor.strip()


def id_de_ruta(evento):
    valor = (evento.get("pathParameters") or {}).get("id") or ""
    if not ID_EQUIPO.match(valor):
        raise ErrorApi(400, "Identificador de equipo inválido")
    return valor


def consulta(evento):
    return evento.get("queryStringParameters") or {}
