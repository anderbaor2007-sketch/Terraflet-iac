from api import (
    ErrorApi,
    controlador,
    cuerpo_json,
    datos_equipo,
    es_administrador,
    es_empresa,
    rechazar_duplicado,
    responder,
    texto_requerido,
    usuario,
)
from db import consultar, parametro


@controlador
def handler(evento, contexto):
    persona = usuario(evento)
    if not (es_empresa(persona) or es_administrador(persona)):
        raise ErrorApi(403, "Solo una empresa propietaria puede publicar equipos")
    datos = cuerpo_json(evento)
    empresa_id = (
        texto_requerido(datos, "empresaId", 64) if es_administrador(persona) else persona["empresa_id"]
    )
    campos, tarifa = datos_equipo(datos)
    empresa = consultar("SELECT suspendida FROM empresas WHERE id = :id", [parametro("id", empresa_id)])
    if not empresa:
        raise ErrorApi(404, "La empresa no está registrada")
    if empresa[0]["suspendida"]:
        raise ErrorApi(409, "La empresa está congelada y no puede publicar equipos")
    parametros = [parametro(nombre, valor) for nombre, valor in campos.items()]
    parametros += [parametro("empresa", empresa_id), parametro("tarifa", tarifa, "DECIMAL")]
    try:
        creado = consultar(
            "INSERT INTO equipos (empresa_id, nombre, categoria, marca, ciudad, tarifa_dia, unidad, con_operador, descripcion) "
            "VALUES (:empresa, :nombre, :categoria, :marca, :ciudad, :tarifa, :unidad, :con_operador, :descripcion) RETURNING id",
            parametros,
        )
    except Exception as error:
        rechazar_duplicado(error)
    return responder(201, {"id": creado[0]["id"]})
