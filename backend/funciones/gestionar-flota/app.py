import os
from datetime import date, timedelta

import boto3

from api import (
    ErrorApi,
    controlador,
    cuerpo_json,
    datos_equipo,
    es_administrador,
    es_empresa,
    id_de_ruta,
    rechazar_duplicado,
    TELEFONO,
    hoy,
    responder,
    texto_requerido,
    tiene_control,
    usuario,
)
from db import consultar, parametro

tabla = boto3.resource("dynamodb").Table(os.environ.get("TABLA", "telemetria"))


def exigir_dueno(persona, empresa_id):
    if not es_administrador(persona) and persona["empresa_id"] != empresa_id:
        raise ErrorApi(403, "Pertenece a otra empresa")


HOY = "CAST(now() AT TIME ZONE 'America/Lima' AS date)"
VIGENTE = "r.estado IN ('pendiente', 'confirmada')"


def listar(persona):
    filtro, parametros = "", []
    if not es_administrador(persona):
        filtro, parametros = "WHERE m.id = :empresa", [parametro("empresa", persona["empresa_id"])]
    empresas = consultar(
        "SELECT m.id, m.nombre, m.correo, m.telefono, m.ciudad, m.condiciones, m.terminos, m.terminos_pdf, m.dias_minimos, m.dias_maximos, "
        "m.hora_apertura, m.hora_cierre, "
        "(SELECT count(*) FROM equipos e WHERE e.empresa_id = m.id AND e.activo) AS equipos, "
        "(SELECT count(*) FROM reservas r JOIN equipos e ON e.id = r.equipo_id "
        "WHERE e.empresa_id = m.id AND r.estado IN ('pendiente', 'confirmada')) AS reservas "
        f"FROM empresas m {filtro} ORDER BY m.id",
        parametros,
    )
    equipos = consultar(
        "SELECT m.id AS empresa_id, e.id, e.nombre, e.categoria, e.marca, e.ciudad, e.tarifa_dia, e.unidad, "
        "e.con_operador, e.descripcion, "
        f"CASE WHEN e.mantenimiento_hasta >= {HOY} THEN e.mantenimiento_falla END AS mantenimiento_falla, "
        f"CASE WHEN e.mantenimiento_hasta >= {HOY} THEN e.mantenimiento_hasta END AS mantenimiento_hasta, "
        f"EXISTS (SELECT 1 FROM reservas r WHERE r.equipo_id = e.id AND {VIGENTE} "
        f"AND {HOY} BETWEEN r.fecha_inicio AND r.fecha_fin) AS en_uso "
        "FROM equipos e JOIN empresas m ON m.id = e.empresa_id "
        f"{filtro + ' AND' if filtro else 'WHERE'} e.activo ORDER BY e.id",
        parametros,
    )
    retirados = consultar(
        "SELECT m.id AS empresa_id, e.id, e.nombre, e.marca, e.retiro_motivo, e.retirado_por, "
        "CAST(e.retirado AT TIME ZONE 'America/Lima' AS date) AS retirado FROM equipos e "
        f"JOIN empresas m ON m.id = e.empresa_id {filtro + ' AND' if filtro else 'WHERE'} NOT e.activo "
        "ORDER BY e.retirado DESC NULLS LAST",
        parametros,
    )
    return responder(200, {"empresas": empresas, "equipos": equipos, "retirados": retirados})


def cambiar_contacto(persona, empresa_id, datos):
    exigir_dueno(persona, empresa_id)
    telefono = datos.get("telefono")
    if not isinstance(telefono, str) or not TELEFONO.match(telefono.strip()):
        raise ErrorApi(400, "Escribe un teléfono de 7 a 15 dígitos, por ejemplo 944 123 456")
    if not consultar(
        "UPDATE empresas SET telefono = :telefono WHERE id = :id RETURNING id",
        [parametro("telefono", telefono.strip()), parametro("id", empresa_id)],
    ):
        raise ErrorApi(404, "La empresa no está registrada")
    return responder(200, {"id": empresa_id})


def cambiar_condiciones(persona, empresa_id, datos):
    exigir_dueno(persona, empresa_id)
    condiciones = datos.get("condiciones")
    minimo, maximo = datos.get("diasMinimos"), datos.get("diasMaximos")
    if not isinstance(condiciones, str) or len(condiciones) > 1000 or tiene_control(condiciones, "\r\n\t"):
        raise ErrorApi(400, "Las condiciones admiten hasta 1000 caracteres")
    if not all(type(dia) is int for dia in (minimo, maximo)) or not 1 <= minimo <= maximo <= 180:
        raise ErrorApi(400, "Los días deben estar entre 1 y 180, y el mínimo no puede superar al máximo")
    apertura, cierre = datos.get("horaApertura", 0), datos.get("horaCierre", 24)
    if not all(type(h) is int for h in (apertura, cierre)) or not 0 <= apertura < cierre <= 24:
        raise ErrorApi(400, "El horario de alquiler por horas debe empezar antes de terminar, entre 00:00 y 24:00")
    if not consultar("SELECT id FROM empresas WHERE id = :id", [parametro("id", empresa_id)]):
        raise ErrorApi(404, "La empresa no está registrada")
    fuera = consultar(
        "SELECT r.fecha_inicio, r.hora_inicio, r.hora_fin FROM reservas r JOIN equipos e ON e.id = r.equipo_id "
        f"WHERE e.empresa_id = :id AND r.por_horas AND {VIGENTE} AND r.fecha_fin >= {HOY} "
        "AND (r.hora_inicio < :apertura OR r.hora_fin > :cierre) ORDER BY r.fecha_inicio LIMIT 1",
        [parametro("id", empresa_id), parametro("apertura", apertura), parametro("cierre", cierre)],
    )
    if fuera:
        r = fuera[0]
        raise ErrorApi(
            409,
            f"Hay una reserva el {r['fecha_inicio']} de {r['hora_inicio']:02d}:00 a {r['hora_fin']:02d}:00 "
            "fuera del nuevo horario; espera a que pase o ajusta el horario",
        )
    terminos, pdf = datos.get("terminos"), datos.get("pdf")
    if terminos is not None and (not isinstance(terminos, str) or len(terminos) > 20000 or tiene_control(terminos, "\r\n\t")):
        raise ErrorApi(400, "Los términos admiten hasta 20000 caracteres")
    if pdf is not None and type(pdf) is not bool:
        raise ErrorApi(400, "El indicador del PDF no es válido")
    consultar(
        "UPDATE empresas SET condiciones = :condiciones, dias_minimos = :minimo, dias_maximos = :maximo, "
        "hora_apertura = :apertura, hora_cierre = :cierre, "
        "terminos = COALESCE(CAST(:terminos AS TEXT), terminos), terminos_pdf = COALESCE(CAST(:pdf AS BOOLEAN), terminos_pdf) "
        "WHERE id = :id",
        [
            parametro("terminos", None if terminos is None else terminos.strip()),
            parametro("pdf", pdf),
            parametro("condiciones", condiciones.strip()),
            parametro("minimo", minimo),
            parametro("apertura", apertura),
            parametro("cierre", cierre),
            parametro("maximo", maximo),
            parametro("id", empresa_id),
        ],
    )
    return responder(200, {"id": empresa_id})


def buscar_equipo(persona, equipo_id):
    filas = consultar(
        "SELECT empresa_id, ciudad, categoria, unidad, mantenimiento_hasta, "
        f"EXISTS (SELECT 1 FROM reservas r WHERE r.equipo_id = :id AND {VIGENTE} "
        f"AND {HOY} BETWEEN r.fecha_inicio AND r.fecha_fin) AS en_uso "
        "FROM equipos WHERE id = :id AND activo",
        [parametro("id", equipo_id)],
    )
    if not filas:
        raise ErrorApi(404, "El equipo no existe")
    exigir_dueno(persona, filas[0]["empresa_id"])
    return filas[0]


def tiene_reservas(equipo_id):
    return consultar(
        "SELECT id FROM reservas WHERE equipo_id = :id AND estado IN ('pendiente', 'confirmada') "
        "AND fecha_fin >= CAST(now() AT TIME ZONE 'America/Lima' AS date) LIMIT 1",
        [parametro("id", equipo_id)],
    )


def editar(persona, equipo_id, datos):
    actual = buscar_equipo(persona, equipo_id)
    if actual["en_uso"]:
        raise ErrorApi(409, "El equipo está alquilado en este momento: no se puede editar hasta que termine el alquiler")
    campos, tarifa = datos_equipo(datos)
    if any(campos[c] != actual[c] for c in ("ciudad", "categoria", "unidad")) and tiene_reservas(equipo_id):
        raise ErrorApi(409, "El equipo tiene reservas vigentes: no se puede cambiar su ciudad, categoría ni forma de cobro")
    parametros = [parametro(nombre, valor) for nombre, valor in campos.items()]
    parametros += [parametro("tarifa", tarifa, "DECIMAL"), parametro("id", equipo_id)]
    try:
        consultar(
            "UPDATE equipos SET nombre = :nombre, categoria = :categoria, marca = :marca, ciudad = :ciudad, "
            "tarifa_dia = :tarifa, unidad = :unidad, con_operador = :con_operador, descripcion = :descripcion "
            "WHERE id = :id",
            parametros,
        )
    except Exception as error:
        rechazar_duplicado(error)
    tabla.put_item(Item={"equipoId": "#CIUDAD", "timestamp": equipo_id, "ciudad": campos["ciudad"]})
    return responder(200, {"id": equipo_id})


def mantenimiento(persona, equipo_id, datos):
    actual = buscar_equipo(persona, equipo_id)
    if datos.get("accion") == "finalizarMantenimiento":
        if not actual["mantenimiento_hasta"]:
            raise ErrorApi(409, "El equipo no está en mantenimiento")
        consultar(
            "UPDATE equipos SET mantenimiento_falla = NULL, mantenimiento_desde = NULL, mantenimiento_hasta = NULL "
            "WHERE id = :id",
            [parametro("id", equipo_id)],
        )
        return responder(200, {"id": equipo_id})
    if actual["en_uso"]:
        raise ErrorApi(409, "El equipo está alquilado en este momento: no se puede enviar a mantenimiento")
    falla = texto_requerido(datos, "falla", 500)
    if len(falla) < 10 or tiene_control(falla, "\r\n\t"):
        raise ErrorApi(400, "Explica la falla en al menos 10 caracteres")
    try:
        hasta = date.fromisoformat(texto_requerido(datos, "hasta", 10))
    except ValueError:
        raise ErrorApi(400, "La fecha de fin del mantenimiento no es válida")
    if not hoy() <= hasta <= hoy() + timedelta(days=180):
        raise ErrorApi(400, "El mantenimiento debe terminar entre hoy y dentro de 180 días")
    cruces = consultar(
        f"SELECT r.fecha_inicio, r.fecha_fin FROM reservas r WHERE r.equipo_id = :id AND {VIGENTE} "
        f"AND r.fecha_fin >= {HOY} AND r.fecha_inicio <= :hasta ORDER BY r.fecha_inicio LIMIT 1",
        [parametro("id", equipo_id), parametro("hasta", hasta.isoformat(), "DATE")],
    )
    if cruces:
        raise ErrorApi(
            409,
            f"Hay una reserva del {cruces[0]['fecha_inicio']} al {cruces[0]['fecha_fin']}: "
            "el mantenimiento debe terminar antes de que empiece",
        )
    consultar(
        f"UPDATE equipos SET mantenimiento_falla = :falla, mantenimiento_desde = {HOY}, "
        "mantenimiento_hasta = :hasta WHERE id = :id AND activo",
        [parametro("falla", falla), parametro("hasta", hasta.isoformat(), "DATE"), parametro("id", equipo_id)],
    )
    return responder(200, {"id": equipo_id, "hasta": hasta.isoformat()})


def retirar(persona, equipo_id, datos):
    actual = buscar_equipo(persona, equipo_id)
    motivo = texto_requerido(datos, "motivo", 500)
    if len(motivo) < 10 or tiene_control(motivo, "\r\n\t"):
        raise ErrorApi(400, "Explica en al menos 10 caracteres por qué se retira el equipo")
    if actual["en_uso"]:
        raise ErrorApi(409, "El equipo está alquilado en este momento y no se puede retirar")
    if tiene_reservas(equipo_id):
        raise ErrorApi(409, "El equipo tiene reservas vigentes y no se puede retirar")
    consultar(
        "UPDATE equipos SET activo = FALSE, retiro_motivo = :motivo, retirado_por = :autor, retirado = now() "
        "WHERE id = :id AND activo",
        [parametro("motivo", motivo), parametro("autor", persona["correo"]), parametro("id", equipo_id)],
    )
    return responder(200, {"id": equipo_id})


@controlador
def handler(evento, contexto):
    persona = usuario(evento)
    if not (es_empresa(persona) or es_administrador(persona)):
        raise ErrorApi(403, "Solo una empresa o el administrador gestionan la flota")
    metodo, recurso = evento.get("httpMethod"), evento.get("resource", "")
    if metodo == "GET":
        return listar(persona)
    identificador = id_de_ruta(evento)
    if metodo == "PUT" and recurso.startswith("/empresas"):
        datos = cuerpo_json(evento)
        if set(datos) == {"telefono"}:
            return cambiar_contacto(persona, identificador, datos)
        return cambiar_condiciones(persona, identificador, datos)
    if metodo == "PUT":
        datos = cuerpo_json(evento)
        if datos.get("accion") in ("mantenimiento", "finalizarMantenimiento"):
            return mantenimiento(persona, identificador, datos)
        return editar(persona, identificador, datos)
    if metodo == "DELETE":
        return retirar(persona, identificador, cuerpo_json(evento))
    raise ErrorApi(405, "Método no permitido")
