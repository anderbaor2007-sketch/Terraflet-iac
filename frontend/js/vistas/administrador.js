import { kpi, recuadro } from "../componentes/tablero.js";
import { $, avisar, crearBoton, elemento, lista, tabla } from "../nucleo/dom.js";
import { estado } from "../nucleo/estado.js";
import { fechaCorta, soles } from "../nucleo/formato.js";
import { api } from "../servicios/api.js";
import { correo } from "../servicios/auth.js";
import { crearTarjeta } from "./catalogo.js";
import { crearEmpresa } from "./empresa.js";
import { dato } from "./ficha.js";
import { marcarLeidas } from "./notificaciones.js";
import { pintarReservas } from "./reservas.js";

let datosCuentas;

const ACCIONES_CUENTA = {
  advertir: { titulo: "Advertir cuenta", boton: "Enviar advertencia", motivos: ["leves", "graves"] },
  congelar: { titulo: "Congelar cuenta", boton: "Congelar", motivos: ["graves", "leves"] },
  reactivar: { titulo: "Reactivar cuenta", boton: "Reactivar", motivos: [] },
  eliminar: { titulo: "Eliminar cuenta", boton: "Eliminar definitivamente", motivos: ["graves", "especiales"] },
};
const REGLAS_CUENTA = {
  advertir: "La advertencia se envía por correo y queda en el historial. Tres faltas leves en 180 días permiten congelar la cuenta.",
  congelar: "Por una falta leve se necesitan 2 advertencias previas en 180 días; por una falta grave se congela de inmediato. La cuenta no podrá ingresar; si es una empresa, sus equipos salen del catálogo. Las reservas sin pagar del cliente se cancelan.",
  reactivar: "La cuenta vuelve a ingresar y, si es una empresa, sus equipos vuelven al catálogo.",
  eliminar: "Solo por falta grave, reincidencia tras un congelamiento o a pedido del titular. No se puede si tiene reservas en curso. Las reservas futuras se cancelan y se devuelve lo pagado. El historial de reservas y pagos se conserva por obligación legal.",
};

function abrirAccionCuenta(accion, cuenta) {
  estado.cuentaElegida = { ...cuenta, accion };
  const config = ACCIONES_CUENTA[accion];
  const formulario = $("#form-cuenta");
  formulario.reset();
  $("#titulo-cuenta").textContent = config.titulo;
  $("#detalle-cuenta").textContent = `${cuenta.nombre || cuenta.correo} · ${cuenta.correo} · ${cuenta.advertencias || 0} advertencia(s) recientes`;
  $("#regla-cuenta").textContent = REGLAS_CUENTA[accion];
  $("#confirmar-cuenta").textContent = config.boton;
  $("#confirmar-cuenta").className = accion === "eliminar" || accion === "congelar" ? "peligro-lleno" : "";
  const grupos = { leves: "Faltas leves", graves: "Faltas graves", especiales: "Otros casos" };
  formulario.motivo.replaceChildren(
    new Option("Elige el motivo", ""),
    ...config.motivos.map((grupo) => {
      const conjunto = document.createElement("optgroup");
      conjunto.label = grupos[grupo];
      conjunto.append(...Object.entries(datosCuentas.motivos[grupo]).map(([codigo, texto]) => new Option(texto, codigo)));
      return conjunto;
    }),
  );
  formulario.motivo.required = config.motivos.length > 0;
  $("#campo-motivo-cuenta").hidden = !config.motivos.length;
  $("#dialogo-cuenta").showModal();
}

function etiquetaEstado(estado) {
  const nodo = elemento("span", estado);
  nodo.className = `estado-cuenta ${estado}`;
  return nodo;
}

function accionesCuenta(cuenta) {
  const caja = elemento("div");
  caja.className = "acciones";
  if (!cuenta.correo || cuenta.estado === "eliminada") {
    return caja;
  }
  caja.append(crearBoton("Advertir", () => abrirAccionCuenta("advertir", cuenta), "secundario"));
  caja.append(
    cuenta.estado === "congelada"
      ? crearBoton("Reactivar", () => abrirAccionCuenta("reactivar", cuenta), "secundario")
      : crearBoton("Congelar", () => abrirAccionCuenta("congelar", cuenta), "secundario peligro"),
  );
  caja.append(crearBoton("Eliminar", () => abrirAccionCuenta("eliminar", cuenta), "secundario peligro"));
  return caja;
}

async function verPanelEmpresa(empresaId, destinoNodo) {
  const [{ empresas, equipos, retirados = [] }, { reservas }] = await Promise.all([api("/empresas"), api("/reservas")]);
  const empresa = empresas.find((e) => e.id === empresaId);
  destinoNodo.replaceChildren(empresa ? crearEmpresa(empresa, equipos, reservas, retirados) : elemento("p", "La empresa ya no tiene datos para mostrar."));
  destinoNodo.scrollIntoView({ behavior: "smooth" });
}

const POLITICA = [
  "Advertencia: faltas leves (reservas sin pagar o cancelaciones reiteradas, datos inexactos, retrasos, uso fuera de la obra, quejas fundadas).",
  "Congelamiento: falta grave (fraude, pagos fuera de la plataforma, daño o retención del equipo, suplantación, violencia, orden de autoridad) o una tercera falta leve en 180 días.",
  "Eliminación: falta grave, reincidencia después de un congelamiento o pedido del titular. Nunca con reservas en curso; las futuras se cancelan con devolución.",
  "Cancelación de reservas por el administrador: solo por falla del equipo, fuerza mayor, fraude, incumplimiento grave antes del inicio u orden de autoridad, siempre con devolución completa si estaba pagada.",
];

async function traerCuentas() {
  datosCuentas = await api("/cuentas");
  return datosCuentas;
}

export async function recargarAdmin() {
  const [ruta, parametro] = location.hash.slice(1).split("/");
  const cargas = {
    panel: () => cargarConsola(),
    empresas: () => cargarEmpresas(),
    empresa: () => mostrarEmpresa(decodeURIComponent(parametro || "")),
    clientes: () => cargarClientes(),
    historial: () => cargarHistorial(),
    configuracion: () => mostrarConfiguracion(),
  };
  await (cargas[ruta] || traerCuentas)();
}

export async function cargarConsola() {
  const [{ empresas, clientes, notificaciones }, { reservas }] = await Promise.all([traerCuentas(), api("/reservas")]);
  const hoy = new Date().toLocaleDateString("en-CA", { timeZone: "America/Lima" });
  const mes = hoy.slice(0, 7);
  const vigentes = reservas.filter((r) => ["pendiente", "confirmada"].includes(r.estado) && r.fecha_fin >= hoy);
  const enCurso = vigentes.filter((r) => r.estado === "confirmada" && r.fecha_inicio <= hoy);
  const delMes = reservas.filter((r) => r.estado === "confirmada" && r.fecha_inicio.startsWith(mes));
  const resumen = elemento("div");
  resumen.className = "kpis consola-kpis";
  resumen.append(
    kpi("Empresas registradas", empresas.filter((e) => e.estado !== "eliminada").length, elemento("small", `${empresas.filter((e) => e.estado === "congelada").length} congelada(s)`)),
    kpi("Clientes registrados", clientes.length, elemento("small", `${clientes.filter((c) => c.estado === "congelada").length} congelado(s)`)),
    kpi("Reservas vigentes", vigentes.length, elemento("small", `${enCurso.length} en curso hoy · ${vigentes.length - enCurso.length} por iniciar`)),
    kpi("Movido este mes", soles(delMes.reduce((suma, r) => suma + Number(r.monto), 0)), elemento("small", `${delMes.length} reserva(s) confirmadas`)),
  );
  const registros = notificaciones.filter((n) => ["cliente", "empresa"].includes(n.tipo)).slice(0, 8);
  const ultimos = elemento("ol");
  ultimos.className = "notificaciones";
  ultimos.append(
    ...(registros.length
      ? registros.map((n) => {
          const item = elemento("li");
          item.dataset.tipo = n.tipo;
          item.append(elemento("strong", n.texto), elemento("small", new Date(n.creado).toLocaleString("es-PE")));
          return item;
        })
      : [elemento("li", "Todavía no hay registros nuevos.")]),
  );
  const equiposRecientes = elemento("ol");
  equiposRecientes.className = "notificaciones";
  const deEquipos = notificaciones.filter((n) => n.tipo === "equipo").slice(0, 8);
  equiposRecientes.append(
    ...(deEquipos.length
      ? deEquipos.map((n) => {
          const item = elemento("li");
          item.dataset.tipo = n.tipo;
          item.append(elemento("strong", n.texto), elemento("small", new Date(n.creado).toLocaleString("es-PE")));
          return item;
        })
      : [elemento("li", "Sin movimientos de equipos.")]),
  );
  const contenedorReservas = elemento("div");
  contenedorReservas.id = "reservas-admin";
  contenedorReservas.className = "tabla-reservas";
  const graficos = elemento("div");
  graficos.className = "graficos";
  graficos.append(
    recuadro("Últimos registros de clientes y empresas", ultimos, "mitad"),
    recuadro("Registros de maquinaria", equiposRecientes, "mitad"),
    recuadro("Últimas reservas", contenedorReservas, "todo"),
  );
  const verTodas = elemento("a", "Ver todas las reservas →");
  verTodas.href = "#reservas";
  verTodas.className = "ver-todas";
  contenedorReservas.after(verTodas);
  const consola = elemento("article");
  consola.className = "tablero consola";
  const cabecera = elemento("header");
  const titulo = elemento("div");
  titulo.append(elemento("h3", "Dashboard del administrador"), elemento("p", `Supervisión de TerraFleet · ${new Date().toLocaleDateString("es-PE", { dateStyle: "long", timeZone: "America/Lima" })}`));
  cabecera.append(elemento("b", "A"), titulo);
  consola.append(cabecera, resumen, graficos);
  $("#empresas").replaceChildren(consola);
  pintarReservas(reservas.slice(0, 6), contenedorReservas);
}

async function cargarEmpresas() {
  const { empresas } = await traerCuentas();
  const tarjetas = empresas.map((empresa, orden) => {
    const tarjeta = elemento("article");
    tarjeta.className = "tarjeta-empresa";
    tarjeta.style.animationDelay = `${orden * 60}ms`;
    tarjeta.tabIndex = 0;
    tarjeta.title = `Ver el catálogo de ${empresa.nombre}`;
    const abrir = () => (location.hash = `empresa/${encodeURIComponent(empresa.id)}`);
    tarjeta.addEventListener("click", abrir);
    tarjeta.addEventListener("keydown", (evento) => evento.key === "Enter" && abrir());
    const cabeza = elemento("div");
    cabeza.className = "cabeza-empresa";
    cabeza.append(elemento("b", empresa.nombre[0]), elemento("h3", empresa.nombre), etiquetaEstado(empresa.estado));
    const datos = elemento("dl");
    [
      ["Código", empresa.id],
      ["Ciudad", empresa.ciudad],
      ["Correo", empresa.correo || "—"],
      ["Teléfono", empresa.telefono || "—"],
      ["Equipos publicados", empresa.equipos],
      ["Reservas vigentes", empresa.vigentes],
      ["Advertencias", empresa.advertencias],
    ].forEach(([titulo, valor]) => datos.append(elemento("dt", titulo), elemento("dd", String(valor))));
    tarjeta.append(cabeza, datos, elemento("span", "Ver catálogo →"));
    tarjeta.lastChild.className = "ir";
    return tarjeta;
  });
  $("#lista-empresas").replaceChildren(...(tarjetas.length ? tarjetas : [elemento("p", "Todavía no hay empresas registradas.")]));
}

async function mostrarEmpresa(codigo) {
  const contenedor = $("#detalle-empresa");
  contenedor.replaceChildren(Object.assign(elemento("div"), { className: "esqueleto" }));
  const [{ empresas: cuentas }, { empresas, equipos }] = await Promise.all([traerCuentas(), api("/empresas")]);
  const cuenta = cuentas.find((e) => e.id === codigo);
  const empresa = empresas.find((e) => e.id === codigo);
  if (!cuenta || !empresa) {
    contenedor.replaceChildren(Object.assign(elemento("p", "La empresa no existe."), { className: "vacio" }));
    return;
  }
  const cabecera = elemento("section");
  cabecera.className = "ficha-empresa";
  const nombreEmpresa = elemento("div");
  nombreEmpresa.append(elemento("p", `Empresa · ${empresa.id} · ${empresa.ciudad}`), elemento("h2", empresa.nombre));
  nombreEmpresa.firstChild.className = "sobretitulo";
  const contactos = elemento("div");
  contactos.className = "contactos";
  contactos.append(
    dato("Correo", empresa.correo || "—"),
    dato("Teléfono", empresa.telefono || "Sin teléfono registrado"),
    dato("Estado de la cuenta", `${cuenta.estado} · ${cuenta.advertencias} advertencia(s)`),
  );
  cabecera.append(nombreEmpresa, contactos);
  const acciones = accionesCuenta({ correo: cuenta.cuenta, nombre: empresa.nombre, estado: cuenta.estado, advertencias: cuenta.advertencias });
  acciones.classList.add("acciones-empresa");
  const propios = equipos
    .filter((e) => e.empresa_id === codigo)
    .map((e) => ({ ...e, empresa: empresa.nombre, condiciones: empresa.condiciones, foto: `/fotos/${e.id}` }));
  const catalogo = elemento("div");
  catalogo.className = "rejilla";
  catalogo.append(...(propios.length ? propios.map(crearTarjeta) : [Object.assign(elemento("p", "Esta empresa no tiene equipos publicados."), { className: "vacio" })]));
  const panel = elemento("div");
  panel.className = "panel-empresa";
  const verPanel = crearBoton("Ver panel de la empresa", async () => {
    verPanel.disabled = true;
    await verPanelEmpresa(codigo, panel).catch((error) => avisar(error.message));
    verPanel.disabled = false;
  }, "secundario");
  acciones.prepend(verPanel);
  contenedor.replaceChildren(cabecera, acciones, elemento("h3", `Catálogo de ${empresa.nombre} (${propios.length})`), catalogo, panel);
  contenedor.querySelector("h3").className = "subtitulo";
}

const ACCIONES_HISTORIAL = {
  advertencia: "Advertencia",
  congelamiento: "Congelamiento",
  reactivacion: "Reactivación",
  eliminacion: "Eliminación de cuenta",
  cancelacion: "Cancelación de reserva",
  modificacion: "Modificación de reserva",
};
const TIPOS_ACTIVIDAD = { cliente: "Nuevo cliente", empresa: "Nueva empresa", equipo: "Maquinaria", reserva: "Reserva" };

async function cargarHistorial() {
  const { acciones, actividad, motivos } = await traerCuentas();
  const textos = { ...motivos.leves, ...motivos.graves, ...motivos.especiales, revision: "Revisión del caso" };
  const filtros = elemento("div");
  filtros.className = "filtros-historial";
  const lista = elemento("ol");
  lista.className = "notificaciones linea-tiempo";
  const pintar = (tipo) => {
    lista.replaceChildren(
      ...actividad
        .filter((a) => !tipo || a.tipo === tipo)
        .map((a) => {
          const item = elemento("li");
          item.dataset.tipo = a.tipo;
          const etiqueta = elemento("span", TIPOS_ACTIVIDAD[a.tipo] || a.tipo);
          etiqueta.className = "etiqueta";
          item.append(etiqueta, elemento("strong", a.texto), elemento("small", new Date(a.creado).toLocaleString("es-PE")));
          return item;
        }),
    );
    if (!lista.children.length) {
      lista.append(elemento("li", "Sin movimientos de este tipo."));
    }
    filtros.querySelectorAll("button").forEach((b) => b.classList.toggle("activo", b.dataset.tipo === (tipo || "")));
  };
  [["", "Todo"], ...Object.entries(TIPOS_ACTIVIDAD)].forEach(([tipo, texto]) => {
    const boton = crearBoton(texto, () => pintar(tipo), "secundario");
    boton.dataset.tipo = tipo;
    filtros.append(boton);
  });
  pintar("");
  const tablaAcciones = acciones.length
    ? tabla(
        ["Fecha", "Acción", "Cuenta o reserva", "Motivo", "Detalle", "Por"],
        acciones.map((a) => {
          const accion = elemento("span", ACCIONES_HISTORIAL[a.tipo] || a.tipo);
          accion.className = `estado-cuenta accion-${a.tipo}`;
          return [new Date(a.creado).toLocaleString("es-PE"), accion, a.objetivo, textos[a.motivo] || a.motivo, a.detalle || "—", a.autor];
        }),
      )
    : elemento("p", "El administrador todavía no realizó acciones.");
  const seccionAdmin = recuadro("Acciones del administrador", tablaAcciones, "todo");
  seccionAdmin.querySelector("h3").after(elemento("p", "Advertencias, congelamientos, reactivaciones y eliminaciones de cuentas, y cancelaciones o cambios de reservas."));
  const seccionActividad = recuadro("Actividad de clientes y empresas", filtros, "todo");
  seccionActividad.querySelector("h3").after(elemento("p", "Registros de nuevos clientes y empresas, registro, retiro y mantenimiento de maquinaria, y reservas creadas o canceladas por los clientes."));
  seccionActividad.append(lista);
  seccionAdmin.querySelector("p").className = seccionActividad.querySelector("p").className = "nota";
  $("#historial").replaceChildren(seccionAdmin, seccionActividad);
}

async function cargarClientes() {
  const { clientes } = await traerCuentas();
  $("#lista-clientes").replaceChildren(
    clientes.length
      ? tabla(
          ["Cliente", "Correo", "Registro", "Reservas", "Vigentes", "Canceladas", "Advertencias", "Estado", ""],
          clientes.map((c) => [
            c.nombre || "—",
            c.correo,
            c.registrada ? fechaCorta(c.registrada) : "—",
            c.reservas,
            c.vigentes,
            c.canceladas,
            c.advertencias,
            etiquetaEstado(c.confirmada ? c.estado : "sin confirmar"),
            accionesCuenta(c),
          ]),
        )
      : elemento("p", "Todavía no hay clientes registrados."),
  );
  $("#lista-clientes").firstChild.classList?.add("tabla-clientes");
}

async function mostrarConfiguracion() {
  const { eliminadas, motivos } = await traerCuentas();
  const seccion = (titulo, ...contenido) => {
    const nodo = elemento("section");
    nodo.className = "recuadro";
    nodo.append(elemento("h3", titulo), ...contenido);
    return nodo;
  };
  const cuenta = elemento("dl");
  [
    ["Correo", correo()],
    ["Rol", "Administrador de la plataforma"],
    ["Verificación en dos pasos", "Activa (se pide un código al ingresar)"],
  ].forEach(([titulo, valor]) => cuenta.append(elemento("dt", titulo), elemento("dd", valor)));
  const tema = crearBoton("Cambiar tema claro / oscuro", () => $("#tema").click(), "secundario");
  const reglas = elemento("dl");
  [
    ["Plazo para pagar una reserva", "15 minutos; luego se cancela y el equipo queda libre"],
    ["Anticipación mínima", "Desde mañana (por día) y 24 horas (por horas)"],
    ["Medios de pago", "Tarjeta de crédito o débito"],
    ["Reservas pendientes por cliente", "Máximo 3"],
    ["Reservas vigentes por cliente", "Máximo 10"],
    ["Monto máximo por reserva", "S/ 50 000"],
    ["Cancelación por el cliente", "Hasta 2 días antes del inicio, con devolución"],
    ["Advertencias para congelar por falta leve", "2 en los últimos 180 días"],
  ].forEach(([titulo, valor]) => reglas.append(elemento("dt", titulo), elemento("dd", valor)));
  const nota = elemento("p", "Estas reglas se fijan en el código y en Terraform (por ejemplo, minutos_vencimiento), para que no se cambien sin un despliegue revisado.");
  nota.className = "nota";
  const leer = crearBoton("Marcar todas las notificaciones como leídas", () => marcarLeidas().catch((e) => avisar(e.message)), "secundario");
  const motivosCuenta = elemento("div");
  motivosCuenta.className = "columnas-motivos";
  [["Faltas leves (advertencia)", motivos.leves], ["Faltas graves (congelar o eliminar)", motivos.graves], ["Otros casos de eliminación", motivos.especiales]].forEach(
    ([titulo, grupo]) => {
      const caja = elemento("div");
      caja.append(elemento("h4", titulo), lista(Object.values(grupo), "politica"));
      motivosCuenta.append(caja);
    },
  );
  const historial = eliminadas.length
    ? tabla(["Cuenta", "Rol", "Motivo", "Detalle", "Fecha", "Por"], eliminadas.map((e) => [e.correo, e.rol, e.motivo, e.detalle, fechaCorta(e.fecha), e.autor]))
    : elemento("p", "No se ha eliminado ninguna cuenta.");
  $("#configuracion").replaceChildren(
    seccion("Mi cuenta", cuenta, tema),
    seccion("Reglas de reservas y pagos", reglas, nota),
    seccion("Política de moderación", lista(POLITICA, "politica")),
    seccion("Motivos permitidos", motivosCuenta),
    seccion("Notificaciones", elemento("p", "La campana de arriba muestra los últimos registros de clientes, empresas y maquinaria. El detalle completo está en Historial."), leer),
    seccion("Cuentas eliminadas (historial conservado)", historial),
  );
}
