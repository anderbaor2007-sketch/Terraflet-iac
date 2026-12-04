from api import (
    ErrorApi,
    controlador,
    cuerpo_json,
    es_administrador,
    es_empresa,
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
    campos = {campo: texto_requerido(datos, campo) for campo in ("nombre", "categoria", "marca", "ciudad")}
    descripcion = datos.get("descripcion") or ""
    tarifa = datos.get("tarifaDia")
    if not isinstance(descripcion, str) or len(descripcion) > 1000:
        raise ErrorApi(400, "La descripción admite hasta 1000 caracteres")
    if isinstance(tarifa, bool) or not isinstance(tarifa, (int, float)) or not 0 < tarifa <= 1000000:
        raise ErrorApi(400, "tarifaDia debe ser un número mayor que cero")
    if not consultar("SELECT id FROM empresas WHERE id = :id", [parametro("id", empresa_id)]):
        raise ErrorApi(404, "La empresa no está registrada")
    parametros = [parametro(nombre, valor) for nombre, valor in campos.items()]
    parametros += [
        parametro("empresa", empresa_id),
        parametro("tarifa", f"{tarifa:.2f}", "DECIMAL"),
        parametro("descripcion", descripcion.strip()),
    ]
    creado = consultar(
        "INSERT INTO equipos (empresa_id, nombre, categoria, marca, ciudad, tarifa_dia, descripcion) "
        "VALUES (:empresa, :nombre, :categoria, :marca, :ciudad, :tarifa, :descripcion) RETURNING id",
        parametros,
    )
    return responder(201, {"id": creado[0]["id"]})
