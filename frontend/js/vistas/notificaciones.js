import { $, avisar, elemento } from "../nucleo/dom.js";
import { api } from "../servicios/api.js";

export async function traerNotificaciones() {
  const { notificaciones } = await api("/notificaciones");
  pintarCampana(notificaciones);
  return notificaciones;
}

function pintarCampana(notificaciones) {
  const nuevas = notificaciones.filter((n) => !n.leida);
  $("#contador-campana").textContent = nuevas.length > 9 ? "9+" : nuevas.length;
  $("#contador-campana").hidden = !nuevas.length;
  $("#leer-campana").disabled = !nuevas.length;
  const recientes = notificaciones.slice(0, 15);
  $("#items-campana").replaceChildren(
    ...(recientes.length
      ? recientes.map((n) => {
          const item = elemento("li");
          item.dataset.tipo = n.tipo;
          item.classList.toggle("nueva", !n.leida);
          item.append(elemento("span", n.texto), elemento("small", new Date(n.creado).toLocaleString("es-PE")));
          return item;
        })
      : [elemento("li", "Sin notificaciones todavía.")]),
  );
}

export async function marcarLeidas() {
  await api("/notificaciones", { metodo: "PUT", cuerpo: { accion: "leer" } });
  await traerNotificaciones();
  avisar("Notificaciones marcadas como leídas");
}
