import os
from urllib.parse import unquote

import boto3

from api import ErrorApi, controlador, cuerpo_json, es_administrador, responder, tiene_control, usuario
from cancelacion import cancelar_reserva, notificar
from db import consultar, parametro

cognito = boto3.client("cognito-idp")

LEVES = {
    "cancelaciones": "Reservas sin pagar o cancelaciones reiteradas",
    "datos": "Datos de contacto o de equipos incompletos o inexactos",
    "retraso": "Retraso en la entrega o devolución del equipo",
    "uso_indebido": "Uso del equipo fuera de la obra registrada o de lo pactado",
    "quejas": "Quejas fundadas de clientes o empresas",
    "terminos": "Incumplimiento de los términos y condiciones",
}
GRAVES = {
    "fraude": "Fraude o pago irregular (tarjeta ajena, contracargos)",
    "fuera_plataforma": "Cobros o pagos por fuera de la plataforma",
    "danos": "Daño, robo o retención del equipo",
    "suplantacion": "Suplantación de identidad o información falsa",
    "violencia": "Amenazas, acoso o violencia",
    "autoridad": "Orden de una autoridad competente",
}
ESPECIALES = {
    "solicitud_titular": "Solicitud del titular de la cuenta (derecho de cancelación, Ley 29733)",
    "reincidencia": "Reincidencia después de un congelamiento",
}
ADVERTENCIAS_PARA_CONGELAR = 2
DIAS_HISTORIAL = 180


def pool():
    return {"UserPoolId": os.environ["USER_POOL_ID"]}


def usuarios_de(grupo=None):
    opciones, lista = {**pool()}, []
    if grupo:
        opciones["GroupName"] = grupo
    while True:
        pagina = (cognito.list_users_in_group if grupo else cognito.list_users)(**opciones)
        lista += pagina["Users"]
        if not pagina.get("NextToken"):
            return lista
        opciones["NextToken"] = pagina["NextToken"]


def ficha(usuario_cognito):
    atributos = {a["Name"]: a["Value"] for a in usuario_cognito.get("Attributes", [])}
    return {
        "correo": atributos.get("email", usuario_cognito["Username"]).lower(),
        "nombre": atributos.get("name", ""),
        "celular": atributos.get("phone_number", ""),
        "empresa_id": atributos.get("custom:empresa_id", ""),
        "estado": "activa" if usuario_cognito.get("Enabled", True) else "congelada",
        "confirmada": usuario_cognito.get("UserStatus") == "CONFIRMED",
        "registrada": str(usuario_cognito.get("UserCreateDate", ""))[:10],
    }


def listar():
    especiales = {ficha(u)["correo"] for g in ("empresas", "administradores") for u in usuarios_de(g)}
    cuentas_empresa = {ficha(u)["empresa_id"]: ficha(u) for u in usuarios_de("empresas")}
    clientes = [ficha(u) for u in usuarios_de() if ficha(u)["correo"] not in especiales]
    uso = {
        f["correo"]: f
        for f in consultar(
            "SELECT lower(cliente_correo) AS correo, count(*) AS reservas, "
            "count(*) FILTER (WHERE estado IN ('pendiente', 'confirmada') AND fecha_fin >= CAST(now() AT TIME ZONE 'America/Lima' AS date)) AS vigentes, "
            "count(*) FILTER (WHERE estado = 'cancelada') AS canceladas FROM reservas GROUP BY 1"
        )
    }
    sanciones = {
        f["correo"]: f
        for f in consultar(
            "SELECT lower(correo) AS correo, count(*) FILTER (WHERE accion = 'advertencia' "
            f"AND creado > now() - interval '{DIAS_HISTORIAL} days') AS advertencias, "
            "max(creado) FILTER (WHERE accion = 'congelamiento') AS congelada_desde FROM sanciones GROUP BY 1"
        )
    }
    for cliente in clientes:
        cliente.update({k: uso.get(cliente["correo"], {}).get(k, 0) for k in ("reservas", "vigentes", "canceladas")})
        cliente["advertencias"] = sanciones.get(cliente["correo"], {}).get("advertencias", 0)
    empresas = consultar(
        "SELECT m.id, m.nombre, m.correo, m.telefono, m.ciudad, m.suspendida, "
        "(SELECT count(*) FROM equipos e WHERE e.empresa_id = m.id AND e.activo) AS equipos, "
        "(SELECT count(*) FROM reservas r JOIN equipos e ON e.id = r.equipo_id WHERE e.empresa_id = m.id "
        "AND r.estado IN ('pendiente', 'confirmada') AND r.fecha_fin >= CAST(now() AT TIME ZONE 'America/Lima' AS date)) AS vigentes "
        "FROM empresas m ORDER BY m.id"
    )
    for empresa in empresas:
        cuenta = cuentas_empresa.get(empresa["id"])
        empresa["cuenta"] = cuenta["correo"] if cuenta else None
        empresa["estado"] = "eliminada" if not cuenta else "congelada" if empresa["suspendida"] or cuenta["estado"] == "congelada" else "activa"
        empresa["advertencias"] = sanciones.get((cuenta or {}).get("correo", ""), {}).get("advertencias", 0)
    notificaciones = consultar(
        "SELECT id, tipo, texto, leida, creado FROM notificaciones WHERE destinatario IS NULL ORDER BY creado DESC LIMIT 100"
    )
    acciones, actividad = historial_plataforma()
    eliminadas = consultar(
        "SELECT correo, rol, motivo, detalle, autor, CAST(creado AT TIME ZONE 'America/Lima' AS date) AS fecha "
        "FROM sanciones WHERE accion = 'eliminacion' ORDER BY creado DESC LIMIT 50"
    )
    return responder(
        200,
        {
            "clientes": clientes,
            "empresas": empresas,
            "notificaciones": notificaciones,
            "eliminadas": eliminadas,
            "acciones": acciones,
            "actividad": actividad,
            "motivos": {"leves": LEVES, "graves": GRAVES, "especiales": ESPECIALES},
        },
    )


def buscar_cuenta(correo):
    try:
        datos = cognito.admin_get_user(**pool(), Username=correo)
    except cognito.exceptions.UserNotFoundException:
        raise ErrorApi(404, "La cuenta no existe")
    grupos = {g["GroupName"] for g in cognito.admin_list_groups_for_user(**pool(), Username=correo)["Groups"]}
    if "administradores" in grupos:
        raise ErrorApi(403, "Las cuentas de administrador no se moderan desde aquí")
    cuenta = ficha({**datos, "Attributes": datos["UserAttributes"]})
    cuenta["rol"] = "empresa" if "empresas" in grupos else "cliente"
    return cuenta


def motivo_y_detalle(datos, permitidos):
    codigo = datos.get("motivo")
    if codigo not in permitidos:
        raise ErrorApi(400, "Elige un motivo válido para esta acción")
    detalle = datos.get("detalle")
    if not isinstance(detalle, str) or not 10 <= len(detalle.strip()) <= 500 or tiene_control(detalle, "\r\n\t"):
        raise ErrorApi(400, "Describe el caso en 10 a 500 caracteres")
    return codigo, permitidos[codigo], detalle.strip()


def registrar(cuenta, accion, codigo, detalle, autor):
    consultar(
        "INSERT INTO sanciones (correo, rol, accion, motivo, detalle, autor) VALUES (:correo, :rol, :accion, :motivo, :detalle, :autor)",
        [parametro("correo", cuenta["correo"]), parametro("rol", cuenta["rol"]), parametro("accion", accion),
         parametro("motivo", codigo), parametro("detalle", detalle), parametro("autor", autor)],
    )
    nombre = {"advertencia": "recibió una advertencia", "congelamiento": "fue congelada",
              "reactivacion": "fue reactivada", "eliminacion": "fue eliminada"}[accion]
    consultar(
        "INSERT INTO notificaciones (tipo, texto, leida) VALUES ('cuenta', :texto, TRUE)",
        [parametro("texto", f"La cuenta de {cuenta['rol']} {cuenta['correo']} {nombre} ({codigo}) por {autor}")],
    )


def advertencias_recientes(correo):
    return consultar(
        "SELECT count(*) AS total FROM sanciones WHERE lower(correo) = lower(:correo) AND accion = 'advertencia' "
        f"AND creado > now() - interval '{DIAS_HISTORIAL} days'",
        [parametro("correo", correo)],
    )[0]["total"]


def reservas_de(cuenta, condicion):
    if cuenta["rol"] == "empresa":
        filtro, valor = "e.empresa_id = :clave", cuenta["empresa_id"]
    else:
        filtro, valor = "lower(r.cliente_correo) = lower(:clave)", cuenta["correo"]
    return consultar(
        f"SELECT r.id, r.estado, r.fecha_inicio, r.fecha_fin, r.encolada FROM reservas r JOIN equipos e ON e.id = r.equipo_id "
        f"WHERE {filtro} AND r.estado IN ('pendiente', 'confirmada') AND {condicion}",
        [parametro("clave", valor)],
    )


EN_CURSO = "CAST(now() AT TIME ZONE 'America/Lima' AS date) BETWEEN r.fecha_inicio AND r.fecha_fin"
FUTURAS = "r.fecha_inicio > CAST(now() AT TIME ZONE 'America/Lima' AS date)"


def advertir(cuenta, datos, autor):
    codigo, texto, detalle = motivo_y_detalle(datos, {**LEVES, **GRAVES})
    registrar(cuenta, "advertencia", codigo, detalle, autor)
    total = advertencias_recientes(cuenta["correo"])
    notificar(cuenta["correo"], "advertencia en tu cuenta",
              f"Motivo: {texto}\n{detalle}\nAdvertencias en los últimos {DIAS_HISTORIAL} días: {total}. "
              f"Con {ADVERTENCIAS_PARA_CONGELAR + 1} faltas leves la cuenta puede congelarse.")
    return responder(200, {"advertencias": total})


def congelar(cuenta, datos, autor):
    if cuenta["estado"] == "congelada":
        raise ErrorApi(409, "La cuenta ya está congelada")
    codigo, texto, detalle = motivo_y_detalle(datos, {**LEVES, **GRAVES})
    previas = advertencias_recientes(cuenta["correo"])
    if codigo in LEVES and previas < ADVERTENCIAS_PARA_CONGELAR:
        raise ErrorApi(
            409,
            f"Por una falta leve solo se congela con {ADVERTENCIAS_PARA_CONGELAR} advertencias previas en "
            f"{DIAS_HISTORIAL} días (tiene {previas}). Adviértela primero o elige un motivo grave.",
        )
    canceladas = 0
    if cuenta["rol"] == "cliente":
        for reserva in reservas_de(cuenta, "r.estado = 'pendiente' AND NOT r.encolada"):
            canceladas += bool(cancelar_reserva(reserva["id"], autor, f"Cuenta del cliente congelada: {texto}"))
    else:
        consultar("UPDATE empresas SET suspendida = TRUE WHERE id = :id", [parametro("id", cuenta["empresa_id"])])
    cognito.admin_disable_user(**pool(), Username=cuenta["correo"])
    cognito.admin_user_global_sign_out(**pool(), Username=cuenta["correo"])
    registrar(cuenta, "congelamiento", codigo, detalle, autor)
    notificar(cuenta["correo"], "cuenta congelada",
              f"Tu cuenta fue congelada.\nMotivo: {texto}\n{detalle}\nPuedes escribir al administrador para pedir su revisión.")
    return responder(200, {"estado": "congelada", "reservasCanceladas": canceladas})


def reactivar(cuenta, datos, autor):
    if cuenta["estado"] != "congelada" and not (cuenta["rol"] == "empresa" and empresa_suspendida(cuenta)):
        raise ErrorApi(409, "La cuenta no está congelada")
    detalle = datos.get("detalle")
    if not isinstance(detalle, str) or not 10 <= len(detalle.strip()) <= 500:
        raise ErrorApi(400, "Explica en 10 a 500 caracteres por qué se reactiva")
    cognito.admin_enable_user(**pool(), Username=cuenta["correo"])
    if cuenta["rol"] == "empresa":
        consultar("UPDATE empresas SET suspendida = FALSE WHERE id = :id", [parametro("id", cuenta["empresa_id"])])
    registrar(cuenta, "reactivacion", "revision", detalle.strip(), autor)
    notificar(cuenta["correo"], "cuenta reactivada", f"Tu cuenta volvió a estar activa.\n{detalle.strip()}")
    return responder(200, {"estado": "activa"})


def empresa_suspendida(cuenta):
    filas = consultar("SELECT suspendida FROM empresas WHERE id = :id", [parametro("id", cuenta["empresa_id"])])
    return bool(filas and filas[0]["suspendida"])


def eliminar(cuenta, datos, autor):
    codigo, texto, detalle = motivo_y_detalle(datos, {**GRAVES, **ESPECIALES})
    if codigo == "reincidencia" and not consultar(
        "SELECT 1 AS si FROM sanciones WHERE lower(correo) = lower(:correo) AND accion = 'congelamiento' LIMIT 1",
        [parametro("correo", cuenta["correo"])],
    ):
        raise ErrorApi(409, "Solo hay reincidencia si la cuenta fue congelada antes")
    en_curso = reservas_de(cuenta, EN_CURSO)
    if en_curso:
        raise ErrorApi(
            409,
            f"La cuenta tiene {len(en_curso)} reserva(s) en curso: no se puede eliminar hasta que terminen. "
            "Puedes congelarla mientras tanto.",
        )
    reembolsado, canceladas = 0, 0
    for reserva in reservas_de(cuenta, FUTURAS):
        cancelada = cancelar_reserva(reserva["id"], autor, f"Cuenta eliminada por el administrador: {texto}")
        if cancelada:
            canceladas += 1
            reembolsado += float(cancelada["reembolso"] or 0)
    if cuenta["rol"] == "empresa":
        consultar(
            "UPDATE equipos SET activo = FALSE, retiro_motivo = :motivo, retirado_por = :autor, retirado = now() "
            "WHERE empresa_id = :id AND activo",
            [parametro("motivo", f"Cuenta de la empresa eliminada: {texto}"), parametro("autor", autor),
             parametro("id", cuenta["empresa_id"])],
        )
        consultar("UPDATE empresas SET suspendida = TRUE WHERE id = :id", [parametro("id", cuenta["empresa_id"])])
    registrar(cuenta, "eliminacion", codigo, detalle, autor)
    notificar(cuenta["correo"], "cuenta eliminada",
              f"Tu cuenta fue eliminada.\nMotivo: {texto}\n{detalle}\n"
              f"Reservas canceladas: {canceladas}. Devoluciones: S/ {reembolsado:.2f}.\n"
              "El historial de reservas y pagos se conserva por obligación legal.")
    cognito.admin_delete_user(**pool(), Username=cuenta["correo"])
    return responder(200, {"estado": "eliminada", "reservasCanceladas": canceladas, "reembolsado": round(reembolsado, 2)})


def avisos_de(persona, metodo):
    filtro = "destinatario IS NULL" if es_administrador(persona) else "lower(destinatario) = lower(:correo)"
    parametros = [] if es_administrador(persona) else [parametro("correo", persona["correo"] or "")]
    if metodo == "PUT":
        consultar(f"UPDATE notificaciones SET leida = TRUE WHERE NOT leida AND {filtro}", parametros)
        return responder(200, {"leidas": True})
    filas = consultar(
        f"SELECT id, tipo, texto, leida, creado FROM notificaciones WHERE {filtro} ORDER BY creado DESC LIMIT 30",
        parametros,
    )
    return responder(200, {"notificaciones": filas})


def historial_plataforma():
    acciones = consultar(
        "SELECT * FROM (SELECT creado, autor, accion AS tipo, correo AS objetivo, motivo, detalle FROM sanciones "
        "UNION ALL SELECT r.modificado AS creado, r.modificado_por AS autor, "
        "CASE WHEN r.estado = 'cancelada' THEN 'cancelacion' ELSE 'modificacion' END AS tipo, "
        "r.cliente_correo || ' · ' || e.nombre AS objetivo, COALESCE(r.motivo_cancelacion, 'Cambio de fechas u horario') AS motivo, "
        "CASE WHEN r.reembolso IS NOT NULL THEN 'Devolución de S/ ' || r.reembolso ELSE '' END AS detalle "
        "FROM reservas r JOIN equipos e ON e.id = r.equipo_id WHERE r.modificado_por IS NOT NULL "
        "AND lower(r.modificado_por) <> lower(r.cliente_correo) AND r.modificado_por <> 'sistema') x "
        "ORDER BY creado DESC LIMIT 200"
    )
    actividad = consultar(
        "SELECT * FROM (SELECT creado, tipo, texto FROM notificaciones WHERE destinatario IS NULL AND tipo <> 'cuenta' "
        "UNION ALL SELECT r.creado, 'reserva' AS tipo, r.cliente_correo || ' reservó ' || e.nombre || ' (' || e.id || ') por S/ ' || r.monto AS texto "
        "FROM reservas r JOIN equipos e ON e.id = r.equipo_id "
        "UNION ALL SELECT r.modificado, 'reserva', r.cliente_correo || ' canceló su reserva de ' || e.nombre "
        "FROM reservas r JOIN equipos e ON e.id = r.equipo_id WHERE r.estado = 'cancelada' "
        "AND lower(r.modificado_por) = lower(r.cliente_correo)) x ORDER BY creado DESC LIMIT 200"
    )
    return acciones, actividad


@controlador
def handler(evento, contexto):
    persona = usuario(evento)
    if evento.get("resource", "").startswith("/notificaciones"):
        if not persona["id"]:
            raise ErrorApi(401, "Sesión inválida")
        return avisos_de(persona, evento.get("httpMethod"))
    if not es_administrador(persona):
        raise ErrorApi(403, "Solo el administrador gestiona las cuentas")
    metodo = evento.get("httpMethod")
    if metodo == "GET":
        return listar()
    identificador = unquote((evento.get("pathParameters") or {}).get("id") or "").strip().lower()
    datos = cuerpo_json(evento)
    if identificador == "notificaciones" and metodo == "PUT":
        consultar("UPDATE notificaciones SET leida = TRUE WHERE NOT leida AND destinatario IS NULL")
        return responder(200, {"leidas": True})
    if not 3 <= len(identificador) <= 128 or "@" not in identificador:
        raise ErrorApi(400, "Correo de cuenta inválido")
    cuenta = buscar_cuenta(identificador)
    if metodo == "DELETE":
        return eliminar(cuenta, datos, persona["correo"])
    acciones = {"advertir": advertir, "congelar": congelar, "reactivar": reactivar}
    if metodo == "PUT" and datos.get("accion") in acciones:
        return acciones[datos["accion"]](cuenta, datos, persona["correo"])
    raise ErrorApi(405, "Acción no permitida")
