import { salir, token } from "./auth.js";

export async function api(ruta, opciones = {}) {
  const credencial = token();
  if (!credencial) {
    salir();
    location.reload();
    throw new Error("La sesión terminó");
  }
  const respuesta = await fetch(`/api${ruta}`, {
    method: opciones.metodo || "GET",
    headers: { Authorization: credencial, "Content-Type": "application/json" },
    body: opciones.cuerpo ? JSON.stringify(opciones.cuerpo) : undefined,
  });
  const datos = await respuesta.json().catch(() => ({}));
  if (!respuesta.ok) {
    throw new Error(datos.mensaje || datos.message || `Error ${respuesta.status}`);
  }
  return datos;
}
