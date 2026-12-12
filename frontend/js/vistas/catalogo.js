import { $, avisar, conIcono, crearBoton, elemento, icono, vector } from "../nucleo/dom.js";
import { estado } from "../nucleo/estado.js";
import { fechaCorta, hora, importe, UNIDAD } from "../nucleo/formato.js";
import { api } from "../servicios/api.js";
import { abrirTerminos } from "./empresa.js";

const DIBUJOS = {
  "cargador frontal": "cargador",
  minicargador: "cargador",
  "rodillo compactador": "rodillo",
  montacargas: "montacargas",
};

let consultaActual = 0;

export function etiquetas(equipo) {
  const lista = elemento("div");
  lista.className = "etiquetas";
  const operador = elemento("span");
  operador.append(icono("operador"), equipo.con_operador ? "Con operador" : "Sin operador");
  operador.className = `etiqueta ${equipo.con_operador ? "operador" : ""}`;
  const cobro = elemento("span");
  cobro.append(icono("reloj"), `Por ${UNIDAD[equipo.unidad] || "día"}`);
  cobro.className = `etiqueta cobro-${equipo.unidad || "dia"}`;
  lista.append(cobro, operador);
  if (equipo.mantenimiento_hasta) {
    const taller = elemento("span");
    taller.append(icono("mantenimiento"), `En mantenimiento hasta el ${fechaCorta(equipo.mantenimiento_hasta)}`);
    taller.className = "etiqueta taller";
    lista.append(taller);
  }
  return lista;
}

export function crearFoto(equipo) {
  const marco = elemento("div");
  marco.className = "foto";
  const dibujo = vector("svg", { viewBox: "0 0 120 80", "aria-hidden": "true" });
  dibujo.append(vector("use", { href: `#maquina-${DIBUJOS[equipo.categoria.toLowerCase()] || "excavadora"}` }));
  const foto = elemento("img");
  foto.alt = equipo.nombre;
  foto.addEventListener("error", () => foto.remove(), { once: true });
  foto.src = equipo.foto;
  marco.append(dibujo, foto, elemento("span", equipo.categoria));
  return marco;
}

export function crearTarjeta(equipo, orden) {
  const tarjeta = elemento("article");
  tarjeta.className = "equipo editable";
  tarjeta.style.animationDelay = `${orden * 60}ms`;
  tarjeta.title = `Ver la ficha de ${equipo.nombre}`;
  tarjeta.addEventListener("click", () => (location.hash = `equipo/${encodeURIComponent(equipo.id)}`));
  const precio = elemento("div");
  precio.className = "precio";
  const boton = elemento("button");
  boton.append(icono("flecha"));
  boton.type = "button";
  boton.setAttribute("aria-label", `Ver la ficha de ${equipo.nombre}`);
  precio.append(importe(equipo), boton);
  const terminos = crearBoton("Términos y condiciones", () => abrirTerminos(equipo.empresa_id).catch((e) => avisar(e.message)), "enlace");
  terminos.addEventListener("click", (evento) => evento.stopPropagation());
  const ficha = elemento("div");
  ficha.className = "ficha";
  ficha.append(
    elemento("h3", equipo.nombre),
    conIcono("p", "etiqueta", `${equipo.marca} · ${equipo.id}`),
    conIcono("p", "ciudad", equipo.ciudad),
    conIcono("p", "empresas", equipo.empresa),
    etiquetas(equipo),
    elemento("p", equipo.descripcion),
    terminos,
    precio,
  );
  tarjeta.append(crearFoto(equipo), ficha);
  return tarjeta;
}

export function textoOcupado(r) {
  if (r.estado === "mantenimiento") {
    return `En mantenimiento del ${fechaCorta(r.fecha_inicio)} al ${fechaCorta(r.fecha_fin)}`;
  }
  if (r.por_horas) {
    return `Ocupado el ${fechaCorta(r.fecha_inicio)} de ${hora(r.hora_inicio)} a ${hora(r.hora_fin)} (${r.estado})`;
  }
  return `Ocupado del ${fechaCorta(r.fecha_inicio)} al ${fechaCorta(r.fecha_fin)} (${r.estado})`;
}

export function validarFiltros() {
  const { tarifaMin, tarifaMax } = $("#form-filtros");
  const minimo = Number(tarifaMin.value);
  const maximo = Number(tarifaMax.value);
  tarifaMax.min = tarifaMin.value || 1;
  const error =
    tarifaMin.value && tarifaMax.value && maximo < minimo
      ? "La tarifa máxima no puede ser menor que la mínima"
      : [tarifaMin, tarifaMax].some((c) => c.value && (Number(c.value) < 1 || Number(c.value) > 50000))
        ? "Las tarifas van de S/ 1 a S/ 50 000"
        : "";
  tarifaMax.setCustomValidity(error);
  $("#error-filtros").textContent = error;
  $("#error-filtros").hidden = !error;
  return !error;
}

export async function buscar() {
  if (!validarFiltros()) {
    return;
  }
  const turno = ++consultaActual;
  const filtros = new URLSearchParams();
  for (const [campo, valor] of new FormData($("#form-filtros"))) {
    if (valor.trim()) {
      filtros.set(campo, valor.trim());
    }
  }
  filtros.set("pagina", estado.pagina);
  $("#equipos").replaceChildren(
    ...Array.from({ length: 4 }, () => Object.assign(elemento("div"), { className: "esqueleto" })),
  );
  let datos;
  try {
    datos = await api(`/equipos?${filtros}`);
  } catch (error) {
    if (turno === consultaActual) {
      $("#equipos").replaceChildren();
    }
    throw error;
  }
  if (turno !== consultaActual) {
    return;
  }
  const vacio = elemento("p", "No hay equipos con esos filtros.");
  vacio.className = "vacio";
  $("#equipos").replaceChildren(...(datos.equipos.length ? datos.equipos.map(crearTarjeta) : [vacio]));
  $("#resumen").textContent = `${datos.total} equipo(s)`;
  $("#pagina").textContent = `Página ${datos.pagina}`;
  $("#anterior").disabled = datos.pagina <= 1;
  $("#siguiente").disabled = !datos.hayMas;
}
