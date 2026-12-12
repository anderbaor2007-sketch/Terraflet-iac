import { $, avisar, conIcono, crearBoton, elemento } from "../nucleo/dom.js";
import { fechaCorta, importe } from "../nucleo/formato.js";
import { api } from "../servicios/api.js";
import { roles } from "../servicios/auth.js";
import { crearFoto, etiquetas, textoOcupado } from "./catalogo.js";
import { abrirTerminos } from "./empresa.js";
import { abrirReserva, horario } from "./reservas.js";

export function dato(titulo, contenido) {
  const caja = elemento("div");
  caja.className = "dato-ficha";
  caja.append(elemento("span", titulo), typeof contenido === "string" ? elemento("strong", contenido) : contenido);
  return caja;
}

export async function mostrarFicha(codigo) {
  const contenedor = $("#ficha-equipo");
  contenedor.replaceChildren(Object.assign(elemento("div"), { className: "esqueleto" }));
  const { equipos } = await api(`/equipos?${new URLSearchParams({ codigo })}`);
  const equipo = equipos[0];
  const volver = $("#vista-equipo .volver");
  volver.href = roles().administrador && equipo ? `#empresa/${encodeURIComponent(equipo.empresa_id)}` : "#catalogo";
  volver.textContent = roles().administrador ? "← Volver a la empresa" : "← Volver al catálogo";
  if (!equipo) {
    contenedor.replaceChildren(Object.assign(elemento("p", "Este equipo ya no está disponible en el catálogo."), { className: "vacio" }));
    return;
  }
  const empresa = elemento("section");
  empresa.className = "ficha-empresa";
  const nombreEmpresa = elemento("div");
  nombreEmpresa.append(elemento("p", "Empresa propietaria"), elemento("h2", equipo.empresa));
  nombreEmpresa.firstChild.className = "sobretitulo";
  const contactos = elemento("div");
  contactos.className = "contactos";
  const correo = elemento("a", equipo.empresa_correo);
  correo.href = `mailto:${equipo.empresa_correo}?subject=${encodeURIComponent(`Consulta por ${equipo.nombre} (${equipo.id})`)}`;
  contactos.append(dato("Correo", correo));
  if (equipo.empresa_telefono) {
    const numero = equipo.empresa_telefono.replace(/[^0-9+]/g, "");
    const llamar = elemento("a", equipo.empresa_telefono);
    llamar.href = `tel:${numero}`;
    const mensaje = elemento("a", "Escribir por WhatsApp");
    mensaje.href = `https://wa.me/${numero.replace("+", "").replace(/^9/, "519")}`;
    mensaje.target = "_blank";
    mensaje.rel = "noopener";
    const telefono = elemento("div");
    telefono.append(llamar, mensaje);
    contactos.append(dato("Teléfono", telefono));
  } else {
    contactos.append(dato("Teléfono", "La empresa aún no registró un teléfono"));
  }
  empresa.append(nombreEmpresa, contactos);

  const detalle = elemento("section");
  detalle.className = "ficha-detalle";
  const texto = elemento("div");
  texto.className = "ficha-texto";
  const precio = elemento("div");
  precio.className = "precio-grande";
  precio.append(importe(equipo));
  texto.append(
    elemento("h3", equipo.nombre),
    conIcono("p", "etiqueta", `${equipo.marca} · ${equipo.categoria} · ${equipo.id}`),
    conIcono("p", "ciudad", equipo.ciudad),
    etiquetas(equipo),
    precio,
    elemento(
      "p",
      equipo.con_operador
        ? "Incluye operador: su pago ya está dentro de la tarifa."
        : "No incluye operador: el cliente pone a su propio operador.",
    ),
    elemento(
      "p",
      equipo.unidad === "hora"
        ? `Horario de alquiler: de ${horario(equipo)}. Se reserva con al menos 24 horas de anticipación.`
        : "Se reserva con al menos un día de anticipación.",
    ),
  );
  if (equipo.mantenimiento_hasta) {
    const aviso = elemento("p", `En mantenimiento hasta el ${fechaCorta(equipo.mantenimiento_hasta)}: ${equipo.mantenimiento_falla}`);
    aviso.className = "falla";
    texto.append(aviso);
  }
  if (equipo.descripcion) {
    texto.append(elemento("p", equipo.descripcion));
  }
  texto.append(elemento("p", `Condiciones: ${equipo.condiciones || "sin condiciones adicionales"}`));
  const fechas = elemento("ul");
  fechas.className = "ocupado-ficha";
  const botones = elemento("div");
  botones.className = "acciones";
  if (roles().perfil === "cliente") {
    botones.append(crearBoton("Reservar", () => abrirReserva(equipo)));
  }
  botones.append(crearBoton("Términos y condiciones", () => abrirTerminos(equipo.empresa_id).catch((e) => avisar(e.message)), "secundario"));
  texto.append(elemento("h4", "Próximos 30 días"), fechas, botones);
  detalle.append(crearFoto(equipo), texto);
  contenedor.replaceChildren(empresa, detalle);
  const datos = await api(`/disponibilidad/${encodeURIComponent(equipo.id)}`);
  fechas.replaceChildren(
    ...(datos.ocupado.length ? datos.ocupado.map((r) => elemento("li", textoOcupado(r))) : [elemento("li", "Libre todo el periodo")]),
  );
}
