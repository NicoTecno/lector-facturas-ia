// Mejoras sobre una web que también funciona sin JavaScript.
const $ = (s, raiz = document) => raiz.querySelector(s);
const $$ = (s, raiz = document) => [...raiz.querySelectorAll(s)];

// --- Ajustes: elegir un servicio rellena su dirección ---
$("#servicio")?.addEventListener("change", ev => {
  $("input[name=openai_url]").value = ev.target.value;
});

// --- Arrastrar y soltar ---
const zona = $("#zona");
if (zona) {
  const entrada = $("input[type=file]", zona);
  const texto = $("#elegidos");
  const inicial = texto.textContent;
  const mostrar = () => {
    const n = entrada.files.length;
    texto.textContent = n === 0 ? inicial : n === 1 ? entrada.files[0].name : `${n} archivos elegidos`;
  };
  entrada.addEventListener("change", mostrar);
  ["dragenter", "dragover"].forEach(e => zona.addEventListener(e, ev => {
    ev.preventDefault(); zona.classList.add("encima");
  }));
  ["dragleave", "drop"].forEach(e => zona.addEventListener(e, () => zona.classList.remove("encima")));
  zona.addEventListener("drop", ev => {
    ev.preventDefault(); entrada.files = ev.dataTransfer.files; mostrar();
  });
}

// --- Filtro por estado ---
let filtro = "todas";
function aplicarFiltro() {
  $$("[data-filtro]").forEach(b => b.setAttribute("aria-pressed", b.dataset.filtro === filtro));
  $$("tr[data-grupo]").forEach(f => f.hidden = filtro !== "todas" && f.dataset.grupo !== filtro);
}
document.addEventListener("click", ev => {
  const boton = ev.target.closest("[data-filtro]");
  if (boton) { filtro = boton.dataset.filtro; aplicarFiltro(); }
});

// --- Actualizar mientras haya facturas en la cola, sin recargar el formulario ---
async function actualizar() {
  try {
    const html = await (await fetch(location.href)).text();
    const nuevo = new DOMParser().parseFromString(html, "text/html");
    const panel = $("#panel");
    if (panel) {
      const conFoco = document.activeElement?.dataset?.filtro;
      panel.replaceWith($("#panel", nuevo));
      aplicarFiltro();
      if (conFoco) $(`[data-filtro="${conFoco}"]`)?.focus();
      if ($("#panel").dataset.encurso !== "1") $("#anuncio").textContent = "Lectura terminada.";
    } else if (!$("[data-espera]", nuevo)) {
      location.reload();
      return;
    }
  } catch { /* se reintenta en la siguiente vuelta */ }
  programar();
}
function programar() {
  if ($("#panel[data-encurso='1'], [data-espera]")) setTimeout(actualizar, 3000);
}
programar();

// --- Comprobar las sumas mientras se corrige ---
const formulario = $("#datos");
if (formulario) {
  const numero = texto => {
    let t = texto.replace(/[€$\s]/g, "");
    if (t.includes(",") && t.includes(".")) t = t.replaceAll(t.lastIndexOf(",") > t.lastIndexOf(".") ? "." : ",", "");
    return Number(t.replace(",", "."));
  };
  const suma = nombre => $$(`input[name=${nombre}]`, formulario).reduce((s, i) => s + (numero(i.value) || 0), 0);
  const euros = n => n.toLocaleString("es-ES", { minimumFractionDigits: 2, maximumFractionDigits: 2, useGrouping: "always" });
  const cinta = $("#cuadre");
  const escribir = (clave, texto) => $(`[data-cinta=${clave}]`, cinta).textContent = texto;
  const comprobar = () => {
    const base = suma("base"), cuota = suma("cuota"), retencion = Math.abs(suma("retencion"));
    const esperado = base + cuota - retencion;
    const texto = formulario.elements.total.value.trim();
    const total = texto === "" ? NaN : numero(texto);
    const diferencia = total - esperado;
    const bien = Math.abs(diferencia) <= 0.021;
    cinta.classList.toggle("no", !bien);
    Object.entries({ base, cuota, retencion, suma: esperado }).forEach(([c, n]) => escribir(c, euros(n)));
    escribir("total", Number.isNaN(total) ? "falta" : euros(total));
    escribir("diferencia", Number.isNaN(total) ? "" : euros(diferencia));
    const veredicto = bien ? "Cuadra" : "No cuadra";
    if ($("[data-cinta=veredicto]", cinta).textContent !== veredicto) escribir("veredicto", veredicto);
    cinta.hidden = false;
  };
  formulario.addEventListener("input", comprobar);
  comprobar();
}
