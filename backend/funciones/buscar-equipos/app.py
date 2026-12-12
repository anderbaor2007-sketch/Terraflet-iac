from api import ErrorApi, consulta, controlador, id_de_ruta, responder
from db import consultar, parametro

TAMANO = 20


def ver_terminos(evento):
    empresa = id_de_ruta(evento)
    filas = consultar(
        "SELECT nombre, condiciones, terminos, terminos_pdf FROM empresas WHERE id = :id", [parametro("id", empresa)]
    )
    if not filas:
        raise ErrorApi(404, "La empresa no está registrada")
    fila = filas[0]
    fila["urlPdf"] = f"/fotos/terminos/{empresa}" if fila.pop("terminos_pdf") else None
    return responder(200, fila)


@controlador
def handler(evento, contexto):
    if evento.get("resource", "").endswith("/terminos"):
        return ver_terminos(evento)
    filtros = consulta(evento)
    condiciones = ["e.activo", "NOT m.suspendida"]
    parametros = []
    for campo in ("ciudad", "categoria", "marca"):
        valor = (filtros.get(campo) or "").strip()
        if valor:
            condiciones.append(f"lower(e.{campo}) = lower(:{campo})")
            parametros.append(parametro(campo, valor[:80]))
    codigo = (filtros.get("codigo") or "").strip()
    if codigo:
        condiciones.append("e.id = :codigo")
        parametros.append(parametro("codigo", codigo[:64]))
    unidad = filtros.get("unidad") or ""
    if unidad:
        if unidad not in ("dia", "hora"):
            raise ErrorApi(400, "El cobro debe ser por día o por hora")
        condiciones.append("e.unidad = :unidad")
        parametros.append(parametro("unidad", unidad))
    operador = filtros.get("operador") or ""
    if operador:
        if operador not in ("si", "no"):
            raise ErrorApi(400, "El filtro de operador no es válido")
        condiciones.append(f"{'' if operador == 'si' else 'NOT '}e.con_operador")
    texto = (filtros.get("texto") or "").strip()
    if texto:
        condiciones.append("strpos(lower(e.nombre || ' ' || e.marca), lower(:texto)) > 0")
        parametros.append(parametro("texto", texto[:80]))
    try:
        pagina = int(filtros.get("pagina") or 1)
        tarifas = {c: float(filtros[c]) for c in ("tarifaMin", "tarifaMax") if filtros.get(c)}
    except ValueError:
        raise ErrorApi(400, "pagina y las tarifas deben ser números")
    if pagina < 1 or pagina > 1000:
        raise ErrorApi(400, "La página está fuera de rango")
    if not all(0 < valor <= 50000 for valor in tarifas.values()):
        raise ErrorApi(400, "Las tarifas deben estar entre S/ 1 y S/ 50000")
    if tarifas.get("tarifaMin", 0) > tarifas.get("tarifaMax", 1000000):
        raise ErrorApi(400, "El precio mínimo no puede superar al máximo")
    for campo, valor in tarifas.items():
        condiciones.append(f"e.tarifa_dia {'>=' if campo == 'tarifaMin' else '<='} :{campo}")
        parametros.append(parametro(campo, valor))
    parametros.append(parametro("limite", TAMANO + 1))
    parametros.append(parametro("salto", (pagina - 1) * TAMANO))
    filas = consultar(
        "SELECT e.id, e.empresa_id, e.nombre, e.categoria, e.marca, e.ciudad, e.tarifa_dia, e.unidad, e.con_operador, "
        "e.descripcion, CASE WHEN e.mantenimiento_hasta >= CAST(now() AT TIME ZONE 'America/Lima' AS date) "
        "THEN e.mantenimiento_hasta END AS mantenimiento_hasta, "
        "CASE WHEN e.mantenimiento_hasta >= CAST(now() AT TIME ZONE 'America/Lima' AS date) "
        "THEN e.mantenimiento_falla END AS mantenimiento_falla, "
        "m.nombre AS empresa, m.correo AS empresa_correo, m.telefono AS empresa_telefono, m.hora_apertura, m.hora_cierre, m.condiciones, (m.terminos <> '' OR m.terminos_pdf) AS tiene_terminos, m.dias_minimos, m.dias_maximos, COUNT(*) OVER () AS total FROM equipos e JOIN empresas m ON m.id = e.empresa_id "
        f"WHERE {' AND '.join(condiciones)} ORDER BY e.tarifa_dia, e.id LIMIT :limite OFFSET :salto",
        parametros,
    )
    equipos = filas[:TAMANO]
    total = equipos[0]["total"] if equipos else 0
    for equipo in equipos:
        del equipo["total"]
        equipo["foto"] = f"/fotos/{equipo['id']}"
    return responder(
        200, {"equipos": equipos, "total": total, "pagina": pagina, "hayMas": len(filas) > TAMANO}
    )
