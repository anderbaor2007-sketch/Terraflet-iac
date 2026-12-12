import { elemento } from "./dom.js";

export const UNIDAD = { dia: "día", hora: "hora" };

export function duracion(dias, horas) {
  return [dias ? `${dias} día(s)` : "", horas ? `${horas} h` : ""].filter(Boolean).join(" · ") || "0";
}

export function importe(equipo) {
  const caja = elemento("div");
  caja.append(elemento("strong", soles(equipo.tarifa_dia)), elemento("small", `/ ${UNIDAD[equipo.unidad] || "día"}`));
  return caja;
}

export function soles(valor) {
  return `S/ ${Number(valor).toLocaleString("es-PE", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
}

export function hora(valor) {
  return `${String(valor).padStart(2, "0")}:00`;
}

export function sumarDias(fecha, dias) {
  return new Date(Date.parse(fecha) + dias * 864e5).toISOString().slice(0, 10);
}

export function manana() {
  return sumarDias(new Date().toLocaleDateString("en-CA", { timeZone: "America/Lima" }), 1);
}

export function restante(vence) {
  const segundos = Math.max(0, Math.round(vence - Date.now() / 1000));
  return `${Math.floor(segundos / 60)}:${String(segundos % 60).padStart(2, "0")}`;
}

export function fechaCorta(texto) {
  return new Date(`${texto}T00:00:00`).toLocaleDateString("es-PE", { day: "numeric", month: "short", year: "numeric" });
}
