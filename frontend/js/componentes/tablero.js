import { elemento, vector } from "../nucleo/dom.js";
import { duracion, fechaCorta, soles } from "../nucleo/formato.js";

export function kpi(titulo, valor, pie) {
  const tarjeta = elemento("article");
  tarjeta.className = "kpi";
  tarjeta.append(elemento("span", titulo), elemento("strong", valor));
  if (pie) {
    tarjeta.append(pie);
  }
  return tarjeta;
}

export function variacion(actual, anterior) {
  const nodo = elemento("small");
  if (!anterior) {
    nodo.textContent = actual ? "Sin mes anterior para comparar" : "Sin movimiento";
    return nodo;
  }
  const cambio = Math.round(((actual - anterior) / anterior) * 100);
  nodo.className = cambio >= 0 ? "sube" : "baja";
  nodo.textContent = `${cambio >= 0 ? "▲" : "▼"} ${Math.abs(cambio)}% frente al mes anterior`;
  return nodo;
}

export function barra(porcentaje) {
  const pista = elemento("div");
  pista.className = "barra-dato";
  const relleno = elemento("i");
  relleno.style.width = `${Math.min(100, Math.max(0, porcentaje))}%`;
  pista.append(relleno);
  return pista;
}

export function linea(valores) {
  const lienzo = vector("svg", { viewBox: "0 0 200 50", preserveAspectRatio: "none", class: "linea" });
  const tope = Math.max(...valores, 1);
  const paso = 200 / Math.max(valores.length - 1, 1);
  const puntos = valores.map((v, i) => `${i * paso},${46 - (v / tope) * 40}`);
  lienzo.append(
    vector("polygon", { points: `0,50 ${puntos.join(" ")} 200,50`, class: "area" }),
    vector("polyline", { points: puntos.join(" ") }),
  );
  return lienzo;
}

export function columnas(meses) {
  const lienzo = elemento("div");
  lienzo.className = "columnas";
  const tope = Math.max(...meses.map((m) => m.valor), 1);
  lienzo.append(
    ...meses.map((mes, i) => {
      const columna = elemento("div");
      const relleno = elemento("i");
      relleno.style.height = `${(mes.valor / tope) * 100}%`;
      relleno.title = soles(mes.valor);
      relleno.classList.toggle("actual", i === meses.length - 1);
      columna.append(elemento("b", mes.valor ? Math.round(mes.valor).toLocaleString("es-PE") : ""), relleno, elemento("span", mes.nombre));
      return columna;
    }),
  );
  return lienzo;
}

export function dona(partes) {
  const total = partes.reduce((suma, p) => suma + p.valor, 0);
  const radio = 42;
  const vuelta = 2 * Math.PI * radio;
  const grafico = vector("svg", { viewBox: "0 0 120 120", class: "dona" });
  let acumulado = 0;
  partes.forEach((parte, i) => {
    if (parte.valor) {
      const largo = (parte.valor / total) * vuelta;
      grafico.append(
        vector("circle", {
          cx: 60,
          cy: 60,
          r: radio,
          class: `tono-${i}`,
          "stroke-dasharray": `${largo} ${vuelta - largo}`,
          "stroke-dashoffset": -acumulado,
          transform: "rotate(-90 60 60)",
        }),
      );
      acumulado += largo;
    }
  });
  const centro = vector("text", { x: 60, y: 66, "text-anchor": "middle", class: "dona-total" });
  centro.textContent = total;
  grafico.append(centro);
  const leyenda = elemento("ul");
  leyenda.className = "leyenda-dona";
  leyenda.append(
    ...partes.map((parte, i) => {
      const fila = elemento("li", `${parte.nombre}: ${parte.valor}`);
      fila.className = `tono-${i}`;
      return fila;
    }),
  );
  const contenedor = elemento("div");
  contenedor.className = "dona-caja";
  contenedor.append(grafico, leyenda);
  return contenedor;
}

export function tablaRetirados(filas) {
  const tabla = elemento("table");
  tabla.className = "rendimiento";
  const cabecera = elemento("tr");
  cabecera.append(...["Equipo", "Retirado", "Motivo", "Por"].map((titulo) => elemento("th", titulo)));
  tabla.append(cabecera);
  filas.forEach((fila) => {
    const nodo = elemento("tr");
    nodo.append(
      elemento("td", `${fila.nombre} (${fila.id})`),
      elemento("td", fila.retirado ? fechaCorta(fila.retirado) : "—"),
      elemento("td", fila.retiro_motivo || "Sin motivo registrado"),
      elemento("td", fila.retirado_por || "—"),
    );
    tabla.append(nodo);
  });
  return tabla;
}

export function tablaEquipos(filas) {
  const tabla = elemento("table");
  tabla.className = "rendimiento";
  const cabecera = elemento("tr");
  cabecera.append(...["Equipo", "Ingresos", "Tiempo alquilado", "Uso 30 días"].map((titulo) => elemento("th", titulo)));
  tabla.append(cabecera);
  filas.forEach((fila) => {
    const nodo = elemento("tr");
    const uso = elemento("td");
    const medida = elemento("div");
    medida.className = "uso";
    medida.append(barra(fila.uso), elemento("span", `${Math.round(fila.uso)}%`));
    uso.append(medida);
    nodo.append(elemento("td", fila.nombre), elemento("td", soles(fila.ingresos)), elemento("td", duracion(fila.dias, fila.horas)), uso);
    tabla.append(nodo);
  });
  return tabla;
}

export function recuadro(titulo, contenido, clase) {
  const nodo = elemento("section");
  nodo.className = `recuadro ${clase || ""}`;
  nodo.append(elemento("h3", titulo), contenido);
  return nodo;
}
