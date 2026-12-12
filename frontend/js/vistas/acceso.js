import { estado } from "../nucleo/estado.js";

const REGLAS = {
  largo: (clave) => clave.length >= 8,
  mayuscula: (clave) => /[A-Z]/.test(clave),
  minuscula: (clave) => /[a-z]/.test(clave),
  numero: (clave) => /[0-9]/.test(clave),
  simbolo: (clave) => /[^A-Za-z0-9]/.test(clave),
  espacios: (clave) => clave !== "" && clave === clave.trim(),
};

export function validarClave(formulario) {
  const { clave, repetida } = formulario;
  let completa = true;
  formulario.querySelectorAll("[data-regla]").forEach((requisito) => {
    const cumple = REGLAS[requisito.dataset.regla](clave.value);
    requisito.classList.toggle("cumple", cumple);
    completa &&= cumple;
  });
  clave.setCustomValidity(completa ? "" : "La contraseña no cumple todos los requisitos");
  repetida.setCustomValidity(repetida.value === clave.value ? "" : "Las contraseñas no coinciden");
}

export function entrar() {
  location.hash = estado.destino;
  estado.destino = "catalogo";
}
