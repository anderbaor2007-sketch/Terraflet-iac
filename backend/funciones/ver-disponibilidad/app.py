from datetime import date, timedelta

from api import ErrorApi, consulta, controlador, id_de_ruta, responder
from db import consultar, parametro


@controlador
def handler(evento, contexto):
    equipo_id = id_de_ruta(evento)
    filtros = consulta(evento)
    try:
        desde = date.fromisoformat(filtros.get("desde") or date.today().isoformat())
        hasta = date.fromisoformat(filtros.get("hasta") or (desde + timedelta(days=30)).isoformat())
    except ValueError:
        raise ErrorApi(400, "Las fechas deben tener el formato AAAA-MM-DD")
    if hasta < desde or (hasta - desde).days > 90:
        raise ErrorApi(400, "El periodo debe ser de 0 a 90 días")
    parametros = [parametro("id", equipo_id)]
    if not consultar("SELECT id FROM equipos WHERE id = :id AND activo", parametros):
        raise ErrorApi(404, "El equipo no existe")
    ocupado = consultar(
        "SELECT fecha_inicio, fecha_fin, estado FROM reservas WHERE equipo_id = :id "
        "AND estado IN ('pendiente', 'confirmada') AND fecha_inicio <= :hasta AND fecha_fin >= :desde "
        "ORDER BY fecha_inicio",
        parametros
        + [parametro("desde", desde.isoformat(), "DATE"), parametro("hasta", hasta.isoformat(), "DATE")],
    )
    return responder(
        200,
        {"equipoId": equipo_id, "desde": desde.isoformat(), "hasta": hasta.isoformat(), "ocupado": ocupado},
    )
