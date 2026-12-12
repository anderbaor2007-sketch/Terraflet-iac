const CLAVE = "terrafleet.sesion";
const ERRORES = {
  NotAuthorizedException: "Correo o contraseña incorrectos",
  UsernameExistsException: "Ya existe una cuenta con ese correo",
  UserNotConfirmedException: "Confirma tu cuenta antes de ingresar",
  CodeMismatchException: "El código no es correcto",
  ExpiredCodeException: "El código venció",
  InvalidPasswordException: "La contraseña no cumple los requisitos",
  LimitExceededException: "Demasiados intentos, espera unos minutos",
};

let configuracion;
let sesion = leer();
let pendiente;

function leer() {
  try {
    return JSON.parse(sessionStorage.getItem(CLAVE));
  } catch {
    return null;
  }
}

export async function cargarConfiguracion() {
  const respuesta = await fetch("config.json", { cache: "no-store" });
  configuracion = await respuesta.json();
}

async function cognito(operacion, cuerpo, conCliente = true) {
  const url = configuracion.cognitoUrl || `https://cognito-idp.${configuracion.region}.amazonaws.com/`;
  const respuesta = await fetch(url, {
    method: "POST",
    headers: {
      "Content-Type": "application/x-amz-json-1.1",
      "X-Amz-Target": `AWSCognitoIdentityProviderService.${operacion}`,
    },
    body: JSON.stringify(conCliente ? { ClientId: configuracion.clientId, ...cuerpo } : cuerpo),
  });
  const datos = await respuesta.json();
  if (!respuesta.ok) {
    const tipo = datos.__type?.split("#").at(-1);
    const detalle = datos.message?.replace(/^PreSignUp failed with error /, "");
    const congelada = /disabled|congelada/i.test(datos.message || "");
    const sinConfirmar = /UserNotConfirmedException/.test(datos.message || "");
    const texto = congelada
      ? "Tu cuenta está congelada. Escribe al administrador para pedir su revisión."
      : ERRORES[sinConfirmar ? "UserNotConfirmedException" : tipo] || detalle;
    const error = new Error(texto || "No se pudo completar la operación");
    error.tipo = sinConfirmar ? "UserNotConfirmedException" : tipo;
    throw error;
  }
  return datos;
}

function decodificar(credencial) {
  const parte = credencial.split(".")[1].replace(/-/g, "+").replace(/_/g, "/");
  const bytes = Uint8Array.from(atob(parte), (letra) => letra.charCodeAt(0));
  return JSON.parse(new TextDecoder().decode(bytes));
}

function abrir(idToken) {
  pendiente = null;
  sesion = { token: idToken };
  sessionStorage.setItem(CLAVE, JSON.stringify(sesion));
}

function siguientePaso(datos, correo) {
  if (datos.AuthenticationResult) {
    abrir(datos.AuthenticationResult.IdToken);
    return {};
  }
  if (datos.ChallengeName === "CUSTOM_CHALLENGE" && datos.ChallengeParameters?.paso === "codigo") {
    pendiente = { correo, reto: datos.Session };
    return { segundoFactor: true, destino: datos.ChallengeParameters.correo };
  }
  throw new Error("La cuenta requiere una acción adicional");
}

export async function ingresar(correo, clave) {
  const inicio = await cognito("InitiateAuth", { AuthFlow: "CUSTOM_AUTH", AuthParameters: { USERNAME: correo } });
  const datos = await cognito("RespondToAuthChallenge", {
    ChallengeName: "CUSTOM_CHALLENGE",
    Session: inicio.Session,
    ChallengeResponses: { USERNAME: correo, ANSWER: clave },
  });
  return siguientePaso(datos, correo);
}

export async function verificarSegundoFactor(codigo) {
  if (!pendiente) {
    throw new Error("Vuelve a iniciar sesión");
  }
  let datos;
  try {
    datos = await cognito("RespondToAuthChallenge", {
      ChallengeName: "CUSTOM_CHALLENGE",
      Session: pendiente.reto,
      ChallengeResponses: { USERNAME: pendiente.correo, ANSWER: codigo },
    });
  } catch (error) {
    pendiente = null;
    throw new Error(error.tipo === "NotAuthorizedException" ? "Código incorrecto o vencido: vuelve a iniciar sesión" : error.message);
  }
  if (!datos.AuthenticationResult) {
    pendiente.reto = datos.Session;
    throw new Error("El código no es correcto, revisa tu correo e inténtalo otra vez");
  }
  siguientePaso(datos, pendiente.correo);
}

export function registrar({ nombre, correo, celular, clave, terminos }) {
  return cognito("SignUp", {
    Username: correo,
    Password: clave,
    UserAttributes: [
      { Name: "email", Value: correo },
      { Name: "name", Value: nombre.trim() },
      { Name: "phone_number", Value: `+51${celular}` },
    ],
    ClientMetadata: { terminos: terminos ? "aceptado" : "" },
  });
}

export function confirmar(correo, codigo) {
  return cognito("ConfirmSignUp", { Username: correo, ConfirmationCode: codigo });
}

export function reenviarCodigo(correo) {
  return cognito("ResendConfirmationCode", { Username: correo });
}

export function recuperar(correo) {
  return cognito("ForgotPassword", { Username: correo });
}

export function restablecer(correo, codigo, clave) {
  return cognito("ConfirmForgotPassword", { Username: correo, ConfirmationCode: codigo, Password: clave });
}

export function salir() {
  sesion = null;
  sessionStorage.removeItem(CLAVE);
}

function contenido() {
  return decodificar(sesion.token);
}

export function token() {
  if (!sesion || contenido().exp * 1000 <= Date.now()) {
    return null;
  }
  return sesion.token;
}

export function roles() {
  const grupos = contenido()["cognito:groups"] || [];
  return {
    empresa: grupos.includes("empresas") || grupos.includes("administradores"),
    administrador: grupos.includes("administradores"),
    perfil: grupos.includes("administradores") ? "administrador" : grupos.includes("empresas") ? "empresa" : "cliente",
  };
}

export function nombre() {
  const datos = contenido();
  return datos.name || datos.email;
}

export function correo() {
  return contenido().email || "";
}
