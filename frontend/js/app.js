import { $, $$, alEnviar, avisar, elemento } from "./nucleo/dom.js";
import { estado } from "./nucleo/estado.js";
import { fechaCorta, soles } from "./nucleo/formato.js";
import { api } from "./servicios/api.js";
import {
  cargarConfiguracion,
  confirmar,
  ingresar,
  recuperar,
  reenviarCodigo,
  registrar,
  restablecer,
  salir,
  token,
  verificarSegundoFactor,
} from "./servicios/auth.js";
import { entrar, validarClave } from "./vistas/acceso.js";
import { recargarAdmin } from "./vistas/administrador.js";
import { buscar, validarFiltros } from "./vistas/catalogo.js";
import {
  abrirTerminos,
  ajustarTarifa,
  cancelarEdicion,
  cargarFlota,
  cargarPanel,
  editarEquipo,
  mostrarEditor,
  subirArchivo,
} from "./vistas/empresa.js";
import { mapa } from "./vistas/monitoreo.js";
import { aplicarTema, navegar, temaGuardado } from "./vistas/navegacion.js";
import { marcarLeidas, traerNotificaciones } from "./vistas/notificaciones.js";
import { abrirPago, actualizarRelojes, calcularTotal, listarReservas, verFechas } from "./vistas/reservas.js";

const FASES = {
  empresa: "En la empresa",
  en_camino: "En camino a la obra",
  en_obra: "En la obra",
  regresando: "Regresando a la empresa",
};

let espera;

alEnviar("#form-ingreso", async ({ correo, clave }, formulario) => {
  let resultado;
  try {
    resultado = await ingresar(correo, clave);
  } catch (error) {
    if (error.tipo === "UserNotConfirmedException") {
      $("#form-codigo").correo.value = correo;
      location.hash = "confirmar";
    }
    throw error;
  }
  formulario.reset();
  if (!resultado.segundoFactor) {
    entrar();
    return;
  }
  $("#destino-codigo").textContent = resultado.destino || "tu correo";
  $("#form-verificar").reset();
  location.hash = "verificar";
});

alEnviar("#form-verificar", async ({ codigo }, formulario) => {
  await verificarSegundoFactor(codigo);
  formulario.reset();
  entrar();
});

alEnviar("#form-registro", async (datos, formulario) => {
  await registrar(datos);
  $("#form-codigo").correo.value = datos.correo;
  formulario.reset();
  validarClave(formulario);
  location.hash = "confirmar";
  avisar("Revise su correo e ingrese el código de confirmación");
});

alEnviar("#form-codigo", async ({ correo, codigo }, formulario) => {
  await confirmar(correo, codigo);
  formulario.reset();
  location.hash = "ingresar";
  avisar("Cuenta confirmada, ya puede ingresar");
});

alEnviar("#form-recuperar", async ({ correo }, formulario) => {
  await recuperar(correo);
  formulario.reset();
  $("#form-restablecer").correo.value = correo;
  location.hash = "restablecer";
  avisar("Si la cuenta existe, recibirá un código en su correo");
});

alEnviar("#form-restablecer", async ({ correo, codigo, clave }, formulario) => {
  await restablecer(correo, codigo, clave);
  formulario.reset();
  validarClave(formulario);
  location.hash = "ingresar";
  avisar("Contraseña actualizada, ya puede ingresar");
});

alEnviar("#form-filtros", async () => {
  estado.pagina = 1;
  await buscar();
});

alEnviar("#form-reserva", async (datos) => {
  if (!estado.obraElegida) {
    $("#punto-obra").textContent = "Marca en el mapa el lugar de la obra antes de reservar.";
    $("#punto-obra").classList.add("error-campo");
    throw new Error("Marca en el mapa el lugar de la obra");
  }
  const porHoras = estado.equipoElegido.unidad === "hora";
  const cuerpo = {
    equipoId: estado.equipoElegido.id,
    claveIdempotencia: estado.claveReserva,
    fechaInicio: datos.fechaInicio,
    fechaFin: porHoras ? datos.fechaInicio : datos.fechaFin,
    aceptaCondiciones: datos.aceptaCondiciones === "on",
    destino: datos.destino.trim(),
    destinoLatitud: Number(estado.obraElegida.lat.toFixed(6)),
    destinoLongitud: Number(estado.obraElegida.lng.toFixed(6)),
  };
  if (porHoras) {
    Object.assign(cuerpo, { horaInicio: Number(datos.horaInicio), horaFin: Number(datos.horaFin) });
  }
  const reserva = await api("/reservas", { metodo: "POST", cuerpo });
  estado.claveReserva = crypto.randomUUID();
  $("#dialogo-reserva").close();
  abrirPago({ ...reserva, equipo: estado.equipoElegido.nombre });
});

alEnviar("#form-pago", async ({ tokenPago }) => {
  await api(`/reservas/${estado.reservaPago.id}`, { metodo: "PUT", cuerpo: { accion: "pagar", tokenPago } });
  $("#dialogo-pago").close();
  avisar("Pago enviado. En unos segundos la reserva quedará confirmada y recibirás un correo.");
  if (location.hash === "#reservas") {
    await listarReservas();
  }
});

alEnviar("#form-cuenta", async ({ motivo, detalle }) => {
  const { accion, correo } = estado.cuentaElegida;
  const ruta = `/cuentas/${encodeURIComponent(correo)}`;
  const resultado =
    accion === "eliminar"
      ? await api(ruta, { metodo: "DELETE", cuerpo: { motivo, detalle: detalle.trim() } })
      : await api(ruta, { metodo: "PUT", cuerpo: { accion, motivo, detalle: detalle.trim() } });
  $("#dialogo-cuenta").close();
  const mensajes = {
    advertir: `Advertencia enviada (${resultado.advertencias} en los últimos 180 días)`,
    congelar: `Cuenta congelada${resultado.reservasCanceladas ? `; ${resultado.reservasCanceladas} reserva(s) sin pagar canceladas` : ""}`,
    reactivar: "Cuenta reactivada",
    eliminar: `Cuenta eliminada; ${resultado.reservasCanceladas} reserva(s) canceladas y ${soles(resultado.reembolsado || 0)} devueltos`,
  };
  avisar(mensajes[accion]);
  await recargarAdmin();
});

alEnviar("#form-cancelar", async ({ motivo, detalle }) => {
  const resultado = await api(`/reservas/${estado.reservaCancelar.id}`, { metodo: "DELETE", cuerpo: { motivo, detalle: detalle.trim() } });
  $("#dialogo-cancelar").close();
  avisar(resultado.reembolso ? `Reserva cancelada. Se devolvieron ${soles(resultado.reembolso)} al cliente.` : "Reserva cancelada. No había un cobro que devolver.");
  await listarReservas();
});

alEnviar("#form-modificar", async (datos) => {
  const cuerpo = estado.reservaElegida.por_horas
    ? { fechaInicio: datos.fechaInicio, fechaFin: datos.fechaInicio, horaInicio: Number(datos.horaInicio), horaFin: Number(datos.horaFin) }
    : { fechaInicio: datos.fechaInicio, fechaFin: datos.fechaFin };
  await api(`/reservas/${estado.reservaElegida.id}`, { metodo: "PUT", cuerpo });
  $("#dialogo-modificar").close();
  avisar("Reserva modificada");
  await listarReservas();
});

alEnviar("#form-publicar", async (datos) => {
  const cuerpo = { ...datos, tarifaDia: Number(datos.tarifaDia), conOperador: datos.conOperador === "si" };
  if (estado.equipoEditado) {
    await api(`/equipos/${estado.equipoEditado}`, { metodo: "PUT", cuerpo });
    cancelarEdicion();
    avisar("Equipo actualizado");
    await cargarFlota();
    return;
  }
  const creado = await api("/equipos", { metodo: "POST", cuerpo });
  const equipos = await cargarFlota();
  editarEquipo(equipos.find((equipo) => equipo.id === creado.id));
  avisar(`Equipo publicado con el código ${creado.id}. Ahora puedes subir su fotografía.`);
});

alEnviar("#form-foto", async ({ equipoId, foto }) => {
  if (!foto.type.startsWith("image/")) {
    throw new Error("El archivo no es una imagen válida");
  }
  await subirArchivo(`/equipos/${encodeURIComponent(equipoId)}/foto`, foto);
  cancelarEdicion();
  avisar("Fotografía cargada");
  await cargarFlota();
});

alEnviar("#form-mantenimiento", async ({ falla, hasta }) => {
  await api(`/equipos/${estado.equipoAccion.id}`, { metodo: "PUT", cuerpo: { accion: "mantenimiento", falla: falla.trim(), hasta } });
  $("#dialogo-mantenimiento").close();
  avisar(`${estado.equipoAccion.nombre} quedó en mantenimiento hasta el ${fechaCorta(hasta)}`);
  await cargarFlota();
});

alEnviar("#form-retiro", async ({ motivo }) => {
  await api(`/equipos/${estado.equipoAccion.id}`, { metodo: "DELETE", cuerpo: { motivo: motivo.trim() } });
  $("#dialogo-retiro").close();
  avisar("Equipo retirado; el motivo quedó registrado en el historial");
  cancelarEdicion();
  await cargarFlota();
});

alEnviar("#form-contacto", async ({ telefono }, formulario) => {
  await api(`/empresas/${formulario.dataset.empresa}`, { metodo: "PUT", cuerpo: { telefono: telefono.trim() } });
  $("#dialogo-contacto").close();
  avisar("Datos de contacto guardados");
  await cargarPanel();
});

alEnviar("#form-telemetria", async ({ equipoId }) => {
  const codigo = equipoId.trim().toUpperCase();
  const base = `/telemetria/${encodeURIComponent(codigo)}`;
  $("#posicion").hidden = true;
  $("#recorrido").hidden = true;
  mapa.trazarRuta([]);
  const actual = await api(`${base}/ultima`);
  const enlaceMapa = elemento("a", "Abrir en el mapa");
  enlaceMapa.href = `https://www.openstreetmap.org/?mlat=${actual.latitud}&mlon=${actual.longitud}#map=15/${actual.latitud}/${actual.longitud}`;
  enlaceMapa.target = "_blank";
  enlaceMapa.rel = "noopener";
  const { puntos } = await api(`${base}/ruta`);
  const datos = [
    ["Equipo", actual.equipoId],
    ["Última señal", new Date(actual.timestamp).toLocaleString("es-PE")],
    ["Señal", actual.sinSenal ? "Sin señal" : "Activa"],
    ["Posición", `${actual.latitud.toFixed(5)}, ${actual.longitud.toFixed(5)}`],
    ["Velocidad", `${actual.velocidad} km/h`],
    ["Motor", actual.motor],
    ["Ubicación registrada", actual.ciudad],
    ["Recorrido", FASES[actual.fase] || "En la empresa"],
    ["Obra del alquiler", actual.destino ? actual.destino.nombre : "Sin alquiler en curso"],
    ["Verificación", actual.fueraGeocerca ? `Fuera de la empresa sin alquiler (a ${actual.distanciaKm} km)` : "Correcto"],
    ["Puntos en 24 horas", puntos.length],
  ].map(([titulo, valor]) => {
    const tarjeta = elemento("article");
    tarjeta.append(elemento("span", titulo), elemento("strong", valor));
    return tarjeta;
  });
  $("#posicion").replaceChildren(...datos, enlaceMapa);
  $("#posicion").hidden = false;
  const eventos = [...(actual.eventos || [])].reverse();
  $("#eventos").replaceChildren(
    ...(eventos.length
      ? eventos.map((suceso) => {
          const fila = elemento("li");
          fila.dataset.tipo = suceso.tipo;
          fila.append(elemento("strong", suceso.texto), elemento("small", new Date(suceso.marca).toLocaleString("es-PE")));
          return fila;
        })
      : [elemento("li", "Todavía no hay salidas ni llegadas registradas.")]),
  );
  $("#recorrido").hidden = false;
  const nombreEquipo = $(`#codigos-equipos option[value="${codigo}"]`)?.textContent || codigo;
  mapa.trazarRuta(puntos);
  mapa.mostrar({
    id: actual.equipoId,
    nombre: nombreEquipo,
    lat: actual.latitud,
    lng: actual.longitud,
    estado: actual.fueraGeocerca ? "alerta" : actual.sinSenal ? "sin-senal" : "activa",
  });
});

$("#form-reserva").fechaInicio.addEventListener("change", () => verFechas().catch((e) => avisar(e.message)));
$("#form-reserva").addEventListener("input", calcularTotal);
["#form-registro", "#form-restablecer"].forEach((selector) =>
  $(selector).addEventListener("input", (evento) => validarClave(evento.currentTarget)),
);
$("#ver-terminos").addEventListener("click", () => $("#dialogo-terminos").showModal());
$("#cerrar-terminos").addEventListener("click", () => $("#dialogo-terminos").close());
$("#reenviar").addEventListener("click", async () => {
  const campo = $("#form-codigo").correo;
  if (!campo.reportValidity() || !campo.value) {
    return;
  }
  try {
    await reenviarCodigo(campo.value);
    avisar("Enviamos un código nuevo a su correo");
  } catch (error) {
    avisar(error.message);
  }
});
$("#cancelar-edicion").addEventListener("click", cancelarEdicion);
$("#campana").addEventListener("click", (evento) => {
  evento.stopPropagation();
  const abrir = $("#lista-campana").hidden;
  $("#lista-campana").hidden = !abrir;
  $("#campana").setAttribute("aria-expanded", String(abrir));
  if (abrir) {
    traerNotificaciones().catch((e) => avisar(e.message));
  }
});
$("#leer-campana").addEventListener("click", (evento) => {
  evento.stopPropagation();
  marcarLeidas().catch((e) => avisar(e.message));
});
$("#lista-campana").addEventListener("click", (evento) => evento.stopPropagation());
document.addEventListener("click", () => {
  $("#lista-campana").hidden = true;
  $("#campana").setAttribute("aria-expanded", "false");
});
setInterval(() => {
  if (token() && !document.hidden) {
    traerNotificaciones().catch(() => {});
  }
}, 60000);
$("#form-publicar").unidad.addEventListener("change", ajustarTarifa);
$$("[data-cerrar]").forEach((boton) => boton.addEventListener("click", () => boton.closest("dialog").close()));
$("#form-mantenimiento").hasta.addEventListener("input", (evento) => {
  const hoy = new Date().toLocaleDateString("en-CA", { timeZone: "America/Lima" });
  const dias = (Date.parse(evento.target.value) - Date.parse(hoy)) / 864e5 + 1;
  $("#duracion-mantenimiento").textContent = dias >= 1 ? `Estará ${dias} día(s) en mantenimiento.` : "";
});
setInterval(actualizarRelojes, 1000);
$("#ver-terminos-empresa").addEventListener("click", () => abrirTerminos(estado.equipoElegido.empresa_id).catch((e) => avisar(e.message)));
$("#cerrar-terminos-empresa").addEventListener("click", () => {
  $("#pdf-terminos").removeAttribute("src");
  $("#dialogo-terminos-empresa").close();
});
$("#nuevo-equipo").addEventListener("click", () => {
  cancelarEdicion();
  mostrarEditor();
});
$("#cerrar-modificar").addEventListener("click", () => $("#dialogo-modificar").close());
$("#cerrar-reserva").addEventListener("click", () => $("#dialogo-reserva").close());
$("#form-filtros").addEventListener("input", (evento) => {
  clearTimeout(espera);
  if (!validarFiltros()) {
    return;
  }
  espera = setTimeout(
    () => {
      estado.pagina = 1;
      buscar().catch((e) => avisar(e.message));
    },
    evento.target.type === "radio" ? 0 : 450,
  );
});
$("#anterior").addEventListener("click", () => {
  estado.pagina -= 1;
  buscar().catch((e) => avisar(e.message));
});
$("#siguiente").addEventListener("click", () => {
  estado.pagina += 1;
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
