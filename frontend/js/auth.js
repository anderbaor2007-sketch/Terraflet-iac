const CLAVE = "terrafleet.sesion";
const ERRORES = {
  NotAuthorizedException: "Correo o contraseña incorrectos",
  UsernameExistsException: "Ya existe una cuenta con ese correo",
  UserNotConfirmedException: "Confirma tu cuenta antes de ingresar",
  CodeMismatchException: "El código no es correcto",
  ExpiredCodeException: "El código venció",
  LimitExceededException: "Demasiados intentos, espera unos minutos",
};

let configuracion;
let sesion = leer();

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

async function cognito(operacion, cuerpo) {
  const respuesta = await fetch(`https://cognito-idp.${configuracion.region}.amazonaws.com/`, {
    method: "POST",
    headers: {
      "Content-Type": "application/x-amz-json-1.1",
      "X-Amz-Target": `AWSCognitoIdentityProviderService.${operacion}`,
    },
    body: JSON.stringify({ ClientId: configuracion.clientId, ...cuerpo }),
  });
  const datos = await respuesta.json();
  if (!respuesta.ok) {
    const tipo = datos.__type?.split("#").at(-1);
    throw new Error(ERRORES[tipo] || datos.message || "No se pudo completar la operación");
  }
  return datos;
}

export async function ingresar(correo, clave) {
  const datos = await cognito("InitiateAuth", {
    AuthFlow: "USER_PASSWORD_AUTH",
    AuthParameters: { USERNAME: correo, PASSWORD: clave },
  });
  if (!datos.AuthenticationResult) {
    throw new Error("La cuenta requiere una acción adicional en Cognito");
  }
  sesion = { token: datos.AuthenticationResult.IdToken };
  sessionStorage.setItem(CLAVE, JSON.stringify(sesion));
}

export function registrar({ nombre, correo, celular, clave }) {
  return cognito("SignUp", {
    Username: correo,
    Password: clave,
    UserAttributes: [
      { Name: "email", Value: correo },
      { Name: "name", Value: nombre.trim() },
      { Name: "phone_number", Value: `+51${celular}` },
    ],
  });
}

export function confirmar(correo, codigo) {
  return cognito("ConfirmSignUp", { Username: correo, ConfirmationCode: codigo });
}

export function salir() {
  sesion = null;
  sessionStorage.removeItem(CLAVE);
}

function contenido() {
  const parte = sesion.token.split(".")[1].replace(/-/g, "+").replace(/_/g, "/");
  const bytes = Uint8Array.from(atob(parte), (letra) => letra.charCodeAt(0));
  return JSON.parse(new TextDecoder().decode(bytes));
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
  };
}

export function nombre() {
  const datos = contenido();
  return datos.name || datos.email;
}
