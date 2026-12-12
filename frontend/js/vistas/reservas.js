import { crearMapa } from "../componentes/mapa.js";
import { $, $$, avisar, crearBoton, elemento } from "../nucleo/dom.js";
import { estado } from "../nucleo/estado.js";
import { fechaCorta, hora, manana, restante, soles, sumarDias, UNIDAD } from "../nucleo/formato.js";
import { api } from "../servicios/api.js";
import { roles } from "../servicios/auth.js";
import { cargarConsola } from "./administrador.js";
import { textoOcupado } from "./catalogo.js";

const CIUDADES = {
  Trujillo: [-8.1116, -79.0288],
  Piura: [-5.1945, -80.6328],
  Lima: [-12.0464, -77.0428],
  Chimbote: [-9.0745, -78.5936],
};

function llenarHoras(formulario, apertura = 0, cierre = 24) {
  formulario.querySelectorAll("[data-horas]").forEach((lista) => {
    const desde = lista.dataset.horas === "inicio" ? apertura : apertura + 1;
    const hasta = lista.dataset.horas === "inicio" ? cierre - 1 : cierre;
    lista.replaceChildren(
      new Option("Elige", ""),
      ...Array.from({ length: hasta - desde + 1 }, (_, i) => new Option(hora(desde + i), desde + i)),
    );
    lista.required = true;
  });
}

export function horario(equipo) {
  return `${hora(equipo.hora_apertura ?? 0)} a ${hora(equipo.hora_cierre ?? 24)}`;
}

function faltaAnticipacion(fecha, horaInicio) {
  const comienzo = Date.parse(`${fecha}T${hora(horaInicio)}:00-05:00`);
  return comienzo < Date.now() + 24 * 3600e3;
}

export function calcularTotal() {
  const formulario = $("#form-reserva");
  const { fechaInicio, fechaFin, horaInicio, horaFin } = formulario;
  const porHoras = estado.equipoElegido.unidad === "hora";
  fechaInicio.min = manana();
  fechaInicio.max = sumarDias(fechaInicio.min, 365);
  fechaInicio.setCustomValidity(
    fechaInicio.value && fechaInicio.value < fechaInicio.min ? "Se reserva con al menos un día de anticipación: elige desde mañana" : "",
  );
  const primera = fechaInicio.value || fechaInicio.min;
  let cantidad = 0;
  if (porHoras) {
    fechaFin.value = fechaInicio.value;
    cantidad = Number(horaFin.value) - Number(horaInicio.value);
    horaFin.setCustomValidity(horaInicio.value && horaFin.value && cantidad < 1 ? "La hora de fin debe ser posterior a la de inicio" : "");
    const pronto = fechaInicio.value && horaInicio.value !== "" && faltaAnticipacion(fechaInicio.value, Number(horaInicio.value));
    horaInicio.setCustomValidity(pronto ? "Se reserva con al menos 24 horas de anticipación: elige una hora posterior" : "");
    $("#aviso-horas").textContent = pronto ? "Debe haber al menos 24 horas entre ahora y el inicio del alquiler." : "";
  } else {
    fechaFin.min = sumarDias(primera, estado.equipoElegido.dias_minimos - 1);
    fechaFin.max = sumarDias(primera, estado.equipoElegido.dias_maximos - 1);
    cantidad = (Date.parse(fechaFin.value) - Date.parse(fechaInicio.value)) / 864e5 + 1;
  }
  const valido = cantidad >= 1 && (!porHoras || (horaInicio.value && horaFin.value && fechaInicio.value));
  $("#dias").textContent = valido ? `${cantidad} ${porHoras ? "hora(s)" : "día(s)"}` : porHoras ? "Elige la fecha y las horas" : "Elige las fechas";
  $("#total").textContent = valido ? soles(cantidad * estado.equipoElegido.tarifa_dia) : "";
}

function kilometros(a, b) {
  const rad = Math.PI / 180;
  const h = Math.sin(((b[0] - a[0]) * rad) / 2) ** 2 + Math.cos(a[0] * rad) * Math.cos(b[0] * rad) * Math.sin(((b[1] - a[1]) * rad) / 2) ** 2;
  return 12742 * Math.asin(Math.sqrt(h));
}

function marcarObra(lat, lng) {
  const base = CIUDADES[estado.equipoElegido?.ciudad] || CIUDADES.Trujillo;
  const distancia = kilometros(base, [lat, lng]);
  if (distancia > 150) {
    estado.obraElegida = null;
    mapaObra.ponerMarcadores([]);
    $("#punto-obra").textContent = `Ese punto está a ${Math.round(distancia)} km de ${estado.equipoElegido.ciudad}: la obra debe estar a 150 km como máximo del equipo.`;
    $("#punto-obra").classList.add("error-campo");
    return;
  }
  estado.obraElegida = { lat, lng };
  mapaObra.ponerMarcadores([{ id: "obra", nombre: "Lugar de la obra", lat, lng, estado: "destino" }]);
  $("#punto-obra").textContent = `Obra marcada a ${Math.round(distancia)} km de ${estado.equipoElegido.ciudad}. Toca otra vez para moverla.`;
  $("#punto-obra").classList.remove("error-campo");
}

export async function verFechas() {
  const formulario = $("#form-reserva");
  const desde = formulario.fechaInicio.value;
  const filtros = desde ? `?${new URLSearchParams({ desde })}` : "";
  const datos = await api(`/disponibilidad/${encodeURIComponent(estado.equipoElegido.id)}${filtros}`);
  const filas = datos.ocupado.map((r) => elemento("li", textoOcupado(r)));
  $("#ocupado").replaceChildren(
    ...(filas.length ? filas : [elemento("li", `Libre del ${fechaCorta(datos.desde)} al ${fechaCorta(datos.hasta)}`)]),
  );
}

export function abrirReserva(equipo) {
  estado.equipoElegido = equipo;
  estado.claveReserva = crypto.randomUUID();
  const formulario = $("#form-reserva");
  formulario.reset();
  llenarHoras(formulario, equipo.hora_apertura ?? 0, equipo.hora_cierre ?? 24);
  const porHoras = equipo.unidad === "hora";
  $("#campo-fin").hidden = porHoras;
  $("#campo-horas").hidden = !porHoras;
  $("#etiqueta-inicio").textContent = porHoras ? "Fecha" : "Desde";
  formulario.horaInicio.disabled = formulario.horaFin.disabled = !porHoras;
  $("#form-reserva [type=submit]").textContent = "Reservar";
  const plazo = porHoras
    ? `Alquiler por horas dentro de un mismo día, de ${horario(equipo)}, con 24 horas de anticipación.`
    : `Alquiler de ${equipo.dias_minimos} a ${equipo.dias_maximos} días, desde mañana como pronto.`;
  $("#condiciones").textContent = `Condiciones de ${equipo.empresa}: ${equipo.condiciones || "sin condiciones adicionales"} ${plazo}`;
  $("#operador-reserva").textContent = equipo.con_operador
    ? "Incluye operador: su pago ya está dentro de la tarifa."
    : "No incluye operador: debes llevar a tu propio operador.";
  $("#titulo-reserva").textContent = equipo.nombre;
  $("#detalle-reserva").textContent = `${equipo.empresa} · ${equipo.marca} · ${equipo.ciudad} · ${soles(equipo.tarifa_dia)} por ${UNIDAD[equipo.unidad] || "día"}`;
  $("#ocupado").replaceChildren();
  estado.obraElegida = null;
  mapaObra.ponerMarcadores([]);
  $("#punto-obra").textContent = "Toca el mapa para marcar dónde se usará el equipo.";
  calcularTotal();
  $("#dialogo-reserva").showModal();
  const [lat, lng] = CIUDADES[equipo.ciudad] || CIUDADES.Trujillo;
  mapaObra.redimensionar();
  mapaObra.centrar(lat, lng, 12);
  verFechas().catch((error) => avisar(error.message));
}

export function actualizarRelojes() {
  let vencio = false;
  $$("[data-vence]").forEach((nodo) => {
    if (!nodo.dataset.vence) {
      return;
    }
    const vence = Number(nodo.dataset.vence);
    if (vence * 1000 <= Date.now()) {
      nodo.textContent = "Plazo vencido";
      nodo.closest("form, article")?.querySelectorAll("button[data-pagar], #form-pago [type=submit]").forEach((b) => (b.disabled = true));
      vencio ||= nodo.closest(".fila-reserva") !== null && !nodo.dataset.avisado;
      nodo.dataset.avisado = "si";
    } else {
      nodo.textContent = restante(vence);
    }
  });
  if (vencio && location.hash === "#reservas") {
    setTimeout(() => listarReservas().catch(() => {}), 1500);
  }
}

export function abrirPago(reserva) {
  estado.reservaPago = reserva;
  $("#form-pago").reset();
  $("#form-pago [type=submit]").disabled = false;
  $("#detalle-pago").textContent = `${reserva.equipo}: la reserva está separada a tu nombre. Si no pagas a tiempo se cancela y el equipo queda libre.`;
  $("#monto-pago").textContent = soles(reserva.monto);
  $("#cuenta-pago").dataset.vence = reserva.vence;
  delete $("#cuenta-pago").dataset.avisado;
  actualizarRelojes();
  $("#dialogo-pago").showModal();
}

function abrirCancelacion(reserva) {
  estado.reservaCancelar = reserva;
  $("#form-cancelar").reset();
  $("#detalle-cancelar").textContent = `${reserva.equipo} · ${reserva.cliente_correo} · ${soles(reserva.monto)} (${reserva.estado === "confirmada" ? "pagada" : "sin pagar"})`;
  $("#dialogo-cancelar").showModal();
}

function crearFila(reserva) {
  const fila = elemento("article");
  fila.className = "fila-reserva";
  const porPagar = reserva.estado === "pendiente" && !reserva.encolada;
  const estado = elemento("span", porPagar ? "por pagar" : reserva.estado === "pendiente" ? "procesando pago" : reserva.estado);
  estado.className = `estado ${reserva.estado}`;
  const equipo = elemento("div");
  equipo.append(elemento("strong", reserva.equipo), elemento("small", reserva.equipo_id));
  const cliente = elemento("div");
  cliente.append(elemento("span", reserva.cliente_correo));
  if (reserva.modificado_por) {
    cliente.append(elemento("small", `Último cambio: ${reserva.modificado_por}`));
  }
  if (reserva.destino) {
    equipo.append(elemento("small", `Obra: ${reserva.destino}`));
  }
  const dias = (Date.parse(reserva.fecha_fin) - Date.parse(reserva.fecha_inicio)) / 864e5 + 1;
  const fechas = elemento("div");
  if (reserva.por_horas) {
    fechas.append(
      elemento("span", `${fechaCorta(reserva.fecha_inicio)} · ${hora(reserva.hora_inicio)}–${hora(reserva.hora_fin)}`),
      elemento("small", `${reserva.hora_fin - reserva.hora_inicio} hora(s)`),
    );
  } else {
    fechas.append(
      elemento("span", `${fechaCorta(reserva.fecha_inicio)} → ${fechaCorta(reserva.fecha_fin)}`),
      elemento("small", `${dias} día(s)`),
    );
  }
  if (reserva.motivo_cancelacion) {
    cliente.append(elemento("small", `Motivo: ${reserva.motivo_cancelacion}`));
    equipo.append(elemento("small", reserva.reembolso ? `Devolución: ${soles(reserva.reembolso)}` : "Sin cobro que devolver"));
  }
  const acciones = elemento("div");
  acciones.className = "acciones";
  const hoy = new Date().toLocaleDateString("en-CA", { timeZone: "America/Lima" });
  const administrador = roles().administrador && reserva.fecha_fin >= hoy;
  if (administrador && reserva.estado === "confirmada") {
    acciones.append(crearBoton("Modificar", () => abrirCambio(reserva)));
  }
  if (administrador && ["pendiente", "confirmada"].includes(reserva.estado)) {
    acciones.append(crearBoton("Cancelar (excepcional)", () => abrirCancelacion(reserva), "secundario peligro"));
  }
  if (porPagar && roles().perfil === "cliente") {
    const reloj = elemento("small");
    reloj.dataset.vence = reserva.vence;
    reloj.className = "reloj";
    const pagarAhora = crearBoton("Pagar", () => abrirPago(reserva));
    pagarAhora.dataset.pagar = "si";
    acciones.append(pagarAhora, reloj);
  }
  const limite = new Date(Date.parse(hoy) + 2 * 864e5).toISOString().slice(0, 10);
  const propia = roles().perfil === "cliente" && reserva.fecha_inicio >= limite;
  if (propia && ["pendiente", "confirmada"].includes(reserva.estado) && !porPagar) {
    acciones.append(
      crearBoton("Cancelar", () => eliminarReserva(reserva).catch((error) => avisar(error.message)), "secundario"),
    );
  }
  fila.append(estado, equipo);
  if (roles().perfil !== "cliente") {
    fila.append(cliente);
  }
  fila.append(fechas, elemento("strong", soles(reserva.monto)), acciones);
  return fila;
}

export function pintarReservas(reservas, contenedor) {
  const columnas = ["Estado", "Equipo", ...(roles().perfil === "cliente" ? [] : ["Cliente"]), "Fechas", "Monto", ""];
  const cabecera = elemento("div");
  cabecera.className = "cabecera-reservas";
  cabecera.append(...columnas.map((titulo) => elemento("span", titulo)));
  const vacio = elemento("p", "Todavía no hay reservas.");
  contenedor.dataset.perfil = roles().perfil;
  contenedor.replaceChildren(...(reservas.length ? [cabecera, ...reservas.map(crearFila)] : [vacio]));
  actualizarRelojes();
}

export async function listarReservas() {
  if (roles().administrador && location.hash.startsWith("#panel")) {
    await cargarConsola();
    return;
  }
  const { reservas } = await api("/reservas");
  pintarReservas(reservas, $("#reservas"));
}

function abrirCambio(reserva) {
  estado.reservaElegida = reserva;
  const formulario = $("#form-modificar");
  llenarHoras(formulario);
  formulario.fechaInicio.value = reserva.fecha_inicio;
  formulario.fechaFin.value = reserva.fecha_fin;
  $("#fin-modificar").hidden = Boolean(reserva.por_horas);
  $("#horas-modificar").hidden = !reserva.por_horas;
  formulario.horaInicio.disabled = formulario.horaFin.disabled = !reserva.por_horas;
  formulario.horaInicio.value = reserva.por_horas ? reserva.hora_inicio : "";
  formulario.horaFin.value = reserva.por_horas ? reserva.hora_fin : "";
  $("#detalle-modificar").textContent = `${reserva.equipo} · ${reserva.cliente_correo}`;
  $("#dialogo-modificar").showModal();
}

async function eliminarReserva(reserva) {
  const pagada = reserva.estado === "confirmada";
  if (!confirm(`¿Cancelar tu reserva de ${reserva.equipo}?${pagada ? ` Se te devolverán ${soles(reserva.monto)}.` : ""}`)) {
    return;
  }
  const resultado = await api(`/reservas/${reserva.id}`, { metodo: "DELETE" });
  avisar(resultado.reembolso ? `Reserva cancelada. Se devolvieron ${soles(resultado.reembolso)} a tu tarjeta.` : "Reserva cancelada, las fechas quedaron libres");
  await listarReservas();
}

const mapaObra = crearMapa($("#mapa-obra"), () => {}, { alTocar: marcarObra });
