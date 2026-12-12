import logging
import os
import secrets

import boto3

registro = logging.getLogger()
registro.setLevel(logging.INFO)

cognito = boto3.client("cognito-idp")
correo = boto3.client("sesv2")

CLAVE = "CLAVE"
CODIGO = "CODIGO"
INTENTOS_CODIGO = 3
MINUTOS_CODIGO = 5


def es_administrador(evento):
    grupos = cognito.admin_list_groups_for_user(UserPoolId=evento["userPoolId"], Username=evento["userName"])["Groups"]
    return any(grupo["GroupName"] == "administradores" for grupo in grupos)


def definir(evento):
    sesion = evento["request"]["session"]
    respuesta = evento["response"]
    respuesta.update(issueTokens=False, failAuthentication=False, challengeName="CUSTOM_CHALLENGE")
    if not sesion:
        return evento
    ultimo = sesion[-1]
    paso = (ultimo.get("challengeMetadata") or "").split(":")[0]
    if paso == CLAVE:
        if not ultimo["challengeResult"]:
            respuesta["failAuthentication"] = True
        elif not es_administrador(evento):
            respuesta["issueTokens"] = True
        return evento
    intentos = sum(1 for reto in sesion if (reto.get("challengeMetadata") or "").startswith(CODIGO))
    if ultimo["challengeResult"]:
        respuesta["issueTokens"] = True
    elif intentos >= INTENTOS_CODIGO:
        respuesta["failAuthentication"] = True
    return evento


def enviar_codigo(destinatario, codigo):
    correo.send_email(
        FromEmailAddress=os.environ["REMITENTE"],
        Destination={"ToAddresses": [destinatario]},
        Content={
            "Simple": {
                "Subject": {"Data": "TerraFleet: código de acceso del administrador", "Charset": "UTF-8"},
                "Body": {
                    "Text": {
                        "Data": f"Tu código de acceso es {codigo}.\nVence en {MINUTOS_CODIGO} minutos.\n"
                        "Si no intentaste ingresar, cambia tu contraseña.",
                        "Charset": "UTF-8",
                    }
                },
            }
        },
    )


def crear(evento):
    sesion = evento["request"]["session"]
    respuesta = evento["response"]
    if not sesion:
        respuesta.update(
            publicChallengeParameters={"paso": "clave"},
            privateChallengeParameters={"paso": CLAVE},
            challengeMetadata=CLAVE,
        )
        return evento
    anterior = next(
        (reto["challengeMetadata"] for reto in reversed(sesion) if (reto.get("challengeMetadata") or "").startswith(CODIGO)),
        None,
    )
    if anterior:
        codigo = anterior.split(":")[1]
    else:
        codigo = f"{secrets.randbelow(10**6):06d}"
        enviar_codigo(evento["request"]["userAttributes"]["email"], codigo)
    usuario, dominio = evento["request"]["userAttributes"]["email"].split("@")
    respuesta.update(
        publicChallengeParameters={"paso": "codigo", "correo": f"{usuario[:2]}***@{dominio}"},
        privateChallengeParameters={"paso": CODIGO, "codigo": codigo},
        challengeMetadata=f"{CODIGO}:{codigo}",
    )
    return evento


def verificar(evento):
    privado = evento["request"]["privateChallengeParameters"]
    respuesta = str(evento["request"].get("challengeAnswer") or "")
    if privado.get("paso") == CODIGO:
        evento["response"]["answerCorrect"] = secrets.compare_digest(respuesta.strip(), privado["codigo"])
        return evento
    try:
        cognito.admin_initiate_auth(
            UserPoolId=evento["userPoolId"],
            ClientId=evento["callerContext"]["clientId"],
            AuthFlow="ADMIN_USER_PASSWORD_AUTH",
            AuthParameters={"USERNAME": evento["userName"], "PASSWORD": respuesta},
        )
        evento["response"]["answerCorrect"] = True
    except cognito.exceptions.NotAuthorizedException:
        evento["response"]["answerCorrect"] = False
    except cognito.exceptions.UserNotConfirmedException:
        raise Exception("UserNotConfirmedException")
    return evento


def handler(evento, contexto):
    acciones = {
        "DefineAuthChallenge_Authentication": definir,
        "CreateAuthChallenge_Authentication": crear,
        "VerifyAuthChallengeResponse_Authentication": verificar,
    }
    accion = acciones.get(evento.get("triggerSource"))
    return accion(evento) if accion else evento
