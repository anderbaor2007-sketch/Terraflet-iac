import {
  barra,
  columnas,
  dona,
  kpi,
  linea,
  recuadro,
  tablaEquipos,
  tablaRetirados,
  variacion,
} from "../componentes/tablero.js";
import { $, avisar, campo, conIcono, crearBoton, elemento } from "../nucleo/dom.js";
import { estado } from "../nucleo/estado.js";
import { duracion, hora, importe, soles, sumarDias } from "../nucleo/formato.js";
import { api } from "../servicios/api.js";
import { roles } from "../servicios/auth.js";
import { cargarConsola } from "./administrador.js";
import { crearFoto, etiquetas } from "./catalogo.js";

const FIRMAS = {
  "image/jpeg": (b) => b[0] === 255 && b[1] === 216 && b[2] === 255,
  "image/png": (b) => b[0] === 137 && b[1] === 80 && b[2] === 78 && b[3] === 71,
  "image/webp": (b) => String.fromCharCode(...b.slice(0, 4), ...b.slice(8, 12)) === "RIFFWEBP",
  "application/pdf": (b) => String.fromCharCode(...b.slice(0, 5)) === "%PDF-",
};

export async function subirArchivo(ruta, archivo) {
  const destino = await api(ruta, { metodo: "POST", cuerpo: { tipo: archivo.type } });
  if (archivo.size > destino.maximoBytes) {
    throw new Error(`El archivo supera los ${destino.maximoBytes / 1048576} MB`);
  }
  if (!FIRMAS[archivo.type]?.(new Uint8Array(await archivo.slice(0, 12).arrayBuffer()))) {
    throw new Error("El archivo no es válido");
  }
  const carga = new FormData();
  Object.entries(destino.campos).forEach(([nombre, valor]) => carga.append(nombre, valor));
  carga.append("file", archivo);
  const respuesta = await fetch(destino.url, { method: "POST", body: carga });
  if (!respuesta.ok) {
    throw new Error("No se pudo subir el archivo, intente nuevamente");
  }
}

export async function abrirTerminos(empresaId) {
  const datos = await api(`/empresas/${encodeURIComponent(empresaId)}/terminos`);
  $("#titulo-terminos-empresa").textContent = `Términos y condiciones · ${datos.nombre}`;
  $("#resumen-terminos").textContent = datos.condiciones;
  $("#resumen-terminos").hidden = !datos.condiciones;
  $("#texto-terminos").textContent = datos.terminos || (datos.urlPdf || datos.condiciones ? "" : "Esta empresa aún no publicó sus términos y condiciones.");
  $("#texto-terminos").hidden = !$("#texto-terminos").textContent;
  $("#pdf-terminos").hidden = !datos.urlPdf;
  $("#abrir-pdf").hidden = !datos.urlPdf;
  if (datos.urlPdf) {
    $("#pdf-terminos").src = `${datos.urlPdf}?v=${Date.now()}`;
    $("#abrir-pdf").href = datos.urlPdf;
  } else {
    $("#pdf-terminos").removeAttribute("src");
  }
  $("#dialogo-terminos-empresa").showModal();
}

function crearCondiciones(empresa) {
  const formulario = elemento("form");
  formulario.className = "reglas";
  const condiciones = Object.assign(elemento("textarea"), { rows: 3, maxLength: 1000, value: empresa.condiciones });
  const terminos = Object.assign(elemento("textarea"), { rows: 9, maxLength: 20000, value: empresa.terminos });
  const documento = Object.assign(elemento("input"), { type: "file", accept: "application/pdf" });
  const quitar = Object.assign(elemento("input"), { type: "checkbox" });
  const dias = (valor) => Object.assign(elemento("input"), { type: "number", min: 1, max: 180, required: true, value: valor });
  const minimo = dias(empresa.dias_minimos);
  const maximo = dias(empresa.dias_maximos);
  const reloj = (desde, hasta, valor) => {
    const lista = elemento("select");
    lista.append(...Array.from({ length: hasta - desde + 1 }, (_, i) => new Option(hora(desde + i), desde + i)));
    lista.value = valor;
    return lista;
  };
  const apertura = reloj(0, 23, empresa.hora_apertura ?? 0);
  const cierre = reloj(1, 24, empresa.hora_cierre ?? 24);
  const guardar = elemento("button", "Guardar");
  guardar.type = "submit";
  const resumen = campo("Resumen de condiciones (lo ve el cliente al reservar)", condiciones);
  const completos = campo("Términos y condiciones completos (puedes redactarlos aquí)", terminos);
  const subida = campo("O sube el documento en PDF (hasta 10 MB)", documento);
  resumen.className = completos.className = subida.className = guardar.className = "ancho";
  formulario.append(elemento("h3", `Términos y condiciones de ${empresa.nombre}`), resumen, completos, subida);
  if (empresa.terminos_pdf) {
    const retirar = campo("Quitar el PDF publicado actualmente", quitar);
    retirar.className = "ancho casilla";
    formulario.append(retirar);
  }
  const nota = elemento("p", "Horario en que alquilas los equipos que cobras por hora. Las reservas por día no se ven afectadas.");
  nota.className = "nota ancho";
  formulario.append(
    campo("Días mínimos por reserva", minimo),
    campo("Días máximos por reserva", maximo),
    campo("Alquiler por horas desde", apertura),
    campo("Alquiler por horas hasta", cierre),
    nota,
    guardar,
  );
  formulario.addEventListener("submit", async (evento) => {
    evento.preventDefault();
    guardar.disabled = true;
    try {
      const cuerpo = {
        condiciones: condiciones.value,
        terminos: terminos.value,
        diasMinimos: Number(minimo.value),
        diasMaximos: Number(maximo.value),
        horaApertura: Number(apertura.value),
        horaCierre: Number(cierre.value),
      };
      if (cuerpo.horaApertura >= cuerpo.horaCierre) {
        throw new Error("La hora de inicio del horario debe ser anterior a la de cierre");
      }
      if (documento.files[0]) {
        await subirArchivo(`/empresas/${empresa.id}/terminos`, documento.files[0]);
        cuerpo.pdf = true;
      } else if (quitar.checked) {
        cuerpo.pdf = false;
      }
      await api(`/empresas/${empresa.id}`, { metodo: "PUT", cuerpo });
      $("#dialogo-condiciones").close();
      avisar("Términos y condiciones guardados");
      await cargarPanel();
    } catch (error) {
      avisar(error.message);
    } finally {
      guardar.disabled = false;
    }
  });
  return formulario;
}

export function crearEmpresa(empresa, equipos, reservas, retirados) {
  const propios = equipos.filter((e) => e.empresa_id === empresa.id);
  const suyas = reservas.filter((r) => r.empresa_id === empresa.id);
  const bajas = retirados.filter((e) => e.empresa_id === empresa.id);
  const hoy = new Date().toLocaleDateString("en-CA", { timeZone: "America/Lima" });
  const dia = (texto) => Date.parse(texto) / 864e5;
  const cobradas = suyas.filter((r) => r.estado === "confirmada");
  const ingresos = cobradas.reduce((suma, r) => suma + Number(r.monto), 0);
  const vigentes = suyas.filter((r) => ["pendiente", "confirmada"].includes(r.estado) && r.fecha_fin >= hoy);
  const enUso = new Set(vigentes.filter((r) => r.fecha_inicio <= hoy).map((r) => r.equipo_id)).size;
  const ocupacion = propios.length ? Math.round((enUso / propios.length) * 100) : 0;
  const diasDe = (r) => (r.por_horas ? 0 : dia(r.fecha_fin) - dia(r.fecha_inicio) + 1);
  const horasDe = (r) => (r.por_horas ? r.hora_fin - r.hora_inicio : 0);
  const dias = cobradas.reduce((suma, r) => suma + diasDe(r), 0);
  const horas = cobradas.reduce((suma, r) => suma + horasDe(r), 0);
  const canceladas = suyas.filter((r) => ["cancelada", "rechazada"].includes(r.estado)).length;
  const tasa = suyas.length ? Math.round((canceladas / suyas.length) * 100) : 0;
  const tarifas = propios.filter((e) => e.unidad !== "hora").map((e) => Number(e.tarifa_dia));
  const meses = Array.from({ length: 6 }, (_, i) => {
    const fecha = new Date(Date.UTC(Number(hoy.slice(0, 4)), Number(hoy.slice(5, 7)) - 1 - (5 - i), 1));
    const clave = fecha.toISOString().slice(0, 7);
    return {
      nombre: fecha.toLocaleDateString("es-PE", { month: "short", timeZone: "UTC" }).replace(".", ""),
      valor: cobradas.filter((r) => r.fecha_inicio.startsWith(clave)).reduce((suma, r) => suma + Number(r.monto), 0),
    };
  });
  const nombres = new Map(propios.map((e) => [e.id, e.nombre]));
  cobradas.forEach((r) => nombres.has(r.equipo_id) || nombres.set(r.equipo_id, `${r.equipo} (retirado)`));
  const rendimiento = [...nombres]
    .map(([codigo, nombreEquipo]) => {
      const propias = cobradas.filter((r) => r.equipo_id === codigo);
      const usados = propias.reduce((suma, r) => {
        const desde = Math.max(dia(r.fecha_inicio), dia(hoy) - 29);
        const hasta = Math.min(dia(r.fecha_fin), dia(hoy));
        const parte = r.por_horas ? horasDe(r) / 24 : hasta - desde + 1;
        return suma + (hasta >= desde ? parte : 0);
      }, 0);
      return {
        nombre: nombreEquipo,
        ingresos: propias.reduce((suma, r) => suma + Number(r.monto), 0),
        dias: propias.reduce((suma, r) => suma + diasDe(r), 0),
        horas: propias.reduce((suma, r) => suma + horasDe(r), 0),
        uso: (usados / 30) * 100,
      };
    })
    .sort((a, b) => b.ingresos - a.ingresos);
  const estados = ["confirmada", "pendiente", "cancelada", "rechazada"].map((estado) => ({
    nombre: estado[0].toUpperCase() + estado.slice(1),
    valor: suyas.filter((r) => r.estado === estado).length,
  }));

  const terminos = elemento("button", "Términos y condiciones");
  terminos.type = "button";
  terminos.addEventListener("click", () => {
    $("#dialogo-condiciones").replaceChildren(crearCondiciones(empresa));
    $("#dialogo-condiciones").showModal();
  });
  const contacto = elemento("button", "Datos de contacto");
  contacto.type = "button";
  contacto.className = "secundario";
  contacto.addEventListener("click", () => {
    const formulario = $("#form-contacto");
    formulario.reset();
    formulario.correo.value = empresa.correo || "";
    formulario.telefono.value = empresa.telefono || "";
    formulario.dataset.empresa = empresa.id;
    $("#dialogo-contacto").showModal();
  });
  const cabecera = elemento("header");
  const titulo = elemento("div");
  titulo.append(
    elemento("h3", empresa.nombre),
    elemento("p", `Resumen ejecutivo · ${empresa.id} · ${empresa.ciudad} · ${new Date().toLocaleDateString("es-PE", { dateStyle: "long", timeZone: "America/Lima" })}`),
    elemento("p", `Contacto: ${empresa.correo || "sin correo"} · ${empresa.telefono || "sin teléfono registrado"}`),
  );
  const botones = elemento("div");
  botones.className = "botones-tablero";
  botones.append(contacto, terminos);
  cabecera.append(elemento("b", empresa.nombre[0]), titulo, botones);

  const principales = elemento("div");
  principales.className = "kpis";
  principales.append(
    kpi("Ingresos del mes", soles(meses[5].valor), variacion(meses[5].valor, meses[4].valor)),
    kpi("Ingresos de 6 meses", soles(meses.reduce((suma, m) => suma + m.valor, 0)), linea(meses.map((m) => m.valor))),
    kpi("Ocupación hoy", `${ocupacion}%`, barra(ocupacion)),
    kpi("Reservas vigentes", vigentes.length, elemento("small", `${propios.length} equipos publicados${bajas.length ? ` · ${bajas.length} retirado(s)` : ""}`)),
  );
  const secundarios = elemento("div");
  secundarios.className = "cifras";
  secundarios.append(
    ...[
      ["Ticket promedio", cobradas.length ? soles(ingresos / cobradas.length) : "—"],
      ["Tiempo alquilado", duracion(dias, horas)],
      ["Cancelaciones", `${tasa}%`],
      ["Tarifa promedio por día", tarifas.length ? soles(tarifas.reduce((a, b) => a + b, 0) / tarifas.length) : "—"],
    ].map(([nombre, valor]) => {
      const dato = elemento("div");
      dato.append(elemento("span", nombre), elemento("strong", valor));
      return dato;
    }),
  );
  const graficos = elemento("div");
  graficos.className = "graficos";
  graficos.append(
    recuadro("Ingresos mensuales (S/)", columnas(meses), "ancho-doble"),
    recuadro("Estado de las reservas", dona(estados)),
    recuadro("Rendimiento por equipo (incluye equipos retirados)", tablaEquipos(rendimiento), "todo"),
  );
  if (bajas.length) {
    graficos.append(recuadro("Historial de equipos retirados", tablaRetirados(bajas), "todo"));
  }
  const tablero = elemento("article");
  tablero.className = "tablero";
  tablero.append(cabecera, principales, secundarios, graficos);
  return tablero;
}

function crearEquipoPropio(equipo, orden) {
  const tarjeta = elemento("article");
  tarjeta.className = `equipo ${equipo.en_uso ? "" : "editable"}`;
  tarjeta.style.animationDelay = `${orden * 60}ms`;
  tarjeta.title = equipo.en_uso ? "Alquilado en este momento: no se puede editar" : `Editar ${equipo.nombre}`;
  tarjeta.addEventListener("click", () =>
    equipo.en_uso ? avisar("El equipo está alquilado en este momento: podrás editarlo cuando termine el alquiler") : editarEquipo(equipo),
  );
  const acciones = elemento("div");
  acciones.className = "acciones";
  const editar = crearBoton("Editar", () => editarEquipo(equipo));
  const taller = equipo.mantenimiento_hasta
    ? crearBoton("Terminar mantenimiento", () => terminarMantenimiento(equipo).catch((error) => avisar(error.message)), "secundario")
    : crearBoton("Mantenimiento", () => abrirMantenimiento(equipo), "secundario");
  const retirar = crearBoton("Retirar", () => abrirRetiro(equipo), "secundario peligro");
  editar.disabled = equipo.en_uso;
  retirar.disabled = equipo.en_uso;
  taller.disabled = equipo.en_uso && !equipo.mantenimiento_hasta;
  acciones.append(editar, taller, retirar);
  acciones.addEventListener("click", (evento) => evento.stopPropagation());
  const precio = elemento("div");
  precio.className = "precio";
  precio.append(importe(equipo));
  const estado = elemento(
    "p",
    equipo.en_uso ? "● Alquilado ahora" : equipo.mantenimiento_hasta ? "● En mantenimiento" : "● Disponible",
  );
  estado.className = `estado-equipo ${equipo.en_uso ? "uso" : equipo.mantenimiento_hasta ? "taller" : "libre"}`;
  const ficha = elemento("div");
  ficha.className = "ficha";
  ficha.append(
    estado,
    elemento("h3", equipo.nombre),
    elemento("p", `${equipo.marca} · ${equipo.id}`),
    conIcono("p", "ciudad", equipo.ciudad),
    etiquetas(equipo),
  );
  if (equipo.mantenimiento_falla) {
    const falla = elemento("p", `Falla: ${equipo.mantenimiento_falla}`);
    falla.className = "falla";
    ficha.append(falla);
  }
  ficha.append(elemento("p", equipo.descripcion), precio);
  if (equipo.en_uso) {
    const nota = elemento("p", "Mientras esté alquilado no se puede editar, enviar a mantenimiento ni retirar.");
    nota.className = "nota";
    ficha.append(nota);
  }
  ficha.append(acciones);
  tarjeta.append(crearFoto({ ...equipo, foto: `/fotos/${equipo.id}` }), ficha);
  return tarjeta;
}

function abrirMantenimiento(equipo) {
  estado.equipoAccion = equipo;
  const formulario = $("#form-mantenimiento");
  formulario.reset();
  const hoy = new Date().toLocaleDateString("en-CA", { timeZone: "America/Lima" });
  formulario.hasta.min = hoy;
  formulario.hasta.max = sumarDias(hoy, 180);
  $("#detalle-mantenimiento").textContent = `${equipo.nombre} · ${equipo.id}`;
  $("#duracion-mantenimiento").textContent = "";
  $("#dialogo-mantenimiento").showModal();
}

async function terminarMantenimiento(equipo) {
  await api(`/equipos/${equipo.id}`, { metodo: "PUT", cuerpo: { accion: "finalizarMantenimiento" } });
  avisar(`${equipo.nombre} vuelve a estar disponible`);
  await cargarFlota();
}

function abrirRetiro(equipo) {
  estado.equipoAccion = equipo;
  $("#form-retiro").reset();
  $("#detalle-retiro").textContent = `${equipo.nombre} · ${equipo.id}`;
  $("#dialogo-retiro").showModal();
}

export async function cargarFlota() {
  const { empresas, equipos } = await api("/empresas");
  $("#flota-equipos").replaceChildren(...equipos.map(crearEquipoPropio));
  const lista = $("#form-publicar").empresaId;
  const elegida = lista.value;
  lista.replaceChildren(...empresas.map((e) => new Option(`${e.nombre} (${e.id})`, e.id)));
  lista.value = elegida || empresas[0]?.id;
  return equipos;
}

export async function cargarPanel() {
  if (roles().administrador) {
    await cargarConsola();
    return;
  }
  const [{ empresas, equipos, retirados = [] }, { reservas }] = await Promise.all([api("/empresas"), api("/reservas")]);
  $("#empresas").replaceChildren(...empresas.map((empresa) => crearEmpresa(empresa, equipos, reservas, retirados)));
}

export function mostrarEditor() {
  if (!$("#dialogo-equipo").open) {
    $("#dialogo-equipo").showModal();
  }
}

export function editarEquipo(equipo) {
  const formulario = $("#form-publicar");
  estado.equipoEditado = equipo.id;
  for (const nombreCampo of ["nombre", "categoria", "marca", "ciudad", "descripcion"]) {
    formulario[nombreCampo].value = equipo[nombreCampo];
  }
  formulario.unidad.value = equipo.unidad || "dia";
  formulario.conOperador.value = equipo.con_operador ? "si" : "no";
  ajustarTarifa();
  formulario.tarifaDia.value = equipo.tarifa_dia;
  formulario.empresaId.value = equipo.empresa_id;
  formulario.empresaId.disabled = true;
  $("#titulo-publicar").textContent = `Editar ${equipo.id}`;
  formulario.querySelector("[type=submit]").textContent = "Guardar cambios";
  $("#form-foto").equipoId.value = equipo.id;
  $("#form-foto").hidden = false;
  mostrarEditor();
}

export function cancelarEdicion() {
  const formulario = $("#form-publicar");
  estado.equipoEditado = null;
  formulario.reset();
  formulario.empresaId.disabled = false;
  ajustarTarifa();
  $("#titulo-publicar").textContent = "Publicar equipo";
  formulario.querySelector("[type=submit]").textContent = "Publicar";
  $("#form-foto").reset();
  $("#form-foto").hidden = true;
  $("#muestra").hidden = true;
  $("#dialogo-equipo").close();
}

export function ajustarTarifa() {
  const formulario = $("#form-publicar");
  const porHora = formulario.unidad.value === "hora";
  $("#etiqueta-tarifa").textContent = `Tarifa por ${porHora ? "hora" : "día"} (S/)`;
  formulario.tarifaDia.max = porHora ? 5000 : 50000;
}
