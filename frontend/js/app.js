import { api } from "./api.js";
import { cargarConfiguracion, confirmar, ingresar, nombre, registrar, roles, salir, token } from "./auth.js";

const $ = (selector) => document.querySelector(selector);
const $$ = (selector) => document.querySelectorAll(selector);
const VISTAS = ["inicio", "acceso", "catalogo", "publicar", "telemetria"];
const FORMULARIOS = ["ingresar", "registro", "confirmar"];
const PRIVADAS = ["catalogo", "publicar", "telemetria"];
const DIBUJOS = {
  "cargador frontal": "cargador",
  minicargador: "cargador",
  "rodillo compactador": "rodillo",
  montacargas: "montacargas",
};
const REGLAS = {
  largo: (clave) => clave.length >= 8,
  mayuscula: (clave) => /[A-Z]/.test(clave),
  minuscula: (clave) => /[a-z]/.test(clave),
  numero: (clave) => /[0-9]/.test(clave),
  espacios: (clave) => clave !== "" && clave === clave.trim(),
};

let pagina = 1;
let equipoElegido;
let claveReserva;
let temporizador;
let espera;
let consultaActual = 0;
let destino = "catalogo";

function avisar(mensaje) {
  const aviso = $("#aviso");
  const dialogo = $("#dialogo-reserva");
  (dialogo.open ? dialogo : document.body).append(aviso);
  aviso.textContent = mensaje;
  aviso.hidden = false;
  clearTimeout(temporizador);
  temporizador = setTimeout(() => (aviso.hidden = true), 6000);
}

function navegar() {
  const pedida = location.hash.slice(1) || "inicio";
  const conSesion = Boolean(token());
  const permisos = conSesion ? roles() : {};
  let ruta = [...VISTAS, ...FORMULARIOS].includes(pedida) && pedida !== "acceso" ? pedida : "inicio";
  if (PRIVADAS.includes(ruta) && !conSesion) {
    destino = ruta;
    avisar("Inicia sesión para continuar");
    location.replace("#ingresar");
    return;
  }
  if ((ruta === "publicar" && !permisos.empresa) || (FORMULARIOS.includes(ruta) && conSesion)) {
    location.replace("#catalogo");
    return;
  }
  const vista = FORMULARIOS.includes(ruta) ? "acceso" : ruta;
  for (const nombreVista of VISTAS) {
    $(`#vista-${nombreVista}`).hidden = nombreVista !== vista;
  }
  $$("[data-formulario]").forEach((formulario) => (formulario.hidden = formulario.dataset.formulario !== ruta));
  $$("[data-enlace]").forEach((enlace) => enlace.classList.toggle("activo", enlace.dataset.enlace === ruta));
  $$("[data-sesion]").forEach((nodo) => (nodo.hidden = (nodo.dataset.sesion === "si") !== conSesion));
  $('[data-rol="empresa"]').hidden = !permisos.empresa;
  const campoEmpresa = $('[data-rol="administrador"]');
  campoEmpresa.hidden = !permisos.administrador;
  campoEmpresa.querySelector("input").required = Boolean(permisos.administrador);
  $("#usuario").textContent = conSesion ? nombre() : "";
  scrollTo({ top: 0, behavior: "instant" });
  if (ruta === "catalogo") {
    buscar().catch((error) => avisar(error.message));
  }
}

function elemento(etiqueta, texto) {
  const nodo = document.createElement(etiqueta);
  if (texto !== undefined) {
    nodo.textContent = texto;
  }
  return nodo;
}

function alEnviar(selector, accion) {
  $(selector).addEventListener("submit", async (evento) => {
    evento.preventDefault();
    const formulario = evento.target;
    const boton = formulario.querySelector("[type=submit]");
    boton.disabled = true;
    try {
      await accion(Object.fromEntries(new FormData(formulario)), formulario);
    } catch (error) {
      avisar(error.message);
    } finally {
      boton.disabled = false;
    }
  });
}

function soles(valor) {
  return `S/ ${Number(valor).toLocaleString("es-PE", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
}

function vector(etiqueta, atributos) {
  const nodo = document.createElementNS("http://www.w3.org/2000/svg", etiqueta);
  Object.entries(atributos).forEach(([clave, valor]) => nodo.setAttribute(clave, valor));
  return nodo;
}

function crearTarjeta(equipo, orden) {
  const tarjeta = elemento("article");
  tarjeta.className = "equipo";
  tarjeta.style.animationDelay = `${orden * 60}ms`;
  const marco = elemento("div");
  marco.className = "foto";
  const dibujo = vector("svg", { viewBox: "0 0 120 80", "aria-hidden": "true" });
  dibujo.append(vector("use", { href: `#maquina-${DIBUJOS[equipo.categoria.toLowerCase()] || "excavadora"}` }));
  const foto = elemento("img");
  foto.alt = equipo.nombre;
  foto.addEventListener("error", () => foto.remove(), { once: true });
  foto.src = equipo.foto;
  marco.append(dibujo, foto, elemento("span", equipo.categoria));
  const precio = elemento("div");
  precio.className = "precio";
  const importe = elemento("div");
  importe.append(elemento("strong", soles(equipo.tarifa_dia)), elemento("small", "/ día"));
  const boton = elemento("button", "→");
  boton.type = "button";
  boton.setAttribute("aria-label", `Ver fechas y reservar ${equipo.nombre}`);
  boton.addEventListener("click", () => abrirReserva(equipo));
  precio.append(importe, boton);
  const ficha = elemento("div");
  ficha.className = "ficha";
  ficha.append(
    elemento("h3", equipo.nombre),
    elemento("p", `${equipo.marca} · ${equipo.id}`),
    elemento("p", `📍 ${equipo.ciudad} · ${equipo.empresa}`),
    elemento("p", equipo.descripcion),
    precio,
  );
  tarjeta.append(marco, ficha);
  return tarjeta;
}

async function buscar() {
  const turno = ++consultaActual;
  const filtros = new URLSearchParams();
  for (const [campo, valor] of new FormData($("#form-filtros"))) {
    if (valor.trim()) {
      filtros.set(campo, valor.trim());
    }
  }
  filtros.set("pagina", pagina);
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

function calcularTotal() {
  const { fechaInicio, fechaFin } = $("#form-reserva");
  fechaInicio.min = new Date().toLocaleDateString("en-CA");
  fechaFin.min = fechaInicio.value || fechaInicio.min;
  const dias = (Date.parse(fechaFin.value) - Date.parse(fechaInicio.value)) / 864e5 + 1;
  const valido = dias >= 1;
  $("#dias").textContent = valido ? `${dias} día(s)` : "Elige las fechas";
  $("#total").textContent = valido ? soles(dias * equipoElegido.tarifa_dia) : "";
}

async function verFechas() {
  const formulario = $("#form-reserva");
  const desde = formulario.fechaInicio.value;
  const filtros = desde ? `?${new URLSearchParams({ desde })}` : "";
  const datos = await api(`/disponibilidad/${encodeURIComponent(equipoElegido.id)}${filtros}`);
  const filas = datos.ocupado.map((r) => elemento("li", `Ocupado del ${r.fecha_inicio} al ${r.fecha_fin} (${r.estado})`));
  $("#ocupado").replaceChildren(
    ...(filas.length ? filas : [elemento("li", `Libre del ${datos.desde} al ${datos.hasta}`)]),
  );
}

function abrirReserva(equipo) {
  equipoElegido = equipo;
  claveReserva = crypto.randomUUID();
  $("#form-reserva").reset();
  $("#titulo-reserva").textContent = equipo.nombre;
  $("#detalle-reserva").textContent = `${equipo.marca} · ${equipo.ciudad} · ${soles(equipo.tarifa_dia)} por día`;
  $("#ocupado").replaceChildren();
  calcularTotal();
  $("#dialogo-reserva").showModal();
  verFechas().catch((error) => avisar(error.message));
}

function dibujarRuta(puntos) {
  const lienzo = $("#ruta");
  lienzo.toggleAttribute("hidden", puntos.length < 2);
  if (puntos.length < 2) {
    return;
  }
  const x = puntos.map((p) => p.longitud);
  const y = puntos.map((p) => p.latitud);
  const minimoX = Math.min(...x);
  const minimoY = Math.min(...y);
  const amplitud = Math.max(Math.max(...x) - minimoX, Math.max(...y) - minimoY) || 1;
  const coordenadas = puntos.map(
    (p) => `${40 + ((p.longitud - minimoX) / amplitud) * 520},${320 - ((p.latitud - minimoY) / amplitud) * 280}`,
  );
  const [finalX, finalY] = coordenadas.at(-1).split(",");
  lienzo.replaceChildren(
    vector("polyline", { points: coordenadas.join(" "), pathLength: 1 }),
    vector("circle", { cx: finalX, cy: finalY, r: 8 }),
  );
}

function validarClave() {
  const { clave, repetida } = $("#form-registro");
  let completa = true;
  $$("#requisitos li").forEach((requisito) => {
    const cumple = REGLAS[requisito.dataset.regla](clave.value);
    requisito.classList.toggle("cumple", cumple);
    completa &&= cumple;
  });
  clave.setCustomValidity(completa ? "" : "La contraseña no cumple todos los requisitos");
  repetida.setCustomValidity(repetida.value === clave.value ? "" : "Las contraseñas no coinciden");
}

alEnviar("#form-ingreso", async ({ correo, clave }) => {
  await ingresar(correo, clave);
  $("#form-ingreso").reset();
  location.hash = destino;
  destino = "catalogo";
});

alEnviar("#form-registro", async (datos, formulario) => {
  await registrar(datos);
  $("#form-codigo").correo.value = datos.correo;
  formulario.reset();
  validarClave();
  location.hash = "confirmar";
  avisar("Revise su correo e ingrese el código de confirmación");
});

alEnviar("#form-codigo", async ({ correo, codigo }, formulario) => {
  await confirmar(correo, codigo);
  formulario.reset();
  location.hash = "ingresar";
  avisar("Cuenta confirmada, ya puede ingresar");
});

alEnviar("#form-filtros", async () => {
  pagina = 1;
  await buscar();
});

alEnviar("#form-reserva", async (datos) => {
  const reserva = await api("/reservas", {
    metodo: "POST",
    cuerpo: { ...datos, equipoId: equipoElegido.id, claveIdempotencia: claveReserva },
  });
  claveReserva = crypto.randomUUID();
  $("#dialogo-reserva").close();
  avisar(`Reserva ${reserva.estado} por S/ ${Number(reserva.monto).toFixed(2)}. Recibirá el resultado por correo.`);
});

alEnviar("#form-publicar", async (datos, formulario) => {
  const creado = await api("/equipos", {
    metodo: "POST",
    cuerpo: { ...datos, tarifaDia: Number(datos.tarifaDia) },
  });
  formulario.reset();
  $("#form-foto").equipoId.value = creado.id;
  avisar(`Equipo publicado con el código ${creado.id}`);
});

alEnviar("#form-foto", async ({ equipoId, foto }, formulario) => {
  const destino = await api(`/equipos/${encodeURIComponent(equipoId)}/foto`, {
    metodo: "POST",
    cuerpo: { tipo: foto.type },
  });
  if (foto.size > destino.maximoBytes) {
    throw new Error("La imagen supera los 5 MB");
  }
  const carga = new FormData();
  Object.entries(destino.campos).forEach(([nombre, valor]) => carga.append(nombre, valor));
  carga.append("file", foto);
  const respuesta = await fetch(destino.url, { method: "POST", body: carga });
  if (!respuesta.ok) {
    throw new Error("No se pudo subir la imagen, intente nuevamente");
  }
  formulario.reset();
  $("#muestra").hidden = true;
  avisar("Fotografía cargada");
});

alEnviar("#form-telemetria", async ({ equipoId }) => {
  const base = `/telemetria/${encodeURIComponent(equipoId)}`;
  $("#posicion").hidden = true;
  $("#ruta").toggleAttribute("hidden", true);
  const actual = await api(`${base}/ultima`);
  const mapa = elemento("a", "Abrir en el mapa");
  mapa.href = `https://www.openstreetmap.org/?mlat=${actual.latitud}&mlon=${actual.longitud}#map=15/${actual.latitud}/${actual.longitud}`;
  mapa.target = "_blank";
  mapa.rel = "noopener";
  const { puntos } = await api(`${base}/ruta`);
  const datos = [
    ["Equipo", actual.equipoId],
    ["Última señal", new Date(actual.timestamp).toLocaleString("es-PE")],
    ["Posición", `${actual.latitud.toFixed(5)}, ${actual.longitud.toFixed(5)}`],
    ["Velocidad", `${actual.velocidad} km/h`],
    ["Motor", actual.motor],
    ["Geocerca", actual.fueraGeocerca ? "Fuera de la zona" : "Dentro de la zona"],
    ["Puntos en 24 horas", puntos.length],
  ].map(([titulo, valor]) => {
    const tarjeta = elemento("article");
    tarjeta.append(elemento("span", titulo), elemento("strong", valor));
    return tarjeta;
  });
  $("#posicion").replaceChildren(...datos, mapa);
  $("#posicion").hidden = false;
  dibujarRuta(puntos);
});

function aplicarTema(tema) {
  document.documentElement.dataset.tema = tema;
  try {
    localStorage.setItem("terrafleet.tema", tema);
  } catch {
    return;
  }
}

function temaGuardado() {
  try {
    return localStorage.getItem("terrafleet.tema");
  } catch {
    return null;
  }
}

$("#form-reserva").fechaInicio.addEventListener("change", () => verFechas().catch((e) => avisar(e.message)));
$("#form-reserva").addEventListener("input", calcularTotal);
$("#form-registro").addEventListener("input", validarClave);
$("#cerrar-reserva").addEventListener("click", () => $("#dialogo-reserva").close());
$("#form-filtros").addEventListener("input", (evento) => {
  clearTimeout(espera);
  espera = setTimeout(
    () => {
      pagina = 1;
      buscar().catch((e) => avisar(e.message));
    },
    evento.target.type === "radio" ? 0 : 450,
  );
});
$("#anterior").addEventListener("click", () => {
  pagina -= 1;
  buscar().catch((e) => avisar(e.message));
});
$("#siguiente").addEventListener("click", () => {
  pagina += 1;
  buscar().catch((e) => avisar(e.message));
});
$("#form-foto").foto.addEventListener("change", (evento) => {
  const muestra = $("#muestra");
  const [archivo] = evento.target.files;
  URL.revokeObjectURL(muestra.src);
  muestra.hidden = !archivo;
  if (archivo) {
    muestra.src = URL.createObjectURL(archivo);
  }
});
$$(".ver").forEach((boton) =>
  boton.addEventListener("click", () => {
    const campo = boton.previousElementSibling;
    campo.type = campo.type === "password" ? "text" : "password";
    boton.textContent = campo.type === "password" ? "Ver" : "Ocultar";
  }),
);
$("#tema").addEventListener("click", () =>
  aplicarTema(document.documentElement.dataset.tema === "oscuro" ? "claro" : "oscuro"),
);
$("#salir").addEventListener("click", () => {
  salir();
  location.hash = "inicio";
  location.reload();
});

$$(".dibujo").forEach((marco) => marco.append($("#plantilla-excavadora").content.cloneNode(true)));
const observador = new IntersectionObserver((entradas) =>
  entradas.filter((e) => e.isIntersecting).forEach((e) => e.target.classList.add("visible")),
);
$$(".revelar").forEach((nodo) => observador.observe(nodo));
aplicarTema(temaGuardado() || "claro");

await cargarConfiguracion().catch(() => avisar("No se pudo cargar la configuración"));
addEventListener("hashchange", navegar);
navegar();
