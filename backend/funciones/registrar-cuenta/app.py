import logging

from db import consultar, parametro

registro = logging.getLogger()
registro.setLevel(logging.INFO)


def handler(evento, contexto):
    if evento.get("triggerSource") != "PostConfirmation_ConfirmSignUp":
        return evento
    atributos = (evento.get("request") or {}).get("userAttributes") or {}
    try:
        consultar(
            "INSERT INTO notificaciones (tipo, texto) VALUES ('cliente', :texto)",
            [parametro("texto", f"Nuevo cliente registrado: {atributos.get('name', '')} ({atributos.get('email', '')})")],
        )
    except Exception:
        registro.exception("no se pudo registrar la notificación del nuevo cliente")
    return evento
