import base64
import functools
import json
import logging
import re
import unicodedata
from datetime import datetime, timedelta, timezone

registro = logging.getLogger()
registro.setLevel(logging.INFO)

ID_EQUIPO = re.compile(r"^[A-Za-z0-9_-]{1,64}$")
PERMITIDOS = {
    "categoria": (
        "Cargador frontal",
        "Excavadora",
        "Minicargador",
        "Montacargas",
        "Retroexcavadora",
        "Rodillo compactador",
    ),
    "ciudad": ("Trujillo", "Piura", "Lima", "Chimbote"),
}


class ErrorApi(Exception):
    def __init__(self, estado, mensaje):
        super().__init__(mensaje)
        self.estado = estado
        self.mensaje = mensaje


def hoy():
    return datetime.now(timezone(timedelta(hours=-5))).date()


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


def tiene_control(texto, permitidos=""):
    return any(unicodedata.category(c) == "Cc" and c not in permitidos for c in texto)


def texto_requerido(datos, campo, maximo=120):
    valor = datos.get(campo)
    if not isinstance(valor, str) or not valor.strip() or len(valor.strip()) > maximo:
        raise ErrorApi(400, f"El campo {campo} es obligatorio y admite hasta {maximo} caracteres")
    if tiene_control(valor.strip()):
        raise ErrorApi(400, f"El campo {campo} contiene caracteres no permitidos")
    return valor.strip()


def id_de_ruta(evento):
    valor = (evento.get("pathParameters") or {}).get("id") or ""
    if not ID_EQUIPO.match(valor):
        raise ErrorApi(400, "Identificador de equipo inválido")
    return valor


def consulta(evento):
    return evento.get("queryStringParameters") or {}


def rechazar_duplicado(error):
    if "equipos_sin_duplicado" in str(error):
        raise ErrorApi(409, "La empresa ya tiene un equipo con ese nombre, marca y ciudad")
    raise error


TARIFA_MAXIMA = {"dia": 50000, "hora": 5000}
COORDENADAS = {
    "Trujillo": (-8.1116, -79.0288),
    "Piura": (-5.1945, -80.6328),
    "Lima": (-12.0464, -77.0428),
    "Chimbote": (-9.0745, -78.5936),
}
DISTANCIA_OBRA_KM = 150


def distancia_km(a, b):
    import math

    x, y = math.radians(a[0]), math.radians(b[0])
    h = math.sin((y - x) / 2) ** 2 + math.cos(x) * math.cos(y) * math.sin(math.radians(b[1] - a[1]) / 2) ** 2
    return 12742 * math.asin(math.sqrt(h))


def exigir_obra_cercana(ciudad, latitud, longitud):
    distancia = distancia_km(COORDENADAS[ciudad], (latitud, longitud))
    if distancia > DISTANCIA_OBRA_KM:
        raise ErrorApi(
            400,
            f"La obra está a {distancia:.0f} km de {ciudad}, donde está el equipo; "
            f"solo se alquila para obras a {DISTANCIA_OBRA_KM} km como máximo",
        )
UNIDADES = {"dia": "día", "hora": "hora"}
TELEFONO = re.compile(r"^\+?[0-9][0-9 ]{6,15}$")


def destino_de(datos):
    lugar = texto_requerido(datos, "destino", 200)
    if len(lugar) < 5:
        raise ErrorApi(400, "Escribe la dirección de la obra (al menos 5 caracteres)")
    latitud, longitud = datos.get("destinoLatitud"), datos.get("destinoLongitud")
    if not all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in (latitud, longitud)):
        raise ErrorApi(400, "Marca en el mapa el lugar de la obra")
    if not (-18.5 <= latitud <= 0 and -81.5 <= longitud <= -68.5):
        raise ErrorApi(400, "El lugar de la obra debe estar dentro del Perú")
    return lugar, round(latitud, 6), round(longitud, 6)


LIMA = timezone(timedelta(hours=-5))


def exigir_anticipacion(inicio, desde=None):
    ahora = datetime.now(LIMA)
    if desde is None:
        if inicio <= ahora.date():
            raise ErrorApi(400, "Las reservas se hacen con al menos un día de anticipación: elige desde mañana")
        return
    comienzo = datetime.combine(inicio, datetime.min.time(), LIMA) + timedelta(hours=desde)
    if comienzo < ahora + timedelta(hours=24):
        raise ErrorApi(400, "Las reservas por horas se hacen con al menos 24 horas de anticipación")


def horario(datos, por_horas, inicio, fin, apertura=0, cierre=24):
    if not por_horas:
        exigir_anticipacion(inicio)
        return 0, 24
    desde, hasta = datos.get("horaInicio"), datos.get("horaFin")
    if not all(type(h) is int for h in (desde, hasta)) or not 0 <= desde < hasta <= 24:
        raise ErrorApi(400, "Elige una hora de inicio anterior a la hora de fin")
    if fin != inicio:
        raise ErrorApi(400, "El alquiler por horas es dentro de un mismo día")
    if desde < apertura or hasta > cierre:
        raise ErrorApi(400, f"La empresa alquila por horas solo de {apertura:02d}:00 a {cierre:02d}:00")
    exigir_anticipacion(inicio, desde)
    return desde, hasta


def datos_equipo(datos):
    campos = {campo: texto_requerido(datos, campo) for campo in ("nombre", "categoria", "marca", "ciudad")}
    for campo, opciones in PERMITIDOS.items():
        elegido = next((o for o in opciones if o.lower() == campos[campo].lower()), None)
        if not elegido:
            raise ErrorApi(400, f"El campo {campo} debe ser uno de: {', '.join(opciones)}")
        campos[campo] = elegido
    for campo in ("nombre", "marca"):
        if len(campos[campo]) < 2 or not any(c.isalpha() for c in campos[campo]):
            raise ErrorApi(400, f"El campo {campo} debe tener al menos 2 caracteres e incluir letras")
    descripcion = datos.get("descripcion") or ""
    tarifa = datos.get("tarifaDia")
    unidad = datos.get("unidad") or "dia"
    operador = datos.get("conOperador", False)
    if unidad not in TARIFA_MAXIMA:
        raise ErrorApi(400, "El cobro debe ser por día o por hora")
    if type(operador) is not bool:
        raise ErrorApi(400, "Indica si el alquiler incluye operador")
    if not isinstance(descripcion, str) or len(descripcion) > 1000 or tiene_control(descripcion, "\r\n\t"):
        raise ErrorApi(400, "La descripción admite hasta 1000 caracteres de texto")
    maximo = TARIFA_MAXIMA[unidad]
    if isinstance(tarifa, bool) or not isinstance(tarifa, (int, float)) or not 1 <= tarifa <= maximo:
        raise ErrorApi(400, f"La tarifa por {UNIDADES[unidad]} debe estar entre S/ 1 y S/ {maximo}")
    return {**campos, "descripcion": descripcion.strip(), "unidad": unidad, "con_operador": operador}, f"{tarifa:.2f}"
