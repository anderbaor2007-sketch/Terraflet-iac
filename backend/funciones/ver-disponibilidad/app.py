from datetime import date, timedelta

from api import ErrorApi, consulta, controlador, hoy, id_de_ruta, responder
from db import consultar, parametro


@controlador
def handler(evento, contexto):
    equipo_id = id_de_ruta(evento)
    filtros = consulta(evento)
    try:
        desde = date.fromisoformat(filtros.get("desde") or hoy().isoformat())
        hasta = date.fromisoformat(filtros.get("hasta") or (desde + timedelta(days=30)).isoformat())
    except ValueError:
        raise ErrorApi(400, "Las fechas deben tener el formato AAAA-MM-DD")
    if hasta < desde or (hasta - desde).days > 90:
        raise ErrorApi(400, "El periodo debe ser de 0 a 90 días")
    parametros = [parametro("id", equipo_id)]
    equipo = consultar(
        "SELECT mantenimiento_desde, mantenimiento_hasta FROM equipos WHERE id = :id AND activo", parametros
    )
    if not equipo:
        raise ErrorApi(404, "El equipo no existe")
    ocupado = consultar(
        "SELECT fecha_inicio, fecha_fin, por_horas, hora_inicio, hora_fin, estado FROM reservas WHERE equipo_id = :id "
        "AND estado IN ('pendiente', 'confirmada') AND fecha_inicio <= :hasta AND fecha_fin >= :desde "
        "ORDER BY fecha_inicio",
        parametros
        + [parametro("desde", desde.isoformat(), "DATE"), parametro("hasta", hasta.isoformat(), "DATE")],
    )
    taller = equipo[0]
    if taller["mantenimiento_hasta"] and taller["mantenimiento_hasta"] >= desde.isoformat():
        ocupado.insert(
            0,
            {
                "fecha_inicio": max(taller["mantenimiento_desde"], desde.isoformat()),
                "fecha_fin": taller["mantenimiento_hasta"],
                "por_horas": False,
                "estado": "mantenimiento",
            },
        )
    return responder(
        200,
        {"equipoId": equipo_id, "desde": desde.isoformat(), "hasta": hasta.isoformat(), "ocupado": ocupado},
    )
