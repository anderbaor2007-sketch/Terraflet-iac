import importlib.util
import os
import sys
import types
import unittest
from pathlib import Path
from unittest import mock

APP = Path(__file__).resolve().parents[1] / "funciones" / "autenticar" / "app.py"

DEFINIR = "DefineAuthChallenge_Authentication"
CREAR = "CreateAuthChallenge_Authentication"
VERIFICAR = "VerifyAuthChallengeResponse_Authentication"
CLAVE_OK = {"challengeMetadata": "CLAVE", "challengeResult": True}


class NoAutorizado(Exception):
    pass


class SinConfirmar(Exception):
    pass


class Cognito:
    exceptions = types.SimpleNamespace(NotAuthorizedException=NoAutorizado, UserNotConfirmedException=SinConfirmar)

    def admin_list_groups_for_user(self, **datos):
        grupos = [{"GroupName": "administradores"}] if datos["Username"] == "admin" else []
        return {"Groups": grupos}

    def admin_initiate_auth(self, **datos):
        if datos["AuthParameters"]["PASSWORD"] != "Buena@123":
            raise NoAutorizado()
        return {}


class Correo:
    def __init__(self):
        self.enviados = []

    def send_email(self, **datos):
        self.enviados.append(datos)


def cargar():
    boto3 = types.ModuleType("boto3")
    boto3.client = lambda nombre, **datos: object()
    with mock.patch.dict(sys.modules, {"boto3": boto3}), mock.patch.dict(os.environ, {"REMITENTE": "x@y.pe"}):
        especificacion = importlib.util.spec_from_file_location("autenticar_app", APP)
        modulo = importlib.util.module_from_spec(especificacion)
        especificacion.loader.exec_module(modulo)
    return modulo


def evento(fuente, usuario, sesion=(), privado=None, respuesta=None):
    return {
        "triggerSource": fuente,
        "userPoolId": "pool",
        "userName": usuario,
        "callerContext": {"clientId": "cliente"},
        "request": {
            "session": list(sesion),
            "userAttributes": {"email": f"{usuario}@x.pe"},
            "privateChallengeParameters": privado or {},
            "challengeAnswer": respuesta,
        },
        "response": {},
    }


class PruebasAutenticar(unittest.TestCase):
    def setUp(self):
        self.modulo = cargar()
        self.modulo.cognito = Cognito()
        self.modulo.correo = Correo()
        patcher = mock.patch.dict(os.environ, {"REMITENTE": "x@y.pe"})
        patcher.start()
        self.addCleanup(patcher.stop)

    def responder(self, *argumentos, **opciones):
        return self.modulo.handler(evento(*argumentos, **opciones), None)["response"]

    def codigo_enviado(self):
        respuesta = self.responder(CREAR, "admin", [CLAVE_OK])
        return respuesta, respuesta["privateChallengeParameters"]["codigo"]

    def test_primer_paso_pide_la_clave(self):
        self.assertEqual(self.responder(DEFINIR, "cli")["challengeName"], "CUSTOM_CHALLENGE")
        self.assertEqual(self.responder(CREAR, "cli")["challengeMetadata"], "CLAVE")

    def test_verifica_la_clave(self):
        correcta = self.responder(VERIFICAR, "cli", privado={"paso": "CLAVE"}, respuesta="Buena@123")
        incorrecta = self.responder(VERIFICAR, "cli", privado={"paso": "CLAVE"}, respuesta="mala")
        self.assertTrue(correcta["answerCorrect"])
        self.assertFalse(incorrecta["answerCorrect"])

    def test_cliente_recibe_tokens_con_la_clave_correcta(self):
        self.assertTrue(self.responder(DEFINIR, "cli", [CLAVE_OK])["issueTokens"])

    def test_clave_incorrecta_falla(self):
        sesion = [{"challengeMetadata": "CLAVE", "challengeResult": False}]
        self.assertTrue(self.responder(DEFINIR, "cli", sesion)["failAuthentication"])

    def test_admin_no_recibe_tokens_solo_con_la_clave(self):
        respuesta = self.responder(DEFINIR, "admin", [CLAVE_OK])
        self.assertEqual((respuesta["issueTokens"], respuesta["failAuthentication"]), (False, False))

    def test_admin_recibe_el_codigo_por_correo_enmascarado(self):
        respuesta, codigo = self.codigo_enviado()
        enviados = self.modulo.correo.enviados
        self.assertEqual(len(enviados), 1)
        self.assertEqual(enviados[0]["Destination"]["ToAddresses"][0], "admin@x.pe")
        self.assertIn(codigo, enviados[0]["Content"]["Simple"]["Body"]["Text"]["Data"])
        self.assertEqual(respuesta["publicChallengeParameters"]["correo"], "ad***@x.pe")

    def test_codigo_correcto_se_acepta(self):
        _, codigo = self.codigo_enviado()
        respuesta = self.responder(VERIFICAR, "admin", privado={"paso": "CODIGO", "codigo": codigo}, respuesta=codigo)
        self.assertTrue(respuesta["answerCorrect"])

    def test_reintento_reutiliza_el_codigo_sin_reenviar(self):
        _, codigo = self.codigo_enviado()
        sesion = [CLAVE_OK, {"challengeMetadata": f"CODIGO:{codigo}", "challengeResult": False}]
        respuesta = self.responder(CREAR, "admin", sesion)
        self.assertEqual(respuesta["privateChallengeParameters"]["codigo"], codigo)
        self.assertEqual(len(self.modulo.correo.enviados), 1)
        self.assertFalse(self.responder(DEFINIR, "admin", sesion)["failAuthentication"])

    def test_tres_fallos_bloquean(self):
        _, codigo = self.codigo_enviado()
        fallo = {"challengeMetadata": f"CODIGO:{codigo}", "challengeResult": False}
        self.assertTrue(self.responder(DEFINIR, "admin", [CLAVE_OK, fallo, fallo, fallo])["failAuthentication"])

    def test_admin_con_codigo_correcto_recibe_tokens(self):
        _, codigo = self.codigo_enviado()
        acierto = {"challengeMetadata": f"CODIGO:{codigo}", "challengeResult": True}
        self.assertTrue(self.responder(DEFINIR, "admin", [CLAVE_OK, acierto])["issueTokens"])


if __name__ == "__main__":
    unittest.main()
