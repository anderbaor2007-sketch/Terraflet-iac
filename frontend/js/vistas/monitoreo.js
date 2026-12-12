import { crearMapa } from "../componentes/mapa.js";
import { $ } from "../nucleo/dom.js";
import { api } from "../servicios/api.js";
import { roles } from "../servicios/auth.js";

export async function cargarMapa() {
  const { perfil } = roles();
  const hoy = new Date().toLocaleDateString("en-CA", { timeZone: "America/Lima" });
  let equipos;
  if (perfil === "cliente") {
    const { reservas } = await api("/reservas");
    const alquilados = new Map(
      reservas
        .filter((r) => r.estado === "confirmada" && r.fecha_inicio <= hoy && hoy <= r.fecha_fin)
        .map((r) => [r.equipo_id, r.equipo]),
    );
    equipos = [...alquilados].map(([id, nombre]) => ({ id, nombre }));
  } else {
    ({ equipos } = await api("/empresas"));
  }
  const respuestas = await Promise.allSettled(equipos.map((e) => api(`/telemetria/${encodeURIComponent(e.id)}/ultima`)));
  const marcas = respuestas.flatMap((respuesta, i) =>
    respuesta.status === "fulfilled"
      ? [{
          id: equipos[i].id,
          nombre: equipos[i].nombre,
          lat: respuesta.value.latitud,
          lng: respuesta.value.longitud,
          estado: respuesta.value.fueraGeocerca ? "alerta" : respuesta.value.sinSenal ? "sin-senal" : "activa",
        }]
      : [],
  );
  const obras = respuestas.flatMap((respuesta, i) =>
    respuesta.status === "fulfilled" && respuesta.value.destino
      ? [{
          id: `${equipos[i].id} · obra`,
          nombre: respuesta.value.destino.nombre,
          lat: respuesta.value.destino.latitud,
          lng: respuesta.value.destino.longitud,
          estado: "destino",
        }]
      : [],
  );
  mapa.ponerMarcadores([...marcas, ...obras]);
  mapa.ajustar();
  $("#codigos-equipos").replaceChildren(...equipos.map((e) => new Option(e.nombre, e.id)));
  $("#resumen-mapa").textContent = marcas.length
    ? `${marcas.length} equipo(s) en el mapa`
    : perfil === "cliente"
      ? "No tienes equipos alquilados hoy."
      : "Ningún equipo reportó su posición todavía.";
}

export const mapa = crearMapa($("#mapa"), (codigo) => {
  if (codigo.includes("obra")) {
    return;
  }
  $("#form-telemetria").equipoId.value = codigo;
  $("#form-telemetria").requestSubmit();
});
