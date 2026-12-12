import { $, $$, avisar } from "../nucleo/dom.js";
import { estado } from "../nucleo/estado.js";
import { nombre, roles, token } from "../servicios/auth.js";
import { recargarAdmin } from "./administrador.js";
import { buscar } from "./catalogo.js";
import { cancelarEdicion, cargarFlota, cargarPanel } from "./empresa.js";
import { mostrarFicha } from "./ficha.js";
import { cargarMapa, mapa } from "./monitoreo.js";
import { traerNotificaciones } from "./notificaciones.js";
import { listarReservas } from "./reservas.js";

const VISTAS = ["inicio", "acceso", "catalogo", "equipo", "panel", "publicar", "reservas", "telemetria", "empresas", "empresa", "clientes", "historial", "configuracion"];
const SOLO_ADMIN = ["empresas", "empresa", "clientes", "historial", "configuracion"];
const SIN_ADMIN = ["inicio", "catalogo", "publicar", "telemetria"];
const FORMULARIOS = ["ingresar", "registro", "confirmar", "recuperar", "restablecer", "verificar"];

const PRIVADAS = ["catalogo", "equipo", "panel", "publicar", "reservas", "telemetria", "empresas", "empresa", "clientes", "historial", "configuracion"];

const PERFILES = {
  cliente: { reservas: "Mis reservas" },
  empresa: { reservas: "Reservas recibidas", flota: "Mi flota", titulo: "Tus equipos publicados", panel: "Administra tu empresa" },
  administrador: { reservas: "Reservas", flota: "Equipos", titulo: "Equipos publicados", panel: "Resumen de la plataforma" },
};

export function navegar() {
  const [pedida, parametro] = (location.hash.slice(1) || "inicio").split("/");
  const conSesion = Boolean(token());
  const permisos = conSesion ? roles() : {};
  let ruta = [...VISTAS, ...FORMULARIOS].includes(pedida) && pedida !== "acceso" ? pedida : "inicio";
  if (PRIVADAS.includes(ruta) && !conSesion) {
    estado.destino = ruta;
    avisar("Inicia sesión para continuar");
    location.replace("#ingresar");
    return;
  }
  if (["inicio", "catalogo", "equipo"].includes(ruta) && permisos.perfil === "empresa") {
    location.replace("#panel");
    return;
  }
  if (permisos.perfil === "cliente" && ruta === "inicio") {
    location.replace("#catalogo");
    return;
  }
  if (permisos.administrador && SIN_ADMIN.includes(ruta)) {
    location.replace("#panel");
    return;
  }
  if (!permisos.administrador && SOLO_ADMIN.includes(ruta)) {
    location.replace(conSesion ? "#catalogo" : "#inicio");
    return;
  }
  if (
    (["panel", "publicar"].includes(ruta) && !permisos.empresa) ||
    (FORMULARIOS.includes(ruta) && conSesion)
  ) {
    location.replace("#catalogo");
    return;
  }
  const vista = FORMULARIOS.includes(ruta) ? "acceso" : ruta;
  for (const nombreVista of VISTAS) {
    $(`#vista-${nombreVista}`).hidden = nombreVista !== vista;
  }
  $$("[data-formulario]").forEach((formulario) => (formulario.hidden = formulario.dataset.formulario !== ruta));
  const marcada = { equipo: permisos.administrador ? "empresas" : "catalogo", empresa: "empresas" }[ruta] || ruta;
  $$("[data-enlace]").forEach((enlace) => enlace.classList.toggle("activo", enlace.dataset.enlace === marcada));
  $$("[data-sesion]").forEach((nodo) => (nodo.hidden = (nodo.dataset.sesion === "si") !== conSesion));
  $$('[data-rol="empresa"]').forEach((nodo) => (nodo.hidden = !permisos.empresa));
  $$('[data-rol="administrador"]').forEach((nodo) => (nodo.hidden = !permisos.administrador));
  $$('[data-enlace="inicio"], a[href="#catalogo"], .explorar').forEach((nodo) => (nodo.hidden = ["empresa", "administrador"].includes(permisos.perfil)));
  $$('[data-enlace="inicio"], .explorar a[href="#inicio"]').forEach((nodo) => (nodo.hidden ||= conSesion));
  if (permisos.administrador) {
    SIN_ADMIN.forEach((nombreRuta) => $$(`[data-enlace="${nombreRuta}"]`).forEach((nodo) => (nodo.hidden = true)));
  }
  $("#lista-campana").hidden = true;
  $("#campana").setAttribute("aria-expanded", "false");
  $("#form-publicar").empresaId.required = Boolean(permisos.administrador);
  aplicarPerfil(permisos.perfil);
  $("#usuario").textContent = conSesion ? nombre() : "";
  scrollTo({ top: 0, behavior: "instant" });
  if (ruta === "catalogo") {
    buscar().catch((error) => avisar(error.message));
  }
  if (ruta === "equipo") {
    mostrarFicha(decodeURIComponent(parametro || "")).catch((error) => avisar(error.message));
  }
  cancelarEdicion();
  if (ruta === "panel") {
    cargarPanel().catch((error) => avisar(error.message));
  }
  if (SOLO_ADMIN.includes(ruta)) {
    recargarAdmin().catch((error) => avisar(error.message));
  }
  if (conSesion) {
    traerNotificaciones().catch(() => {});
  }
  if (ruta === "publicar") {
    cargarFlota().catch((error) => avisar(error.message));
  }
  if (ruta === "reservas") {
    listarReservas().catch((error) => avisar(error.message));
  }
  if (ruta === "telemetria") {
    mapa.redimensionar();
    cargarMapa().catch((error) => avisar(error.message));
  }
}

function aplicarPerfil(perfil) {
  if (!perfil) {
    delete document.documentElement.dataset.perfil;
    return;
  }
  const textos = PERFILES[perfil];
  document.documentElement.dataset.perfil = perfil;
  $('[data-enlace="panel"] span').textContent = perfil === "administrador" ? "Dashboard" : "Panel";
  $("#sobretitulo-panel").textContent = perfil === "administrador" ? "Dashboard" : "Panel";
  $("#titulo-monitoreo").textContent = perfil === "cliente" ? "Ubicación de tus equipos reservados" : "Ubicación de tus equipos";
  $('[data-enlace="reservas"] span').textContent = textos.reservas;
  $('[data-enlace="publicar"] span').textContent = textos.flota || "";
  $("#titulo-reservas").textContent = textos.reservas;
  $("#sobretitulo-flota").textContent = textos.flota || "";
  $("#titulo-flota").textContent = textos.titulo || "";
  $("#titulo-panel").textContent = textos.panel || "";
}

export function aplicarTema(tema) {
  document.documentElement.dataset.tema = tema;
  try {
    localStorage.setItem("terrafleet.tema", tema);
  } catch {
    return;
  }
}

export function temaGuardado() {
  try {
    return localStorage.getItem("terrafleet.tema");
  } catch {
    return null;
  }
}
