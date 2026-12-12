import json
import os
import uuid
from datetime import date
from decimal import Decimal

import boto3

from api import (
    ErrorApi,
    controlador,
    cuerpo_json,
    es_administrador,
    es_empresa,
    horario,
    hoy,
    responder,
    texto_requerido,
    usuario,
)
from cancelacion import MOTIVOS_RESERVA, cancelar_reserva
from db import consultar, parametro

sqs = boto3.client("sqs")
MEDIOS = {"tok_credito", "tok_debito", "tok_rechazado", "tok_sin_respuesta"}


def horas(fila):
    if fila["por_horas"]:
        return f"el {fila['fecha_inicio']} de {fila['hora_inicio']:02d}:00 a {fila['hora_fin']:02d}:00"
    return f"del {fila['fecha_inicio']} al {fila['fecha_fin']}"


def avisar(reserva, asunto, detalle):
    for destinatario in (reserva["cliente_correo"], reserva["empresa_correo"]):
        sqs.send_message(
            QueueUrl=os.environ["COLA_NOTIFICACIONES"],
            MessageBody=json.dumps(
                {
                    "destinatario": destinatario,
                    "asunto": f"TerraFleet: {asunto}",
                    "texto": f"Reserva {reserva['id']}\nEquipo: {reserva['equipo']}\n{detalle}",
                }
            ),
        )


def listar(persona):
    filtro, parametros = "", []
    if es_empresa(persona):
        filtro, parametros = "WHERE e.empresa_id = :empresa", [parametro("empresa", persona["empresa_id"])]
    elif not es_administrador(persona):
        filtro, parametros = "WHERE r.cliente_id = :cliente", [parametro("cliente", persona["id"])]
    filas = consultar(
        "SELECT r.id, r.cliente_correo, r.fecha_inicio, r.fecha_fin, r.por_horas, r.hora_inicio, r.hora_fin, "
        "r.destino, r.monto, r.estado, r.encolada, r.motivo_cancelacion, r.reembolso, "
        "CAST(extract(epoch FROM r.creado) AS bigint) + :minutos * 60 AS vence, "
        "r.equipo_id, e.empresa_id, r.modificado_por, CAST(r.modificado AT TIME ZONE 'America/Lima' AS date) AS modificado, "
        "e.nombre AS equipo FROM reservas r JOIN equipos e ON e.id = r.equipo_id "
        f"{filtro} ORDER BY r.creado DESC LIMIT 200",
        parametros + [parametro("minutos", int(os.environ["MINUTOS_VENCIMIENTO"]))],
    )
    if not es_administrador(persona):
        for fila in filas:
            del fila["modificado_por"], fila["modificado"]
    return responder(200, {"reservas": filas})


def buscar(evento):
    try:
        identificador = str(uuid.UUID((evento.get("pathParameters") or {}).get("id") or ""))
    except ValueError:
        raise ErrorApi(400, "Identificador de reserva inválido")
    filas = consultar(
        "SELECT r.id, r.cliente_id, r.cliente_correo, r.fecha_inicio, r.fecha_fin, r.por_horas, r.hora_inicio, "
        "r.hora_fin, r.estado, e.nombre AS equipo, e.mantenimiento_desde, e.mantenimiento_hasta, m.hora_apertura, m.hora_cierre, "
        "r.monto, m.correo AS empresa_correo, m.dias_minimos, m.dias_maximos FROM reservas r JOIN equipos e ON e.id = r.equipo_id "
        "JOIN empresas m ON m.id = e.empresa_id WHERE r.id = :id",
        [parametro("id", identificador, "UUID")],
    )
    if not filas:
        raise ErrorApi(404, "La reserva no existe")
    return filas[0]


def modificar(reserva, datos, autor):
    try:
        inicio = date.fromisoformat(texto_requerido(datos, "fechaInicio", 10))
        fin = date.fromisoformat(texto_requerido(datos, "fechaFin", 10))
    except ValueError:
        raise ErrorApi(400, "Las fechas deben tener el formato AAAA-MM-DD")
    if reserva["estado"] != "confirmada":
        raise ErrorApi(409, "Solo se modifican reservas confirmadas")
    if date.fromisoformat(reserva["fecha_fin"]) < hoy():
        raise ErrorApi(409, "La reserva ya terminó")
    cambia_inicio = inicio.isoformat() != reserva["fecha_inicio"]
    if (cambia_inicio and inicio <= hoy()) or fin < hoy():
        raise ErrorApi(400, "La nueva fecha de inicio debe ser desde mañana: se reserva con un día de anticipación")
    if fin < inicio or (fin - inicio).days > 180 or (inicio - hoy()).days > 365:
        raise ErrorApi(400, "El rango de fechas no es válido")
    por_horas = reserva["por_horas"]
    desde, hasta = 0, 24
    if por_horas:
        if not cambia_inicio and datos.get("horaInicio") == reserva["hora_inicio"]:
            desde, hasta = datos.get("horaInicio"), datos.get("horaFin")
            if type(hasta) is not int or not desde < hasta <= reserva["hora_cierre"] or fin != inicio:
                raise ErrorApi(
                    400, f"Elige una hora de fin posterior a la de inicio y hasta las {reserva['hora_cierre']:02d}:00"
                )
        else:
            desde, hasta = horario(datos, True, inicio, fin, reserva["hora_apertura"], reserva["hora_cierre"])
    if not por_horas and not reserva["dias_minimos"] <= (fin - inicio).days + 1 <= reserva["dias_maximos"]:
        raise ErrorApi(
            400, f"La empresa alquila de {reserva['dias_minimos']} a {reserva['dias_maximos']} días"
        )
    taller = reserva["mantenimiento_hasta"]
    if taller and inicio.isoformat() <= taller and fin.isoformat() >= reserva["mantenimiento_desde"]:
        raise ErrorApi(409, f"El equipo está en mantenimiento hasta el {taller}")
    if por_horas:
        previas, nuevas = reserva["hora_fin"] - reserva["hora_inicio"], hasta - desde
    else:
        previas = (date.fromisoformat(reserva["fecha_fin"]) - date.fromisoformat(reserva["fecha_inicio"])).days + 1
        nuevas = (fin - inicio).days + 1
    monto = Decimal(str(reserva["monto"])) / previas * nuevas
    maximo = Decimal(os.environ["MONTO_MAXIMO"])
    if monto > maximo:
        raise ErrorApi(400, f"El monto supera el máximo de S/ {maximo} por reserva")
    try:
        cambiadas = consultar(
            "UPDATE reservas SET fecha_inicio = :inicio, fecha_fin = :fin, hora_inicio = :desde, hora_fin = :hasta, "
            "monto = :monto, modificado_por = :autor, modificado = now() "
            "WHERE id = :id AND estado = 'confirmada' RETURNING id",
            [
                parametro("inicio", inicio.isoformat(), "DATE"),
                parametro("fin", fin.isoformat(), "DATE"),
                parametro("desde", desde),
                parametro("hasta", hasta),
                parametro("monto", f"{monto:.2f}", "DECIMAL"),
                parametro("id", reserva["id"], "UUID"),
                parametro("autor", autor),
            ],
        )
    except Exception as error:
        if "23P01" in str(error) or "reservas_sin_cruce" in str(error):
            raise ErrorApi(409, "El equipo ya está reservado en ese horario")
        raise
    if not cambiadas:
        raise ErrorApi(409, "La reserva cambió mientras la editaba; actualice la lista")
    nuevo = {**reserva, "fecha_inicio": inicio.isoformat(), "fecha_fin": fin.isoformat(), "hora_inicio": desde, "hora_fin": hasta}
    avisar(reserva, "reserva modificada", f"Nuevo horario: {horas(nuevo)}\nMonto: S/ {monto:.2f}")
    return responder(200, {"id": reserva["id"], "monto": f"{monto:.2f}"})


def eliminar(reserva, autor, motivo):
    if reserva["estado"] not in ("pendiente", "confirmada"):
        raise ErrorApi(409, "La reserva ya no está vigente")
    if date.fromisoformat(reserva["fecha_fin"]) < hoy():
        raise ErrorApi(409, "La reserva ya terminó y no se puede cancelar")
    cancelada = cancelar_reserva(reserva["id"], autor, motivo)
    if not cancelada:
        raise ErrorApi(409, "La reserva ya no está vigente")
    return responder(200, {"id": reserva["id"], "estado": "cancelada", "reembolso": cancelada["reembolso"]})


def cancelar_excepcional(reserva, autor, datos):
    codigo = datos.get("motivo")
    if codigo not in MOTIVOS_RESERVA:
        raise ErrorApi(400, "Elige uno de los motivos excepcionales para cancelar")
    detalle = texto_requerido(datos, "detalle", 500)
    if len(detalle) < 10:
        raise ErrorApi(400, "Describe el caso en al menos 10 caracteres")
    if date.fromisoformat(reserva["fecha_inicio"]) <= hoy() <= date.fromisoformat(reserva["fecha_fin"]) and codigo == "incumplimiento":
        raise ErrorApi(409, "Una reserva en curso solo se cancela por falla del equipo, fuerza mayor, fraude u orden de autoridad")
    return eliminar(reserva, autor, f"{MOTIVOS_RESERVA[codigo]}. {detalle}")


def cancelar(persona, reserva):
    if es_empresa(persona) or reserva["cliente_id"] != persona["id"]:
        raise ErrorApi(403, "Solo puede cancelar sus propias reservas")
    if (date.fromisoformat(reserva["fecha_inicio"]) - hoy()).days < 2:
        raise ErrorApi(409, "Solo se cancela hasta 2 días antes del inicio")
    return eliminar(reserva, persona["correo"], "El cliente canceló la reserva")


def pagar(persona, reserva, datos):
    if reserva["cliente_id"] != persona["id"]:
        raise ErrorApi(403, "Solo puede pagar sus propias reservas")
    if datos.get("tokenPago") not in MEDIOS:
        raise ErrorApi(400, "Solo se acepta tarjeta de crédito o débito")
    minutos = int(os.environ["MINUTOS_VENCIMIENTO"])
    filas = consultar(
        "UPDATE reservas r SET encolada = TRUE WHERE r.id = :id AND r.estado = 'pendiente' AND NOT r.encolada "
        "AND r.creado > now() - make_interval(mins => CAST(:minutos AS int)) "
        "AND EXISTS (SELECT 1 FROM equipos e JOIN empresas m ON m.id = e.empresa_id "
        "WHERE e.id = r.equipo_id AND e.activo AND NOT m.suspendida) "
        "RETURNING id, monto, CAST(extract(epoch FROM creado) AS bigint) AS creado_epoch",
        [parametro("id", reserva["id"], "UUID"), parametro("minutos", minutos)],
    )
    if not filas:
        raise ErrorApi(409, f"La reserva ya no se puede pagar: el plazo de {minutos} minutos venció o ya se pagó")
    sqs.send_message(
        QueueUrl=os.environ["COLA_RESERVAS"],
        MessageBody=json.dumps(
            {
                "reservaId": filas[0]["id"],
                "monto": str(filas[0]["monto"]),
                "correo": persona["correo"],
                "tokenPago": datos["tokenPago"],
                "vence": filas[0]["creado_epoch"] + minutos * 60 + 120,
            }
        ),
    )
    return responder(202, {"id": reserva["id"], "estado": "pendiente", "mensaje": "Pago en proceso"})


@controlador
def handler(evento, contexto):
    persona = usuario(evento)
    metodo = evento.get("httpMethod")
    if metodo == "GET":
        return listar(persona)
    if metodo == "DELETE" and not es_administrador(persona):
        return cancelar(persona, buscar(evento))
    if metodo == "PUT" and not es_administrador(persona):
        datos = cuerpo_json(evento)
        if datos.get("accion") == "pagar" and not es_empresa(persona):
            return pagar(persona, buscar(evento), datos)
        raise ErrorApi(403, "Solo el administrador modifica reservas")
    if not es_administrador(persona):
        raise ErrorApi(403, "Solo el administrador modifica reservas")
    if metodo == "PUT":
        return modificar(buscar(evento), cuerpo_json(evento), persona["correo"])
    if metodo == "DELETE":
        return cancelar_excepcional(buscar(evento), persona["correo"], cuerpo_json(evento))
    raise ErrorApi(405, "Método no permitido")
