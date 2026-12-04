from api import ErrorApi, consulta, controlador, responder
from db import consultar, parametro

TAMANO = 20


@controlador
def handler(evento, contexto):
    filtros = consulta(evento)
    condiciones = ["e.activo"]
    parametros = []
    for campo in ("ciudad", "categoria", "marca"):
        valor = (filtros.get(campo) or "").strip()
        if valor:
            condiciones.append(f"lower(e.{campo}) = lower(:{campo})")
            parametros.append(parametro(campo, valor[:80]))
    texto = (filtros.get("texto") or "").strip()
    if texto:
        condiciones.append("strpos(lower(e.nombre || ' ' || e.marca), lower(:texto)) > 0")
        parametros.append(parametro("texto", texto[:80]))
    try:
        pagina = int(filtros.get("pagina") or 1)
        tarifas = {c: float(filtros[c]) for c in ("tarifaMin", "tarifaMax") if filtros.get(c)}
    except ValueError:
        raise ErrorApi(400, "pagina y las tarifas deben ser números")
    if pagina < 1 or pagina > 1000 or not all(0 < valor <= 1000000 for valor in tarifas.values()):
        raise ErrorApi(400, "pagina o tarifas fuera de rango")
    if tarifas.get("tarifaMin", 0) > tarifas.get("tarifaMax", 1000000):
        raise ErrorApi(400, "El precio mínimo no puede superar al máximo")
    for campo, valor in tarifas.items():
        condiciones.append(f"e.tarifa_dia {'>=' if campo == 'tarifaMin' else '<='} :{campo}")
        parametros.append(parametro(campo, valor))
    parametros.append(parametro("limite", TAMANO + 1))
    parametros.append(parametro("salto", (pagina - 1) * TAMANO))
    filas = consultar(
        "SELECT e.id, e.nombre, e.categoria, e.marca, e.ciudad, e.tarifa_dia, e.descripcion, "
        "m.nombre AS empresa, COUNT(*) OVER () AS total FROM equipos e JOIN empresas m ON m.id = e.empresa_id "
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
