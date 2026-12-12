const LADO = 256;
const ZOOM_MIN = 3;
const ZOOM_MAX = 18;
const AZULEJOS = "https://tile.openstreetmap.org";

function proyectar(lat, lng, zoom) {
  const mundo = LADO * 2 ** zoom;
  const seno = Math.sin((lat * Math.PI) / 180);
  return { x: ((lng + 180) / 360) * mundo, y: (0.5 - Math.log((1 + seno) / (1 - seno)) / (4 * Math.PI)) * mundo };
}

function desproyectar(x, y, zoom) {
  const mundo = LADO * 2 ** zoom;
  const angulo = Math.PI - (2 * Math.PI * y) / mundo;
  return { lat: (180 / Math.PI) * Math.atan(Math.sinh(angulo)), lng: (x / mundo) * 360 - 180 };
}

function elemento(etiqueta, clase) {
  const nodo = document.createElement(etiqueta);
  nodo.className = clase;
  return nodo;
}

export function crearMapa(contenedor, alElegir, opciones = {}) {
  const vista = { lat: -8.1116, lng: -79.0288, zoom: 6 };
  const azulejos = elemento("div", "mapa-azulejos");
  const ruta = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  ruta.setAttribute("class", "mapa-ruta");
  const capa = elemento("div", "mapa-marcas");
  const controles = elemento("div", "mapa-controles");
  const mas = Object.assign(elemento("button", ""), { type: "button", textContent: "+", title: "Acercar" });
  const menos = Object.assign(elemento("button", ""), { type: "button", textContent: "−", title: "Alejar" });
  const credito = Object.assign(elemento("small", "mapa-credito"), { textContent: "© OpenStreetMap" });
  controles.append(mas, menos);
  contenedor.append(azulejos, ruta, capa, controles, credito);

  const imagenes = new Map();
  const marcas = new Map();
  let puntosRuta = [];
  let seleccionada = null;
  let vuelo = 0;

  function dibujar() {
    const ancho = contenedor.clientWidth;
    const alto = contenedor.clientHeight;
    if (!ancho || !alto) {
      return;
    }
    contenedor.classList.toggle("cerca", vista.zoom >= 14);
    const base = Math.floor(vista.zoom);
    const escala = 2 ** (vista.zoom - base);
    const centro = proyectar(vista.lat, vista.lng, base);
    const izquierda = centro.x - ancho / (2 * escala);
    const arriba = centro.y - alto / (2 * escala);
    const cantidad = 2 ** base;
    const vigentes = new Set();
    for (let tx = Math.floor(izquierda / LADO); tx <= Math.floor((izquierda + ancho / escala) / LADO); tx += 1) {
      for (let ty = Math.floor(arriba / LADO); ty <= Math.floor((arriba + alto / escala) / LADO); ty += 1) {
        if (ty < 0 || ty >= cantidad) {
          continue;
        }
        const llave = `${base}/${tx}/${ty}`;
        vigentes.add(llave);
        let imagen = imagenes.get(llave);
        if (!imagen) {
          imagen = Object.assign(new Image(), { alt: "", draggable: false });
          imagen.addEventListener("error", () => (imagen.style.visibility = "hidden"));
          imagen.src = `${AZULEJOS}/${base}/${((tx % cantidad) + cantidad) % cantidad}/${ty}.png`;
          imagenes.set(llave, imagen);
          azulejos.append(imagen);
        }
        Object.assign(imagen.style, {
          left: `${(tx * LADO - izquierda) * escala}px`,
          top: `${(ty * LADO - arriba) * escala}px`,
          width: `${LADO * escala + 0.5}px`,
          height: `${LADO * escala + 0.5}px`,
        });
      }
    }
    for (const [llave, imagen] of imagenes) {
      if (!vigentes.has(llave)) {
        imagen.remove();
        imagenes.delete(llave);
      }
    }
    for (const marca of marcas.values()) {
      const p = proyectar(marca.datos.lat, marca.datos.lng, base);
      marca.nodo.style.transform = `translate(${(p.x - izquierda) * escala}px, ${(p.y - arriba) * escala}px)`;
    }
    ruta.setAttribute("viewBox", `0 0 ${ancho} ${alto}`);
    ruta.replaceChildren();
    if (puntosRuta.length > 1) {
      const linea = document.createElementNS("http://www.w3.org/2000/svg", "polyline");
      linea.setAttribute(
        "points",
        puntosRuta
          .map((punto) => {
            const p = proyectar(punto.latitud, punto.longitud, base);
            return `${(p.x - izquierda) * escala},${(p.y - arriba) * escala}`;
          })
          .join(" "),
      );
      ruta.append(linea);
    }
  }

  function mover(dx, dy) {
    const p = proyectar(vista.lat, vista.lng, vista.zoom);
    const nuevo = desproyectar(p.x - dx, p.y - dy, vista.zoom);
    vista.lat = Math.max(-84, Math.min(84, nuevo.lat));
    vista.lng = nuevo.lng;
    dibujar();
  }

  function volar(lat, lng, zoom, duracion = 700) {
    const turno = ++vuelo;
    const origen = { ...vista };
    const destino = Math.max(ZOOM_MIN, Math.min(ZOOM_MAX, zoom));
    const inicio = performance.now();
    const paso = (ahora) => {
      if (turno !== vuelo) {
        return;
      }
      const t = Math.min(1, (ahora - inicio) / duracion);
      const suave = t < 0.5 ? 2 * t * t : 1 - (-2 * t + 2) ** 2 / 2;
      vista.lat = origen.lat + (lat - origen.lat) * suave;
      vista.lng = origen.lng + (lng - origen.lng) * suave;
      vista.zoom = origen.zoom + (destino - origen.zoom) * suave;
      dibujar();
      if (t < 1) {
        requestAnimationFrame(paso);
      }
    };
    requestAnimationFrame(paso);
  }

  function elegir(id) {
    seleccionada = id;
    for (const [codigo, marca] of marcas) {
      marca.nodo.classList.toggle("elegida", codigo === id);
    }
  }

  let arrastre = null;
  let toque = null;
  contenedor.addEventListener("pointerdown", (evento) => {
    if (evento.target.closest("button")) {
      return;
    }
    vuelo += 1;
    arrastre = { x: evento.clientX, y: evento.clientY };
    toque = { x: evento.clientX, y: evento.clientY };
    contenedor.setPointerCapture(evento.pointerId);
    contenedor.classList.add("arrastrando");
  });
  contenedor.addEventListener("pointermove", (evento) => {
    if (arrastre) {
      mover(evento.clientX - arrastre.x, evento.clientY - arrastre.y);
      arrastre = { x: evento.clientX, y: evento.clientY };
    }
  });
  const soltar = () => {
    arrastre = null;
    contenedor.classList.remove("arrastrando");
  };
  contenedor.addEventListener("pointerup", (evento) => {
    const quieto = toque && Math.hypot(evento.clientX - toque.x, evento.clientY - toque.y) < 5;
    toque = null;
    soltar();
    if (quieto && opciones.alTocar) {
      const caja = contenedor.getBoundingClientRect();
      const centro = proyectar(vista.lat, vista.lng, vista.zoom);
      const punto = desproyectar(
        centro.x + evento.clientX - caja.left - caja.width / 2,
        centro.y + evento.clientY - caja.top - caja.height / 2,
        vista.zoom,
      );
      opciones.alTocar(punto.lat, punto.lng);
    }
  });
  contenedor.addEventListener("pointercancel", soltar);
  contenedor.addEventListener(
    "wheel",
    (evento) => {
      evento.preventDefault();
      volar(vista.lat, vista.lng, Math.round(vista.zoom) + (evento.deltaY < 0 ? 1 : -1), 250);
    },
    { passive: false },
  );
  mas.addEventListener("click", () => volar(vista.lat, vista.lng, Math.round(vista.zoom) + 1, 250));
  menos.addEventListener("click", () => volar(vista.lat, vista.lng, Math.round(vista.zoom) - 1, 250));
  new ResizeObserver(dibujar).observe(contenedor);

  function poner(datos) {
    let marca = marcas.get(datos.id);
    if (!marca) {
      const nodo = elemento("button", "pin");
      nodo.type = "button";
      const punto = elemento("i", "");
      const texto = elemento("span", "");
      nodo.append(punto, texto);
      nodo.addEventListener("click", () => alElegir(nodo.dataset.id));
      capa.append(nodo);
      marca = { nodo, datos };
      marcas.set(datos.id, marca);
    }
    marca.datos = datos;
    marca.nodo.dataset.id = datos.id;
    marca.nodo.dataset.estado = datos.estado;
    marca.nodo.title = `${datos.nombre} · ${datos.id}`;
    marca.nodo.querySelector("span").textContent = datos.id;
    marca.nodo.classList.toggle("elegida", datos.id === seleccionada);
  }

  return {
    ponerMarcadores(lista) {
      for (const [codigo, marca] of marcas) {
        marca.nodo.remove();
        marcas.delete(codigo);
      }
      lista.forEach(poner);
      dibujar();
    },
    ajustar() {
      const lista = [...marcas.values()].map((m) => m.datos);
      if (!lista.length) {
        return;
      }
      const lats = lista.map((m) => m.lat);
      const lngs = lista.map((m) => m.lng);
      const lat = (Math.min(...lats) + Math.max(...lats)) / 2;
      const lng = (Math.min(...lngs) + Math.max(...lngs)) / 2;
      let zoom = 13;
      while (zoom > ZOOM_MIN) {
        const a = proyectar(Math.max(...lats), Math.min(...lngs), zoom);
        const b = proyectar(Math.min(...lats), Math.max(...lngs), zoom);
        if (b.x - a.x < contenedor.clientWidth - 160 && b.y - a.y < contenedor.clientHeight - 160) {
          break;
        }
        zoom -= 1;
      }
      volar(lat, lng, zoom, 500);
    },
    mostrar(datos, zoom = 16) {
      poner(datos);
      elegir(datos.id);
      volar(datos.lat, datos.lng, zoom);
    },
    centrar(lat, lng, zoom = 13) {
      volar(lat, lng, zoom, 300);
    },
    trazarRuta(puntos) {
      puntosRuta = puntos;
      dibujar();
    },
    redimensionar: dibujar,
  };
}
