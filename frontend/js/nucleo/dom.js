export const $ = (selector) => document.querySelector(selector);
export const $$ = (selector) => document.querySelectorAll(selector);

let temporizador;

export function avisar(mensaje) {
  const aviso = $("#aviso");
  ($("dialog[open]") || document.body).append(aviso);
  aviso.textContent = mensaje;
  aviso.hidden = false;
  clearTimeout(temporizador);
  temporizador = setTimeout(() => (aviso.hidden = true), 6000);
}

export function crearBoton(texto, accion, clase) {
  const boton = elemento("button", texto);
  boton.type = "button";
  boton.className = clase || "";
  boton.addEventListener("click", accion);
  return boton;
}

export function campo(titulo, control) {
  const etiqueta = elemento("label", titulo);
  etiqueta.append(control);
  return etiqueta;
}

export function tabla(titulos, filas) {
  const nodo = elemento("table");
  nodo.className = "rendimiento cuentas";
  const cabecera = elemento("tr");
  cabecera.append(...titulos.map((t) => elemento("th", t)));
  nodo.append(cabecera);
  filas.forEach((celdas) => {
    const fila = elemento("tr");
    fila.append(
      ...celdas.map((contenido) => {
        const celda = elemento("td");
        celda.append(typeof contenido === "object" ? contenido : String(contenido));
        return celda;
      }),
    );
    nodo.append(fila);
  });
  return nodo;
}

export function lista(items, clase) {
  const nodo = elemento("ul");
  nodo.className = clase;
  nodo.append(...items.map((texto) => elemento("li", texto)));
  return nodo;
}

export function icono(nombre, clase = "ico") {
  const svg = vector("svg", { class: clase, "aria-hidden": "true" });
  svg.append(vector("use", { href: `#i-${nombre}` }));
  return svg;
}

export function conIcono(etiqueta, nombre, texto) {
  const nodo = elemento(etiqueta);
  nodo.className = "con-icono";
  nodo.append(icono(nombre), elemento("span", texto));
  return nodo;
}

export function elemento(etiqueta, texto) {
  const nodo = document.createElement(etiqueta);
  if (texto !== undefined) {
    nodo.textContent = texto;
  }
  return nodo;
}

export function alEnviar(selector, accion) {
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

export function vector(etiqueta, atributos) {
  const nodo = document.createElementNS("http://www.w3.org/2000/svg", etiqueta);
  Object.entries(atributos).forEach(([clave, valor]) => nodo.setAttribute(clave, valor));
  return nodo;
}
