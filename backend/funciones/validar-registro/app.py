import re

try:
    import boto3

    cognito = boto3.client("cognito-idp")
except Exception:
    cognito = None

CELULAR = re.compile(r"^\+519[0-9]{8}$")


def handler(evento, contexto):
    if evento["triggerSource"] != "PreSignUp_SignUp":
        return evento
    solicitud = evento["request"]
    atributos = solicitud.get("userAttributes") or {}
    nombre = (atributos.get("name") or "").strip()
    if not 3 <= len(nombre) <= 80 or not all(c.isalpha() or c in " .'-" for c in nombre):
        raise ValueError("El nombre debe tener de 3 a 80 letras")
    if not CELULAR.match(atributos.get("phone_number") or ""):
        raise ValueError("El celular debe tener 9 dígitos y empezar con 9")
    if (solicitud.get("clientMetadata") or {}).get("terminos") != "aceptado":
        raise ValueError("Debe aceptar los términos y la política de datos")
    if cognito and evento.get("userPoolId"):
        usados = cognito.list_users(
            UserPoolId=evento["userPoolId"], Filter=f'phone_number = "{atributos["phone_number"]}"', Limit=1
        )["Users"]
        if usados:
            raise ValueError("Ese celular ya está registrado en otra cuenta")
    return evento
