/**
 * ERP Perfumería Royalty - Frontend Controller
 */

let catalogoProductos = [];        // Filtrado — solo para tabla de inventario
let catalogoProductosTodos = [];   // Sin filtros — para selectores en modales
let listaPacks = [];
let chartPedidos = null;
let chartVentasCategoria = null;
let chartEvolucionVentas = null;
let filtroCatActual = '';
let filtroStockBajoActivo = false;
let searchTimeout = null;

// AbortController para evitar condición de carrera en filtros de Inventario
let inventarioAbortController = null;

// Configuración actual (IGV, nombre, logo)
let configActual = {
  nombre_negocio: 'Perfumería Royalty',
  logo_url: null,
  igv_activo: true,
  igv_porcentaje: 18.00
};

// Estados de "ocultar anulados/cancelados" por sección
let ocultarAnuladosCompras = false;
let ocultarAnuladosCotizaciones = false;
let ocultarAnuladosPedidos = false;

document.addEventListener('DOMContentLoaded', () => {
  restaurarEstadoSidebar();
  lucide.createIcons();
  cargarConfiguracion();
  cargarDashboard();
  cargarCatalogoCompleto();   // Carga catálogo sin filtros para los modales
  cargarProductos();          // Carga catálogo filtrado para la tabla de inventario
  cargarPacks();
  cargarCompras();
  cargarCotizaciones();
  cargarPedidos();

  // Fecha por defecto para Guía General del Día (hoy)
  const hoyStr = new Date().toISOString().split('T')[0];
  const inputFechaGuia = document.getElementById('guia-general-fecha');
  if (inputFechaGuia && !inputFechaGuia.value) inputFechaGuia.value = hoyStr;
});

// Carga todos los productos activos sin ningún filtro (para modales)
async function cargarCatalogoCompleto() {
  try {
    const res = await fetch('/productos');
    if (!res.ok) return;
    catalogoProductosTodos = await res.json();
  } catch (e) {
    console.error('Error cargando catálogo completo:', e);
  }
}

// --- TOAST NOTIFICATIONS ---
function showToast(message, type = 'success') {
  const container = document.getElementById('toast-container');
  const toast = document.createElement('div');
  const bgColor = type === 'success' ? 'bg-emerald-600' : type === 'error' ? 'bg-red-600' : 'bg-slate-800';
  const icon = type === 'success' ? 'check-circle' : type === 'error' ? 'alert-circle' : 'info';

  toast.className = `${bgColor} text-white px-4 py-3 rounded-xl shadow-lg flex items-center space-x-2 text-sm pointer-events-auto transform transition-all duration-300 translate-y-2 opacity-0`;
  toast.innerHTML = `<i data-lucide="${icon}" class="w-4 h-4"></i><span>${message}</span>`;
  container.appendChild(toast);
  lucide.createIcons({ root: toast });

  requestAnimationFrame(() => {
    toast.classList.remove('translate-y-2', 'opacity-0');
  });

  setTimeout(() => {
    toast.classList.add('opacity-0', 'translate-y-2');
    setTimeout(() => toast.remove(), 300);
  }, 3500);
}

// --- SIDEBAR TOGGLE & ESTADO PERSISTENTE ---
function toggleSidebar() {
  const sidebar = document.getElementById('sidebar');
  if (!sidebar) return;
  sidebar.classList.toggle('collapsed');
  const isCollapsed = sidebar.classList.contains('collapsed');
  try {
    localStorage.setItem('sidebar_collapsed', isCollapsed ? 'true' : 'false');
  } catch (e) {}
  const icon = document.getElementById('sidebar-toggle-icon');
  if (icon) {
    icon.setAttribute('data-lucide', isCollapsed ? 'chevrons-right' : 'chevrons-left');
    lucide.createIcons();
  }
}

function restaurarEstadoSidebar() {
  try {
    if (localStorage.getItem('sidebar_collapsed') === 'true') {
      const sidebar = document.getElementById('sidebar');
      if (sidebar) sidebar.classList.add('collapsed');
      const icon = document.getElementById('sidebar-toggle-icon');
      if (icon) icon.setAttribute('data-lucide', 'chevrons-right');
    }
  } catch (e) {}
}

// --- PAGINACIÓN GLOBAL ERP (20 POR PÁGINA) ---
const ITEMS_POR_PAGINA = 20;
const paginacionEstado = {
  inventario: 1,
  compras: 1,
  cotizaciones: 1,
  pedidos: 1,
  kardex: 1
};

function cambiarPagina(modulo, nuevaPagina) {
  paginacionEstado[modulo] = Math.max(1, nuevaPagina);
  if (modulo === 'inventario') renderTablaInventario();
  else if (modulo === 'compras') renderTablaCompras();
  else if (modulo === 'cotizaciones') renderTablaCotizaciones();
  else if (modulo === 'pedidos') renderTablaPedidos();
  else if (modulo === 'kardex') renderTablaKardex();
}

function renderPaginacion(containerId, modulo, totalItems, paginaActual, itemsPorPagina) {
  const container = document.getElementById(containerId);
  if (!container) return;
  if (!totalItems || totalItems === 0) {
    container.innerHTML = '';
    return;
  }
  const totalPaginas = Math.max(1, Math.ceil(totalItems / itemsPorPagina));
  if (paginaActual > totalPaginas) {
    paginaActual = totalPaginas;
    paginacionEstado[modulo] = totalPaginas;
  }
  const inicio = (paginaActual - 1) * itemsPorPagina + 1;
  const fin = Math.min(paginaActual * itemsPorPagina, totalItems);

  let opciones = '';
  for (let p = 1; p <= totalPaginas; p++) {
    opciones += `<option value="${p}" ${p === paginaActual ? 'selected' : ''}>Página ${p}</option>`;
  }

  container.innerHTML = `
    <div class="px-3 py-2 bg-slate-50 border-t border-slate-200 flex flex-col sm:flex-row items-center justify-between gap-2 text-xs text-slate-600">
      <div class="font-medium text-slate-600">
        Mostrando <span class="font-semibold text-slate-900 tabular-nums font-mono">${inicio}</span> a <span class="font-semibold text-slate-900 tabular-nums font-mono">${fin}</span> de <span class="font-semibold text-slate-900 tabular-nums font-mono">${totalItems}</span> registros
      </div>
      <div class="flex items-center gap-1.5">
        <button onclick="cambiarPagina('${modulo}', ${paginaActual - 1})" ${paginaActual <= 1 ? 'disabled class="px-2.5 py-1 rounded border border-slate-200 text-slate-300 cursor-not-allowed text-xs"' : 'class="px-2.5 py-1 rounded border border-slate-300 bg-white hover:bg-slate-100 text-slate-700 shadow-xs transition text-xs font-medium"'} title="Página anterior">
          &larr; Anterior
        </button>
        <div class="flex items-center gap-1">
          <select onchange="cambiarPagina('${modulo}', parseInt(this.value))" class="px-2 py-0.5 border border-slate-300 rounded bg-white text-xs font-medium text-slate-700 focus:outline-none">
            ${opciones}
          </select>
          <span class="text-slate-500">de ${totalPaginas}</span>
        </div>
        <button onclick="cambiarPagina('${modulo}', ${paginaActual + 1})" ${paginaActual >= totalPaginas ? 'disabled class="px-2.5 py-1 rounded border border-slate-200 text-slate-300 cursor-not-allowed text-xs"' : 'class="px-2.5 py-1 rounded border border-slate-300 bg-white hover:bg-slate-100 text-slate-700 shadow-xs transition text-xs font-medium"'} title="Página siguiente">
          Siguiente &rarr;
        </button>
      </div>
    </div>
  `;
}

// --- TABS NAVIGATION ---
function switchTab(tabId) {
  document.querySelectorAll('.tab-content').forEach(el => el.classList.add('hidden'));
  const activeContent = document.getElementById(`tab-${tabId}`);
  if (activeContent) activeContent.classList.remove('hidden');

  document.querySelectorAll('.tab-btn').forEach(btn => {
    if (btn.getAttribute('data-tab') === tabId) {
      btn.classList.add('tab-active', 'text-amber-400');
      btn.classList.remove('text-zinc-400', 'text-slate-600');
    } else {
      btn.classList.remove('tab-active', 'text-amber-400');
      btn.classList.add('text-zinc-400');
    }
  });

  if (tabId === 'dashboard') cargarDashboard();
  if (tabId === 'inventario') cargarProductos();
  if (tabId === 'packs') cargarPacks();
  if (tabId === 'compras') cargarCompras();
  if (tabId === 'cotizaciones') cargarCotizaciones();
  if (tabId === 'pedidos') cargarPedidos();
  if (tabId === 'kardex') cargarKardex();
}

// --- CONFIGURACIÓN & HEADER ---
async function cargarConfiguracion() {
  try {
    const res = await fetch('/configuracion');
    if (res.ok) {
      const data = await res.json();
      configActual = data;
      document.getElementById('header-store-name').textContent = data.nombre_negocio;
      const configNameInput = document.getElementById('config-nombre-negocio');
      if (configNameInput) configNameInput.value = data.nombre_negocio;

      const igvActivoInput = document.getElementById('config-igv-activo');
      if (igvActivoInput) igvActivoInput.checked = !!data.igv_activo;

      const igvPorcentajeInput = document.getElementById('config-igv-porcentaje');
      if (igvPorcentajeInput) igvPorcentajeInput.value = data.igv_porcentaje !== undefined ? data.igv_porcentaje : 18.00;

      const igvContainer = document.getElementById('config-igv-porcentaje-container');
      if (igvContainer) {
        if (data.igv_activo) {
          igvContainer.classList.remove('opacity-40', 'pointer-events-none');
        } else {
          igvContainer.classList.add('opacity-40', 'pointer-events-none');
        }
      }

      if (data.logo_url) {
        const headerLogo = document.getElementById('header-logo-container');
        headerLogo.innerHTML = `<img src="${data.logo_url}" class="w-full h-full object-cover">`;
        const previewLogo = document.getElementById('config-logo-preview');
        if (previewLogo) previewLogo.innerHTML = `<img src="${data.logo_url}" class="w-full h-full object-cover">`;
      }
    }
  } catch (e) {
    console.error('Error cargando configuración:', e);
  }
}

async function guardarConfiguracionIGV() {
  const activo = document.getElementById('config-igv-activo').checked;
  const porcentaje = parseFloat(document.getElementById('config-igv-porcentaje').value) || 0.0;
  try {
    const res = await fetch('/configuracion', {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ igv_activo: activo, igv_porcentaje: porcentaje })
    });
    if (res.ok) {
      showToast('Configuración de IGV guardada exitosamente');
      await cargarConfiguracion();
      calcularTotalCotizacion();
      calcularTotalPedido();
    } else {
      const err = await res.json();
      showToast(err.detail || 'Error actualizando IGV', 'error');
    }
  } catch (e) {
    showToast('Error de conexión', 'error');
  }
}

async function guardarNombreNegocio() {
  const nombre = document.getElementById('config-nombre-negocio').value;
  try {
    const res = await fetch('/configuracion', {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ nombre_negocio: nombre })
    });
    if (res.ok) {
      showToast('Nombre comercial actualizado con éxito');
      cargarConfiguracion();
    }
  } catch (e) {
    showToast('Error al actualizar nombre', 'error');
  }
}

async function subirLogoNegocio() {
  const fileInput = document.getElementById('config-logo-input');
  if (!fileInput.files.length) return showToast('Seleccione un archivo de imagen', 'error');

  const formData = new FormData();
  formData.append('file', fileInput.files[0]);

  try {
    const res = await fetch('/configuracion/logo', { method: 'POST', body: formData });
    if (res.ok) {
      showToast('Logo actualizado correctamente');
      cargarConfiguracion();
    } else {
      showToast('Error al subir el logo', 'error');
    }
  } catch (e) {
    showToast('Error de conexión', 'error');
  }
}

// --- REINICIAR BASE DE DATOS (BLOCK 4) ---
async function reiniciarBaseDatos() {
  const confirmacion = prompt('ADVERTENCIA CRÍTICA:\nEsta acción borrará TODOS los Productos, Packs, Compras, Cotizaciones, Pedidos y el Kardex para permitir cargar datos reales desde cero.\n\nEl nombre del negocio y el logo se mantendrán intactos.\n\nEscriba "REINICIAR" para confirmar:');
  if (confirmacion !== 'REINICIAR') {
    if (confirmacion !== null) {
      alert('Operación cancelada. El texto ingresado no coincide con "REINICIAR".');
    }
    return;
  }

  try {
    const res = await fetch('/configuracion/reset-database', { method: 'POST' });
    if (res.ok) {
      const data = await res.json();
      showToast(data.message || 'Base de datos reiniciada con éxito');
      // Recargar todos los módulos
      cargarCatalogoCompleto();
      cargarProductos();
      cargarPacks();
      cargarCompras();
      cargarCotizaciones();
      cargarPedidos();
      cargarDashboard();
      cargarKardex();
    } else {
      const err = await res.json();
      showToast(err.detail || 'Error al reiniciar la base de datos', 'error');
    }
  } catch (e) {
    showToast('Error de conexión con el servidor', 'error');
  }
}

// --- DASHBOARD ---
let dashFiltros = {
  desde: '',
  hasta: '',
  categoria: '',
  producto_id: null,
  periodo: 'mes'
};
let dashProductoSearchWidget = null;

function inicializarBuscadorDashboard() {
  const container = document.getElementById('dash-producto-search-container');
  if (!container || container.children.length > 0) return;
  dashProductoSearchWidget = crearBuscadorProducto(container, (prod) => {
    dashFiltros.producto_id = prod.id;
    cargarDashboard();
  }, 'Filtrar por perfume...');
}

function setFiltroFechaDashboard(periodo) {
  dashFiltros.periodo = periodo;
  const hoy = new Date();
  const formatYMD = (d) => {
    const year = d.getFullYear();
    const month = String(d.getMonth() + 1).padStart(2, '0');
    const day = String(d.getDate()).padStart(2, '0');
    return `${year}-${month}-${day}`;
  };

  if (periodo === 'hoy') {
    dashFiltros.desde = formatYMD(hoy);
    dashFiltros.hasta = formatYMD(hoy);
  } else if (periodo === 'semana') {
    const diaSem = hoy.getDay(); // 0 domingo, 1 lunes...
    const diffLunes = diaSem === 0 ? -6 : 1 - diaSem;
    const lunes = new Date(hoy);
    lunes.setDate(hoy.getDate() + diffLunes);
    dashFiltros.desde = formatYMD(lunes);
    dashFiltros.hasta = formatYMD(hoy);
  } else if (periodo === 'mes') {
    const inicioMes = new Date(hoy.getFullYear(), hoy.getMonth(), 1);
    dashFiltros.desde = formatYMD(inicioMes);
    dashFiltros.hasta = formatYMD(hoy);
  } else if (periodo === 'trimestre') {
    const hace3Meses = new Date(hoy);
    hace3Meses.setDate(hoy.getDate() - 90);
    dashFiltros.desde = formatYMD(hace3Meses);
    dashFiltros.hasta = formatYMD(hoy);
  }

  const desdeInput = document.getElementById('dash-filtro-desde');
  const hastaInput = document.getElementById('dash-filtro-hasta');
  if (desdeInput) desdeInput.value = dashFiltros.desde;
  if (hastaInput) hastaInput.value = dashFiltros.hasta;

  document.querySelectorAll('.dash-fecha-btn').forEach(btn => {
    if (btn.getAttribute('data-periodo') === periodo) {
      btn.className = 'dash-fecha-btn px-2.5 py-1 rounded-full text-xs font-semibold bg-zinc-900 text-amber-400 border border-amber-500/40 shadow-sm';
    } else {
      btn.className = 'dash-fecha-btn px-2.5 py-1 rounded-full text-xs font-semibold bg-slate-100 text-slate-700 hover:bg-slate-200';
    }
  });

  cargarDashboard();
}

function setFiltroCatDashboard(cat) {
  dashFiltros.categoria = cat;
  document.querySelectorAll('.dash-cat-btn').forEach(btn => {
    if (btn.getAttribute('data-cat') === cat) {
      btn.className = 'dash-cat-btn px-2.5 py-1 rounded-full text-xs font-semibold bg-zinc-900 text-amber-400 border border-amber-500/40 shadow-sm';
    } else {
      btn.className = 'dash-cat-btn px-2.5 py-1 rounded-full text-xs font-semibold bg-slate-100 text-slate-700 hover:bg-slate-200';
    }
  });
  cargarDashboard();
}

function aplicarFiltrosDashboard() {
  dashFiltros.periodo = 'custom';
  dashFiltros.desde = document.getElementById('dash-filtro-desde')?.value || '';
  dashFiltros.hasta = document.getElementById('dash-filtro-hasta')?.value || '';
  document.querySelectorAll('.dash-fecha-btn').forEach(btn => {
    btn.className = 'dash-fecha-btn px-2.5 py-1 rounded-full text-xs font-semibold bg-slate-100 text-slate-700 hover:bg-slate-200';
  });
  cargarDashboard();
}

function limpiarFiltrosDashboard() {
  dashFiltros.categoria = '';
  dashFiltros.producto_id = null;
  if (dashProductoSearchWidget) {
    dashProductoSearchWidget.input.value = '';
    dashProductoSearchWidget.hiddenId.value = '';
    dashProductoSearchWidget.selectedLabel.classList.add('hidden');
  }
  setFiltroFechaDashboard('mes');
  setFiltroCatDashboard('');
}

async function cargarDashboard() {
  inicializarBuscadorDashboard();

  try {
    let url = '/dashboard/resumen?';
    if (dashFiltros.desde) url += `desde=${dashFiltros.desde}&`;
    if (dashFiltros.hasta) url += `hasta=${dashFiltros.hasta}&`;
    if (dashFiltros.categoria) url += `categoria=${dashFiltros.categoria}&`;
    if (dashFiltros.producto_id) url += `producto_id=${dashFiltros.producto_id}&`;

    const res = await fetch(url);
    if (!res.ok) return;
    const data = await res.json();

    // Sincronizar fechas en inputs si están vacíos
    if (data.filtros_aplicados) {
      const desdeInput = document.getElementById('dash-filtro-desde');
      const hastaInput = document.getElementById('dash-filtro-hasta');
      if (desdeInput && !desdeInput.value) desdeInput.value = data.filtros_aplicados.desde;
      if (hastaInput && !hastaInput.value) hastaInput.value = data.filtros_aplicados.hasta;
    }

    // KPIs
    document.getElementById('kpi-ventas').textContent = `S/ ${data.kpis.total_ventas_mes.toFixed(2)}`;
    document.getElementById('kpi-compras').textContent = `S/ ${data.kpis.total_compras_mes.toFixed(2)}`;
    document.getElementById('kpi-stock-critico').textContent = data.kpis.stock_critico_conteo;
    document.getElementById('kpi-cotizaciones').textContent = data.kpis.cotizaciones_pendientes_conteo;

    // Alertas Reposición
    const repTbody = document.getElementById('dashboard-alertas-reposicion');
    if (data.alertas_reposicion.length === 0) {
      repTbody.innerHTML = `<tr><td colspan="5" class="py-4 text-center text-slate-400">Todo el stock está dentro de niveles seguros.</td></tr>`;
    } else {
      repTbody.innerHTML = data.alertas_reposicion.map(p => `
        <tr class="hover:bg-amber-50/50">
          <td class="py-2 px-2 font-medium">
            <span class="text-slate-900 font-semibold">${p.nombre}</span>
            <span class="block text-[11px] text-slate-400">${p.sku}</span>
          </td>
          <td class="py-2 px-2"><span class="px-1.5 py-0.5 rounded text-[10px] font-bold ${getCatBadgeClass(p.categoria)}">${p.categoria}</span></td>
          <td class="py-2 px-2 text-center font-bold text-red-600">${p.stock_actual}</td>
          <td class="py-2 px-2 text-center text-slate-600">${p.stock_minimo}</td>
          <td class="py-2 px-2 text-right font-bold text-amber-700">-${p.deficiencia}</td>
        </tr>
      `).join('');
    }

    // Cotizaciones Pendientes
    const cotTbody = document.getElementById('dashboard-cotizaciones-pendientes');
    if (data.cotizaciones_pendientes.length === 0) {
      cotTbody.innerHTML = `<tr><td colspan="4" class="py-4 text-center text-slate-400">No hay cotizaciones pendientes en este periodo.</td></tr>`;
    } else {
      cotTbody.innerHTML = data.cotizaciones_pendientes.map(c => `
        <tr class="hover:bg-slate-50">
          <td class="py-2 px-2 font-medium text-slate-900">
            ${c.cliente_nombre}
            <span class="block text-[11px] text-slate-400">${c.fecha}</span>
          </td>
          <td class="py-2 px-2"><span class="px-2 py-0.5 rounded text-[10px] font-semibold bg-slate-100 text-slate-700">${c.tipo_cliente}</span></td>
          <td class="py-2 px-2 text-right font-bold text-slate-800">S/ ${c.total.toFixed(2)}</td>
          <td class="py-2 px-2 text-center">
            <button onclick="switchTab('cotizaciones')" class="text-purple-600 hover:text-purple-800 font-semibold">Ver</button>
          </td>
        </tr>
      `).join('');
    }

    // Top 5 Productos
    const topTbody = document.getElementById('dashboard-top-productos');
    if (data.top_productos.length === 0) {
      topTbody.innerHTML = `<tr><td colspan="4" class="py-4 text-center text-slate-400">No hay ventas registradas para este filtro.</td></tr>`;
    } else {
      topTbody.innerHTML = data.top_productos.map(p => `
        <tr class="hover:bg-slate-50">
          <td class="py-2 font-medium text-slate-900 flex items-center gap-2">
            ${p.imagen_url ? `<img src="${p.imagen_url}" class="w-8 h-8 rounded object-cover">` : `<div class="w-8 h-8 rounded bg-slate-100 flex items-center justify-center text-slate-400"><i data-lucide="package" class="w-4 h-4"></i></div>`}
            <div>
              <p class="text-xs font-semibold">${p.nombre}</p>
              <p class="text-[10px] text-slate-400">${p.marca}</p>
            </div>
          </td>
          <td class="py-2 text-xs font-mono text-slate-600">${p.sku}</td>
          <td class="py-2"><span class="px-2 py-0.5 rounded text-[10px] font-bold ${getCatBadgeClass(p.categoria)}">${p.categoria}</span></td>
          <td class="py-2 text-right font-bold text-purple-700 text-sm">${p.unidades_vendidas} u.</td>
        </tr>
      `).join('');
    }

    // 1. Chart Pedidos por Estado
    const ctx = document.getElementById('chart-pedidos-estado');
    if (ctx) {
      const pEstados = data.pedidos_por_estado;
      const labels = Object.keys(pEstados);
      const values = Object.values(pEstados);

      if (chartPedidos) chartPedidos.destroy();

      chartPedidos = new Chart(ctx, {
        type: 'doughnut',
        data: {
          labels: labels,
          datasets: [{
            data: values,
            backgroundColor: [
              '#e2e8f0', // Pendiente (gris)
              '#3b82f6', // Confirmado (azul)
              '#8b5cf6', // Enviado (morado)
              '#10b981', // Entregado (verde)
              '#ef4444'  // Cancelado (rojo)
            ],
            borderWidth: 2,
            borderColor: '#ffffff'
          }]
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          plugins: {
            legend: { position: 'bottom', labels: { boxWidth: 12, font: { size: 11 } } }
          }
        }
      });
    }

    // 2. Chart Ventas por Categoría (Nuevo)
    const ctxCat = document.getElementById('chart-ventas-categoria');
    if (ctxCat && data.ventas_por_categoria) {
      if (chartVentasCategoria) chartVentasCategoria.destroy();
      const vCat = data.ventas_por_categoria;
      chartVentasCategoria = new Chart(ctxCat, {
        type: 'bar',
        data: {
          labels: ['Árabe (A)', 'Diseñador (D)', 'Sets (S)'],
          datasets: [{
            label: 'Ventas (S/)',
            data: [vCat.A || 0, vCat.D || 0, vCat.S || 0],
            backgroundColor: ['#d4af37', '#18181b', '#94a3b8'],
            borderRadius: 6
          }]
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          plugins: {
            legend: { display: false },
            tooltip: {
              callbacks: {
                label: (context) => `S/ ${context.parsed.y.toFixed(2)}`
              }
            }
          },
          scales: {
            y: {
              beginAtZero: true,
              ticks: {
                callback: (v) => `S/ ${v}`
              }
            }
          }
        }
      });
    }

    // 3. Chart Evolución de Ventas (Nuevo)
    const ctxEvol = document.getElementById('chart-evolucion-ventas');
    if (ctxEvol && data.evolucion_ventas) {
      if (chartEvolucionVentas) chartEvolucionVentas.destroy();
      const labels = data.evolucion_ventas.map(item => item.etiqueta);
      const values = data.evolucion_ventas.map(item => item.total);

      chartEvolucionVentas = new Chart(ctxEvol, {
        type: 'line',
        data: {
          labels: labels.length ? labels : ['Sin ventas'],
          datasets: [{
            label: 'Ventas Facturadas (S/)',
            data: values.length ? values : [0],
            borderColor: '#b8960c',
            backgroundColor: 'rgba(212, 175, 55, 0.12)',
            fill: true,
            tension: 0.3,
            pointBackgroundColor: '#18181b',
            pointBorderColor: '#d4af37',
            pointRadius: 4
          }]
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          plugins: {
            legend: { display: false },
            tooltip: {
              callbacks: {
                label: (context) => `S/ ${context.parsed.y.toFixed(2)}`
              }
            }
          },
          scales: {
            y: {
              beginAtZero: true,
              ticks: {
                callback: (v) => `S/ ${v}`
              }
            }
          }
        }
      });
    }

    lucide.createIcons();
  } catch (e) {
    console.error('Error cargando dashboard:', e);
  }
}

// --- HELPER CATEGORIAS & BADGES ---
function getCatBadgeClass(cat) {
  if (cat === 'A') return 'bg-amber-100 text-amber-900 border border-amber-400 font-bold';
  if (cat === 'D') return 'bg-zinc-900 text-amber-300 border border-amber-500/40 font-bold';
  return 'bg-stone-100 text-stone-800 border border-stone-300 font-semibold';
}

function getCatNombre(cat) {
  if (cat === 'A') return 'Árabe B2B';
  if (cat === 'D') return 'Diseñador B2C';
  return 'Sets & Sprays';
}

// --- INVENTARIO / PRODUCTOS ---
function renderTablaInventario() {
  const tbody = document.getElementById('inventario-tabla-body');
  if (!tbody) return;
  if (!catalogoProductos || catalogoProductos.length === 0) {
    tbody.innerHTML = `<tr><td colspan="11" class="py-8 text-center text-slate-400">No se encontraron productos con los filtros seleccionados.</td></tr>`;
    renderPaginacion('inventario-paginacion', 'inventario', 0, 1, ITEMS_POR_PAGINA);
    return;
  }

  const paginaActual = paginacionEstado.inventario || 1;
  const totalItems = catalogoProductos.length;
  const totalPaginas = Math.max(1, Math.ceil(totalItems / ITEMS_POR_PAGINA));
  const pag = Math.min(paginaActual, totalPaginas);
  paginacionEstado.inventario = pag;
  const inicio = (pag - 1) * ITEMS_POR_PAGINA;
  const items = catalogoProductos.slice(inicio, inicio + ITEMS_POR_PAGINA);

  tbody.innerHTML = items.map(p => {
    const esStockBajo = p.stock_actual <= p.stock_minimo;
    const stockBadge = esStockBajo
      ? `<span class="px-2 py-0.5 rounded-full text-xs font-bold bg-red-100 text-red-700 animate-pulse tabular-nums font-mono">${p.stock_actual} ⚠</span>`
      : `<span class="px-2 py-0.5 rounded-full text-xs font-semibold bg-emerald-100 text-emerald-800 tabular-nums font-mono">${p.stock_actual}</span>`;

    return `
      <tr class="hover:bg-slate-50/80 transition">
        <td class="py-1.5 px-3">
          <div class="w-8 h-8 rounded-lg overflow-hidden bg-slate-100 border border-slate-200 flex items-center justify-center relative group cursor-pointer" onclick="abrirModalFotoProducto(${p.id}, '${p.nombre.replace(/'/g, "\\'")}')">
            ${p.imagen_url ? `<img src="${p.imagen_url}" class="w-full h-full object-cover">` : `<i data-lucide="image" class="w-4 h-4 text-slate-400"></i>`}
            <div class="absolute inset-0 bg-black/40 opacity-0 group-hover:opacity-100 flex items-center justify-center text-white text-[9px] transition font-medium">Foto</div>
          </div>
        </td>
        <td class="py-1.5 px-3 font-mono text-xs font-semibold text-slate-700 tabular-nums">${p.sku}</td>
        <td class="py-1.5 px-3">
          <div class="font-semibold text-slate-900 text-xs">${p.nombre}</div>
          <div class="text-[11px] text-slate-400">${p.marca}</div>
        </td>
        <td class="py-1.5 px-3">
          <span class="px-2 py-0.5 rounded text-[11px] font-bold ${getCatBadgeClass(p.categoria)}" title="${getCatNombre(p.categoria)}">${p.categoria}</span>
        </td>
        <td class="py-1.5 px-3 text-right font-medium tabular-nums font-mono text-xs ${p.es_consultar ? 'text-amber-600 italic' : 'text-slate-800'}">
          ${p.es_consultar ? 'Consultar' : `S/ ${p.precio_b2c.toFixed(2)}`}
        </td>
        <td class="py-1.5 px-3 text-right font-medium tabular-nums font-mono text-xs ${p.es_consultar ? 'text-amber-600 italic' : 'text-slate-800'}">
          ${p.es_consultar ? 'Consultar' : `S/ ${p.precio_b2b_6.toFixed(2)}`}
        </td>
        <td class="py-1.5 px-3 text-right font-bold tabular-nums font-mono text-xs ${p.es_consultar ? 'text-amber-600 italic' : 'text-purple-700'}">
          ${p.es_consultar ? 'Consultar' : `S/ ${p.precio_b2b_12.toFixed(2)}`}
        </td>
        <td class="py-1.5 px-3 text-center">${stockBadge}</td>
        <td class="py-1.5 px-3 text-center text-xs text-slate-500 font-medium tabular-nums font-mono">${p.stock_minimo}</td>
        <td class="py-1.5 px-3 text-xs text-slate-500">${p.ubicacion || '—'}</td>
        <td class="py-1.5 px-3 text-center">
          <div class="flex items-center justify-center gap-1.5">
            <button onclick="abrirModalAjusteStock(${p.id}, '${p.nombre.replace(/'/g, "\\'")}', ${p.stock_actual})" class="p-1 hover:bg-slate-100 rounded text-slate-600 hover:text-purple-600" title="Ajuste de Stock">
              <i data-lucide="sliders" class="w-3.5 h-3.5"></i>
            </button>
            <button onclick="editarProducto(${p.id})" class="p-1 hover:bg-slate-100 rounded text-slate-600 hover:text-blue-600" title="Editar">
              <i data-lucide="edit-3" class="w-3.5 h-3.5"></i>
            </button>
          </div>
        </td>
      </tr>
    `;
  }).join('');

  renderPaginacion('inventario-paginacion', 'inventario', totalItems, pag, ITEMS_POR_PAGINA);
  lucide.createIcons();
}

async function cargarProductos() {
  if (inventarioAbortController) {
    inventarioAbortController.abort();
  }
  inventarioAbortController = new AbortController();
  const signal = inventarioAbortController.signal;

  try {
    let url = `/productos?`;
    if (filtroCatActual) url += `categoria=${filtroCatActual}&`;
    if (filtroStockBajoActivo) url += `stock_bajo=true&`;
    const searchVal = document.getElementById('inventario-search')?.value.trim();
    if (searchVal) url += `buscar=${encodeURIComponent(searchVal)}&`;

    const res = await fetch(url, { signal });
    if (!res.ok) return;
    catalogoProductos = await res.json();

    renderTablaInventario();
  } catch (e) {
    if (e.name === 'AbortError') return;
    console.error('Error cargando inventario:', e);
  }
}

function filtrarInventarioCategoria(cat) {
  filtroCatActual = cat;
  paginacionEstado.inventario = 1;
  document.querySelectorAll('.cat-pill').forEach(btn => {
    if (btn.getAttribute('data-cat') === cat) {
      btn.className = 'cat-pill px-3 py-1 rounded-full text-xs font-semibold bg-zinc-900 text-amber-400 border border-amber-500/40 shadow-sm';
    } else {
      btn.className = 'cat-pill px-3 py-1 rounded-full text-xs font-semibold bg-slate-100 text-slate-700 hover:bg-slate-200 border border-transparent';
    }
  });
  cargarProductos();
}

function toggleFiltroStockBajo() {
  filtroStockBajoActivo = !filtroStockBajoActivo;
  paginacionEstado.inventario = 1;
  const btn = document.getElementById('btn-filtro-stock-bajo');
  if (filtroStockBajoActivo) {
    btn.className = 'px-3 py-1 rounded-full text-xs font-semibold bg-amber-600 text-white border border-amber-600';
  } else {
    btn.className = 'px-3 py-1 rounded-full text-xs font-semibold bg-amber-50 text-amber-800 border border-amber-300 hover:bg-amber-100';
  }
  cargarProductos();
}

function debounceInventarioSearch() {
  clearTimeout(searchTimeout);
  searchTimeout = setTimeout(() => cargarProductos(), 300);
}

// --- MODAL PRODUCTO (CREAR / EDITAR) ---
function abrirModalProducto(prod = null) {
  const modal = document.getElementById('modal-producto');
  const form = document.getElementById('form-producto');
  form.reset();

  if (prod) {
    document.getElementById('modal-producto-titulo').textContent = 'Editar Perfume';
    document.getElementById('prod-id').value = prod.id;
    document.getElementById('prod-sku').value = prod.sku;
    document.getElementById('prod-nombre').value = prod.nombre;
    document.getElementById('prod-marca').value = prod.marca;
    document.getElementById('prod-categoria').value = prod.categoria;
    document.getElementById('prod-es-consultar').checked = prod.es_consultar;
    document.getElementById('prod-precio-b2c').value = prod.precio_b2c;
    document.getElementById('prod-precio-b2b6').value = prod.precio_b2b_6;
    document.getElementById('prod-precio-b2b12').value = prod.precio_b2b_12;
    document.getElementById('prod-stock').value = prod.stock_actual;
    document.getElementById('prod-stock').disabled = true; // El stock se ajusta con Kardex/Ajuste
    document.getElementById('prod-stock-min').value = prod.stock_minimo;
    document.getElementById('prod-ubicacion').value = prod.ubicacion || '';
  } else {
    document.getElementById('modal-producto-titulo').textContent = 'Nuevo Perfume';
    document.getElementById('prod-id').value = '';
    document.getElementById('prod-stock').disabled = false;
  }

  toggleEsConsultarForm();
  modal.classList.remove('hidden');
}

function editarProducto(id) {
  const prod = catalogoProductos.find(p => p.id === id);
  if (prod) abrirModalProducto(prod);
}

function cerrarModalProducto() {
  document.getElementById('modal-producto').classList.add('hidden');
}

function toggleEsConsultarForm() {
  const esCons = document.getElementById('prod-es-consultar').checked;
  const pContainer = document.getElementById('precios-container');
  if (esCons) {
    pContainer.classList.add('opacity-40', 'pointer-events-none');
  } else {
    pContainer.classList.remove('opacity-40', 'pointer-events-none');
  }
}

async function guardarProducto(e) {
  e.preventDefault();
  const id = document.getElementById('prod-id').value;
  const payload = {
    sku: document.getElementById('prod-sku').value.trim().toUpperCase(),
    nombre: document.getElementById('prod-nombre').value.trim(),
    marca: document.getElementById('prod-marca').value.trim(),
    categoria: document.getElementById('prod-categoria').value,
    es_consultar: document.getElementById('prod-es-consultar').checked,
    precio_b2c: parseFloat(document.getElementById('prod-precio-b2c').value) || 0.0,
    precio_b2b_6: parseFloat(document.getElementById('prod-precio-b2b6').value) || 0.0,
    precio_b2b_12: parseFloat(document.getElementById('prod-precio-b2b12').value) || 0.0,
    stock_actual: parseInt(document.getElementById('prod-stock').value) || 0,
    stock_minimo: parseInt(document.getElementById('prod-stock-min').value) || 5,
    ubicacion: document.getElementById('prod-ubicacion').value.trim() || null
  };

  try {
    const url = id ? `/productos/${id}` : '/productos';
    const method = id ? 'PUT' : 'POST';
    const res = await fetch(url, {
      method: method,
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload)
    });

    if (res.ok) {
      showToast(id ? 'Producto actualizado' : 'Producto creado con éxito');
      cerrarModalProducto();
      cargarProductos();
      cargarCatalogoCompleto();
      cargarDashboard();
    } else {
      const err = await res.json();
      showToast(err.detail || 'Error al guardar producto', 'error');
    }
  } catch (err) {
    showToast('Error de conexión', 'error');
  }
}

// --- FOTO PRODUCTO ---
function abrirModalFotoProducto(id, nombre) {
  document.getElementById('modal-foto-prod-id').value = id;
  document.getElementById('modal-foto-nombre').textContent = nombre;
  document.getElementById('modal-foto-file').value = '';
  document.getElementById('modal-foto-producto').classList.remove('hidden');
}

function cerrarModalFotoProducto() {
  document.getElementById('modal-foto-producto').classList.add('hidden');
}

async function ejecutarSubirFotoProducto() {
  const id = document.getElementById('modal-foto-prod-id').value;
  const fileInput = document.getElementById('modal-foto-file');
  if (!fileInput.files.length) return showToast('Seleccione un archivo de imagen', 'error');

  const formData = new FormData();
  formData.append('file', fileInput.files[0]);

  try {
    const res = await fetch(`/productos/${id}/foto`, { method: 'POST', body: formData });
    if (res.ok) {
      showToast('Foto actualizada correctamente');
      cerrarModalFotoProducto();
      cargarProductos();
    } else {
      const err = await res.json();
      showToast(err.detail || 'Error al subir foto', 'error');
    }
  } catch (e) {
    showToast('Error de conexión', 'error');
  }
}

// --- AJUSTE MANUAL DE STOCK ---
function abrirModalAjusteStock(id, nombre, stockActual) {
  document.getElementById('ajuste-prod-id').value = id;
  document.getElementById('ajuste-prod-nombre').textContent = `${nombre} (Stock Actual: ${stockActual})`;
  document.getElementById('ajuste-nuevo-stock').value = stockActual;
  document.getElementById('ajuste-motivo').value = '';
  document.getElementById('modal-ajuste-stock').classList.remove('hidden');
}

function cerrarModalAjusteStock() {
  document.getElementById('modal-ajuste-stock').classList.add('hidden');
}

async function ejecutarAjusteStock() {
  const id = parseInt(document.getElementById('ajuste-prod-id').value);
  const nuevoStock = parseInt(document.getElementById('ajuste-nuevo-stock').value);
  const motivo = document.getElementById('ajuste-motivo').value.trim();

  if (isNaN(nuevoStock) || nuevoStock < 0) return showToast('Ingrese un stock válido', 'error');
  if (!motivo) return showToast('Indique el motivo del ajuste', 'error');

  try {
    const res = await fetch('/inventario/ajuste', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ producto_id: id, nuevo_stock: nuevoStock, motivo: motivo })
    });

    if (res.ok) {
      showToast('Stock ajustado y registrado en Kardex');
      cerrarModalAjusteStock();
      cargarProductos();
      cargarDashboard();
    } else {
      const err = await res.json();
      showToast(err.detail || 'Error al ajustar stock', 'error');
    }
  } catch (e) {
    showToast('Error de conexión', 'error');
  }
}

// --- IMPORTAR EXCEL ---
function abrirModalImportarExcel() {
  document.getElementById('import-excel-file').value = '';
  document.getElementById('import-resultado').classList.add('hidden');
  document.getElementById('modal-importar-excel').classList.remove('hidden');
}

function cerrarModalImportarExcel() {
  document.getElementById('modal-importar-excel').classList.add('hidden');
}

async function ejecutarImportarExcel() {
  const fileInput = document.getElementById('import-excel-file');
  if (!fileInput.files.length) return showToast('Seleccione un archivo Excel', 'error');

  const formData = new FormData();
  formData.append('file', fileInput.files[0]);

  const resDiv = document.getElementById('import-resultado');
  resDiv.classList.remove('hidden');
  resDiv.innerHTML = '<span class="text-slate-500 font-medium">Procesando y validando filas del catálogo...</span>';

  try {
    const res = await fetch('/productos/importar', { method: 'POST', body: formData });
    const data = await res.json();

    if (res.ok) {
      const r = data.resumen;
      resDiv.innerHTML = `
        <div class="text-emerald-700 font-bold">✓ Proceso finalizado:</div>
        <div>• Creados: <strong class="text-slate-900">${r.creados}</strong></div>
        <div>• Actualizados: <strong class="text-slate-900">${r.actualizados}</strong></div>
        <div>• Errores: <strong class="${r.errores_conteo > 0 ? 'text-red-600' : 'text-slate-700'}">${r.errores_conteo}</strong></div>
        ${r.errores.length > 0 ? `
          <div class="mt-2 max-h-24 overflow-y-auto text-[11px] text-red-600 space-y-0.5">
            ${r.errores.map(e => `<div>Fila ${e.fila} (${e.sku}): ${e.motivo}</div>`).join('')}
          </div>
        ` : ''}
      `;
      showToast(`Importación exitosa: ${r.creados} nuevos, ${r.actualizados} actualizados`);
      cargarProductos();
      cargarCatalogoCompleto();
      cargarDashboard();
    } else {
      resDiv.innerHTML = `<span class="text-red-600 font-semibold">${data.detail || 'Error al procesar el archivo'}</span>`;
    }
  } catch (e) {
    resDiv.innerHTML = `<span class="text-red-600">Error de comunicación con el servidor.</span>`;
  }
}

// --- PACKS & COMBOS ---
async function cargarPacks() {
  try {
    const res = await fetch('/packs');
    if (!res.ok) return;
    listaPacks = await res.json();

    const grid = document.getElementById('packs-grid');
    if (listaPacks.length === 0) {
      grid.innerHTML = `<div class="col-span-full py-8 text-center text-slate-400">No hay combos ni packs creados aún.</div>`;
      return;
    }

    grid.innerHTML = listaPacks.map(pack => `
      <div class="bg-white rounded-xl border border-slate-200 p-5 shadow-sm space-y-3 flex flex-col justify-between">
        <div>
          <div class="flex justify-between items-start">
            <h3 class="text-base font-bold text-slate-900">${pack.nombre}</h3>
            <span class="text-lg font-black text-purple-700">S/ ${pack.precio.toFixed(2)}</span>
          </div>
          <p class="text-xs text-slate-400 mt-1">Componentes (descuenta al vender):</p>
          <ul class="mt-2 space-y-1.5 text-xs text-slate-700">
            ${pack.items.map(it => `
              <li class="flex items-center justify-between bg-slate-50 px-2.5 py-1.5 rounded-lg border border-slate-100">
                <span class="font-medium">${it.producto ? it.producto.nombre : `Prod #${it.producto_id}`}</span>
                <span class="font-bold text-purple-800">x${it.cantidad}</span>
              </li>
            `).join('')}
          </ul>
        </div>
        <div class="pt-2 border-t border-slate-100 flex justify-between items-center text-xs">
          <span class="text-emerald-700 font-semibold flex items-center gap-1"><i data-lucide="check" class="w-3.5 h-3.5"></i> Combo Activo</span>
          <button onclick="desactivarPack(${pack.id})" class="text-red-500 hover:text-red-700">Desactivar</button>
        </div>
      </div>
    `).join('');

    lucide.createIcons();
  } catch (e) {
    console.error('Error cargando packs:', e);
  }
}

function abrirModalPack() {
  document.getElementById('form-pack').reset();
  const container = document.getElementById('pack-items-container');
  container.innerHTML = '';
  agregarLineaPackItem();
  agregarLineaPackItem();
  document.getElementById('modal-pack').classList.remove('hidden');
}

function cerrarModalPack() {
  document.getElementById('modal-pack').classList.add('hidden');
  document.querySelectorAll('.prod-search-dropdown').forEach(d => d.classList.add('hidden'));
}

// --- AUTOCOMPLETADO DE PRODUCTO GENÉRICO ---
// Renderiza un widget de búsqueda-autocompletado en el container dado.
// onSelect(prod) se llama cuando el usuario elige un producto.
function crearBuscadorProducto(container, onSelect, placeholder = 'Buscar perfume por nombre, SKU o marca...') {
  container.innerHTML = `
    <div class="flex gap-1.5 w-full items-start">
      <select class="prod-search-cat text-[11px] px-2 py-1.5 border border-zinc-200 rounded-lg bg-zinc-50 text-zinc-700 w-24 shrink-0 focus:outline-none focus:ring-1 focus:ring-amber-500" title="Filtrar por categoría">
        <option value="">Todas cat.</option>
        <option value="A">Árabe (A)</option>
        <option value="D">Diseñador (D)</option>
        <option value="S">Sets (S)</option>
      </select>
      <div class="relative flex-1">
        <input type="text" class="prod-search-input w-full px-2.5 py-1.5 border border-zinc-200 rounded-lg text-xs bg-white text-zinc-800 placeholder-zinc-400 focus:outline-none focus:ring-1 focus:ring-amber-500" placeholder="${placeholder}" autocomplete="off">
        <input type="hidden" class="prod-hidden-id">
        <div class="prod-selected-label text-[11px] text-emerald-700 font-semibold mt-0.5 hidden"></div>
      </div>
    </div>
  `;

  const catSelect = container.querySelector('.prod-search-cat');
  const input = container.querySelector('.prod-search-input');
  const hiddenId = container.querySelector('.prod-hidden-id');
  const selectedLabel = container.querySelector('.prod-selected-label');

  // El dropdown se anexa a document.body para evitar que contenedores padres
  // con overflow-y: auto o max-height lo recorten o confinen visualmente.
  const dropdown = document.createElement('div');
  dropdown.className = 'prod-search-dropdown fixed z-[99999] bg-white border border-zinc-200 rounded-xl shadow-2xl max-h-64 overflow-y-auto hidden text-xs divide-y divide-zinc-100';
  dropdown.style.backgroundColor = '#ffffff';
  document.body.appendChild(dropdown);

  function posicionarDropdown() {
    if (dropdown.classList.contains('hidden')) return;
    const rect = input.getBoundingClientRect();
    if (rect.width === 0 && rect.height === 0) {
      dropdown.classList.add('hidden');
      return;
    }

    const viewportHeight = window.innerHeight;
    const viewportWidth = window.innerWidth;
    const dropdownEstH = 240;

    const spaceBelow = viewportHeight - rect.bottom;
    const spaceAbove = rect.top;

    if (spaceBelow < dropdownEstH && spaceAbove > spaceBelow) {
      dropdown.style.top = 'auto';
      dropdown.style.bottom = `${viewportHeight - rect.top + 4}px`;
    } else {
      dropdown.style.top = `${rect.bottom + 4}px`;
      dropdown.style.bottom = 'auto';
    }

    // Ancho mínimo igual al del input o al menos 360px para comodidad de lectura
    const minWidth = Math.max(rect.width, 360);
    const maxWidth = Math.min(viewportWidth - 20, 560);
    const finalWidth = Math.min(minWidth, maxWidth);

    let left = rect.left;
    if (left + finalWidth > viewportWidth - 10) {
      left = Math.max(10, viewportWidth - 10 - finalWidth);
    }

    dropdown.style.left = `${left}px`;
    dropdown.style.width = `${finalWidth}px`;
  }

  async function renderResultados() {
    if (!catalogoProductosTodos || catalogoProductosTodos.length === 0) {
      await cargarCatalogoCompleto();
    }

    // Ocultar cualquier otro dropdown abierto
    document.querySelectorAll('.prod-search-dropdown').forEach(d => {
      if (d !== dropdown) d.classList.add('hidden');
    });

    const q = input.value.trim().toLowerCase();
    const catFiltro = catSelect.value;

    const resultados = catalogoProductosTodos.filter(p => {
      const matchCat = !catFiltro || p.categoria === catFiltro;
      if (!matchCat) return false;
      if (!q) return true;
      return p.nombre.toLowerCase().includes(q) ||
             p.sku.toLowerCase().includes(q) ||
             p.marca.toLowerCase().includes(q);
    }).slice(0, 25);

    if (resultados.length === 0) {
      dropdown.innerHTML = '<div class="px-4 py-3 text-zinc-400 text-center italic">No se encontraron productos</div>';
    } else {
      dropdown.innerHTML = resultados.map(p => `
        <div class="prod-option px-3.5 py-2 hover:bg-amber-50 cursor-pointer transition-colors"
             data-id="${p.id}" data-nombre="${p.nombre.replace(/"/g,'&quot;')}" data-sku="${p.sku}"
             data-es_consultar="${p.es_consultar}"
             data-b2c="${p.precio_b2c}" data-b2b6="${p.precio_b2b_6}" data-b2b12="${p.precio_b2b_12}"
             data-stock="${p.stock_actual}">
          <div class="flex items-center justify-between gap-2">
            <span class="font-semibold text-zinc-900 truncate">${p.nombre}</span>
            <span class="shrink-0 text-[10px] px-1.5 py-0.5 rounded font-bold ${
              p.stock_actual > 0 
                ? 'bg-emerald-50 text-emerald-700 border border-emerald-200' 
                : 'bg-red-50 text-red-600 border border-red-200'
            }">
              ${p.stock_actual > 0 ? `Stock: ${p.stock_actual}` : 'Sin stock (0)'}
            </span>
          </div>
          <div class="flex items-center justify-between text-[11px] text-zinc-500 mt-0.5">
            <div class="flex items-center gap-1.5 truncate">
              <span class="font-mono text-[10px] bg-zinc-100 text-zinc-700 px-1 py-0.5 rounded font-semibold">[${p.sku}]</span>
              <span>${p.marca}</span>
              <span class="text-zinc-300">·</span>
              <span class="text-zinc-400">${p.categoria === 'A' ? 'Árabe' : p.categoria === 'D' ? 'Diseñador' : 'Sets/Sprays'}</span>
            </div>
            <span class="shrink-0 font-semibold text-zinc-800">
              ${p.es_consultar ? '<span class="text-amber-600 font-bold">Consultar</span>' : `S/ ${p.precio_b2c.toFixed(2)}`}
            </span>
          </div>
        </div>
      `).join('');
    }

    dropdown.classList.remove('hidden');
    posicionarDropdown();

    dropdown.querySelectorAll('.prod-option').forEach(opt => {
      opt.addEventListener('mousedown', (e) => {
        e.preventDefault();
        const prod = {
          id: parseInt(opt.dataset.id),
          nombre: opt.dataset.nombre,
          sku: opt.dataset.sku,
          es_consultar: opt.dataset.es_consultar === 'true',
          precio_b2c: parseFloat(opt.dataset.b2c),
          precio_b2b_6: parseFloat(opt.dataset.b2b6),
          precio_b2b_12: parseFloat(opt.dataset.b2b12),
          stock_actual: parseInt(opt.dataset.stock)
        };
        hiddenId.value = prod.id;
        input.value = `[${prod.sku}] ${prod.nombre}`;
        selectedLabel.textContent = `Stock actual: ${prod.stock_actual}`;
        selectedLabel.classList.remove('hidden');
        dropdown.classList.add('hidden');
        onSelect(prod);
      });
    });
  }

  input.addEventListener('input', () => {
    hiddenId.value = '';
    selectedLabel.classList.add('hidden');
    renderResultados();
  });

  input.addEventListener('focus', () => {
    if (!hiddenId.value) renderResultados();
  });

  catSelect.addEventListener('change', () => {
    renderResultados();
  });

  input.addEventListener('blur', () => {
    setTimeout(() => dropdown.classList.add('hidden'), 200);
  });

  input.addEventListener('keydown', (e) => {
    if (e.key === 'Escape') dropdown.classList.add('hidden');
  });

  const onScrollOrResize = () => {
    if (!dropdown.classList.contains('hidden')) {
      posicionarDropdown();
    }
  };
  window.addEventListener('scroll', onScrollOrResize, true);
  window.addEventListener('resize', onScrollOrResize);

  const onClickOutside = (e) => {
    if (!input.contains(e.target) && !dropdown.contains(e.target) && !catSelect.contains(e.target)) {
      dropdown.classList.add('hidden');
    }
  };
  document.addEventListener('click', onClickOutside);

  // Limpieza automática cuando la fila o el modal sean removidos del DOM
  const observer = new MutationObserver(() => {
    if (!document.body.contains(input)) {
      dropdown.remove();
      window.removeEventListener('scroll', onScrollOrResize, true);
      window.removeEventListener('resize', onScrollOrResize);
      document.removeEventListener('click', onClickOutside);
      observer.disconnect();
    }
  });
  observer.observe(document.body, { childList: true, subtree: true });

  return { input, hiddenId, selectedLabel, catSelect, dropdown };
}

function agregarLineaPackItem() {
  const container = document.getElementById('pack-items-container');
  const div = document.createElement('div');
  div.className = 'flex gap-2 items-center';
  div.innerHTML = `
    <div class="pack-item-search-container flex-1"></div>
    <input type="hidden" class="pack-item-prod">
    <input type="number" class="pack-item-cant w-16 px-2 py-1.5 border rounded-lg text-xs text-center" value="1" min="1" required title="Cantidad en el combo">
    <button type="button" onclick="this.parentElement.remove()" class="p-1 text-slate-400 hover:text-red-500"><i data-lucide="trash-2" class="w-4 h-4"></i></button>
  `;
  container.appendChild(div);

  const searchContainer = div.querySelector('.pack-item-search-container');
  const hiddenProdId = div.querySelector('.pack-item-prod');
  crearBuscadorProducto(searchContainer, (prod) => {
    hiddenProdId.value = prod.id;
  }, 'Buscar perfume para el pack...');

  lucide.createIcons({ root: div });
}

async function guardarPack(e) {
  e.preventDefault();
  const nombre = document.getElementById('pack-nombre').value.trim();
  const precio = parseFloat(document.getElementById('pack-precio').value);

  const itemRows = document.querySelectorAll('#pack-items-container > div');
  const items = [];
  itemRows.forEach(row => {
    const prodId = parseInt(row.querySelector('.pack-item-prod').value);
    const cant = parseInt(row.querySelector('.pack-item-cant').value);
    if (prodId && cant > 0) items.push({ producto_id: prodId, cantidad: cant });
  });

  if (items.length === 0) return showToast('Agregue al menos un producto al pack', 'error');

  try {
    const res = await fetch('/packs', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ nombre: nombre, precio: precio, items: items })
    });
    if (res.ok) {
      showToast('Pack creado exitosamente');
      cerrarModalPack();
      cargarPacks();
    } else {
      const err = await res.json();
      showToast(err.detail || 'Error al crear pack', 'error');
    }
  } catch (e) {
    showToast('Error de conexión', 'error');
  }
}

async function desactivarPack(id) {
  if (!confirm('¿Desea desactivar este pack?')) return;
  try {
    const res = await fetch(`/packs/${id}`, { method: 'DELETE' });
    if (res.ok) {
      showToast('Pack desactivado');
      cargarPacks();
    }
  } catch (e) {
    showToast('Error al desactivar', 'error');
  }
}

// --- COMPRAS ---
function toggleOcultarAnuladosCompras() {
  ocultarAnuladosCompras = !ocultarAnuladosCompras;
  paginacionEstado.compras = 1;
  const btn = document.getElementById('btn-ocultar-anulados-compras');
  if (btn) {
    if (ocultarAnuladosCompras) {
      btn.className = 'px-3 py-1.5 rounded-lg text-xs font-semibold bg-zinc-900 text-amber-400 border border-amber-500/40 shadow-sm flex items-center gap-1.5 transition';
      btn.innerHTML = '<i data-lucide="eye-off" class="w-3.5 h-3.5"></i> Mostrando solo activas';
    } else {
      btn.className = 'px-3 py-1.5 rounded-lg text-xs font-medium bg-white border border-slate-300 text-slate-700 hover:bg-slate-50 shadow-sm flex items-center gap-1.5 transition';
      btn.innerHTML = '<i data-lucide="eye" class="w-3.5 h-3.5"></i> Ocultar anuladas';
    }
    lucide.createIcons({ root: btn });
  }
  cargarCompras();
}

let comprasFiltradas = [];

function renderTablaCompras() {
  const tbody = document.getElementById('compras-tabla-body');
  if (!tbody) return;
  if (!comprasFiltradas || comprasFiltradas.length === 0) {
    tbody.innerHTML = `<tr><td colspan="7" class="py-8 text-center text-slate-400">No hay órdenes de compra registradas.</td></tr>`;
    renderPaginacion('compras-paginacion', 'compras', 0, 1, ITEMS_POR_PAGINA);
    return;
  }

  const paginaActual = paginacionEstado.compras || 1;
  const totalItems = comprasFiltradas.length;
  const totalPaginas = Math.max(1, Math.ceil(totalItems / ITEMS_POR_PAGINA));
  const pag = Math.min(paginaActual, totalPaginas);
  paginacionEstado.compras = pag;
  const inicio = (pag - 1) * ITEMS_POR_PAGINA;
  const items = comprasFiltradas.slice(inicio, inicio + ITEMS_POR_PAGINA);

  tbody.innerHTML = items.map(c => {
    let estadoBadge = '';
    if (c.estado === 'Recibida') estadoBadge = '<span class="px-2.5 py-0.5 rounded-full text-xs font-bold bg-emerald-100 text-emerald-800">Recibida (En Stock)</span>';
    else if (c.estado === 'Pendiente') estadoBadge = '<span class="px-2.5 py-0.5 rounded-full text-xs font-semibold bg-amber-100 text-amber-800">Pendiente de Ingreso</span>';
    else estadoBadge = '<span class="px-2.5 py-0.5 rounded-full text-xs font-semibold bg-red-100 text-red-800">Anulada</span>';

    const acciones = c.estado === 'Pendiente'
      ? `<button onclick="recibirCompra(${c.id})" class="px-2.5 py-1 bg-emerald-600 hover:bg-emerald-700 text-white rounded text-xs font-semibold transition" title="Suma stock al inventario">Recibir Stock</button>
         <button onclick="anularCompra(${c.id})" class="p-1 text-slate-400 hover:text-red-500 rounded" title="Anular"><i data-lucide="x-circle" class="w-4 h-4"></i></button>
         <button onclick="eliminarCompra(${c.id})" class="p-1 text-slate-400 hover:text-red-600 rounded" title="Eliminar registro"><i data-lucide="trash-2" class="w-4 h-4"></i></button>`
      : c.estado === 'Recibida'
      ? `<button onclick="anularCompra(${c.id})" class="text-xs text-red-600 hover:text-red-800 font-medium" title="Revertirá el stock sumado">Revertir / Anular</button>`
      : `<span class="text-xs text-slate-400">—</span>`;

    return `
      <tr class="hover:bg-slate-50 transition">
        <td class="py-2 px-3 font-mono font-bold text-slate-800 tabular-nums">#${c.id}</td>
        <td class="py-2 px-3 text-xs text-slate-500 tabular-nums font-mono">${c.fecha ? c.fecha.substring(0, 16).replace('T', ' ') : ''}</td>
        <td class="py-2 px-3 font-medium text-slate-900">${c.proveedor}</td>
        <td class="py-2 px-3 text-xs text-slate-600">
          ${c.detalles.map(d => `${d.producto ? d.producto.nombre : 'Prod'} (<strong class="tabular-nums font-mono">${d.cantidad}u</strong> x S/ <span class="tabular-nums font-mono">${d.costo_unitario}</span>)`).join('<br>')}
        </td>
        <td class="py-2 px-3 text-right font-bold text-slate-900 tabular-nums font-mono">S/ ${(c.total_costo || 0).toFixed(2)}</td>
        <td class="py-2 px-3 text-center">${estadoBadge}</td>
        <td class="py-2 px-3 text-center">
          <div class="flex items-center justify-center gap-2">${acciones}</div>
        </td>
      </tr>
    `;
  }).join('');

  renderPaginacion('compras-paginacion', 'compras', totalItems, pag, ITEMS_POR_PAGINA);
  lucide.createIcons();
}

async function cargarCompras() {
  try {
    const res = await fetch('/compras');
    if (!res.ok) return;
    let compras = await res.json();

    if (ocultarAnuladosCompras) {
      compras = compras.filter(c => c.estado !== 'Anulada');
    }
    comprasFiltradas = compras;
    renderTablaCompras();
  } catch (e) {
    console.error('Error cargando compras:', e);
  }
}

async function eliminarCompra(id) {
  if (!confirm(`¿Eliminar definitivamente la Compra #${id}? Solo está permitido para compras en estado Pendiente.`)) return;
  try {
    const res = await fetch(`/compras/${id}`, { method: 'DELETE' });
    if (res.ok) {
      showToast(`Compra #${id} eliminada`);
      cargarCompras();
    } else {
      const err = await res.json();
      showToast(err.detail || 'Error al eliminar compra', 'error');
    }
  } catch (e) {
    showToast('Error de conexión', 'error');
  }
}

function abrirModalCompra() {
  document.getElementById('form-compra').reset();
  const container = document.getElementById('compra-items-container');
  container.innerHTML = '';
  agregarLineaCompra();
  calcularTotalCompra();
  document.getElementById('modal-compra').classList.remove('hidden');
}

function cerrarModalCompra() {
  document.getElementById('modal-compra').classList.add('hidden');
  document.querySelectorAll('.prod-search-dropdown').forEach(d => d.classList.add('hidden'));
}

function agregarLineaCompra() {
  const container = document.getElementById('compra-items-container');
  const div = document.createElement('div');
  div.className = 'flex gap-2 items-center';
  div.innerHTML = `
    <div class="compra-item-search-container flex-1"></div>
    <input type="hidden" class="compra-item-prod">
    <input type="number" class="compra-item-cant w-20 px-2 py-1.5 border rounded-lg text-xs text-center" value="10" min="1" required oninput="calcularTotalCompra()" placeholder="Cant.">
    <input type="number" step="0.1" class="compra-item-costo w-24 px-2 py-1.5 border rounded-lg text-xs text-right" value="80.0" min="0" required oninput="calcularTotalCompra()" placeholder="Costo U.">
    <button type="button" onclick="this.parentElement.remove(); calcularTotalCompra();" class="p-1 text-slate-400 hover:text-red-500"><i data-lucide="trash-2" class="w-4 h-4"></i></button>
  `;
  container.appendChild(div);

  const searchContainer = div.querySelector('.compra-item-search-container');
  const hiddenProdId = div.querySelector('.compra-item-prod');
  crearBuscadorProducto(searchContainer, (prod) => {
    hiddenProdId.value = prod.id;
    calcularTotalCompra();
  }, 'Buscar perfume a comprar...');

  lucide.createIcons({ root: div });
  calcularTotalCompra();
}

function calcularTotalCompra() {
  let total = 0;
  const rows = document.querySelectorAll('#compra-items-container > div');
  rows.forEach(r => {
    const cant = parseFloat(r.querySelector('.compra-item-cant')?.value) || 0;
    const costo = parseFloat(r.querySelector('.compra-item-costo')?.value) || 0;
    total += cant * costo;
  });
  document.getElementById('compra-total-calculado').textContent = `S/ ${total.toFixed(2)}`;
}

async function guardarCompra(e) {
  e.preventDefault();
  const proveedor = document.getElementById('compra-proveedor').value.trim();
  const rows = document.querySelectorAll('#compra-items-container > div');
  const detalles = [];

  rows.forEach(r => {
    const prodId = parseInt(r.querySelector('.compra-item-prod').value);
    const cant = parseInt(r.querySelector('.compra-item-cant').value);
    const costo = parseFloat(r.querySelector('.compra-item-costo').value);
    if (prodId && cant > 0) {
      detalles.push({ producto_id: prodId, cantidad: cant, costo_unitario: costo });
    }
  });

  if (detalles.length === 0) return showToast('Agregue al menos un producto a la compra', 'error');

  try {
    const res = await fetch('/compras', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ proveedor: proveedor, detalles: detalles })
    });

    if (res.ok) {
      showToast('Compra registrada como Pendiente. Puede recibir el stock cuando arribe.');
      cerrarModalCompra();
      cargarCompras();
    } else {
      const err = await res.json();
      showToast(err.detail || 'Error al guardar compra', 'error');
    }
  } catch (e) {
    showToast('Error de conexión', 'error');
  }
}

async function recibirCompra(id) {
  if (!confirm(`¿Confirmar recepción de Compra #${id}? Esto sumará inmediatamente el stock a cada producto.`)) return;
  try {
    const res = await fetch(`/compras/${id}/recibir`, { method: 'PUT' });
    if (res.ok) {
      showToast(`Stock de Compra #${id} ingresado a inventario`);
      cargarCompras();
      cargarProductos();
      cargarDashboard();
    } else {
      const err = await res.json();
      showToast(err.detail || 'Error al recibir compra', 'error');
    }
  } catch (e) {
    showToast('Error de conexión', 'error');
  }
}

async function anularCompra(id) {
  if (!confirm(`¿Desea anular la Compra #${id}? Si ya había sido recibida, se restará el stock ingresado.`)) return;
  try {
    const res = await fetch(`/compras/${id}/anular`, { method: 'PUT' });
    if (res.ok) {
      showToast(`Compra #${id} anulada`);
      cargarCompras();
      cargarProductos();
      cargarDashboard();
    } else {
      const err = await res.json();
      showToast(err.detail || 'Error al anular compra', 'error');
    }
  } catch (e) {
    showToast('Error de conexión', 'error');
  }
}

// --- COTIZADOR ---
let cotizacionesLista = [];
let filtroCotEstado = '';

function toggleOcultarAnuladosCotizaciones() {
  ocultarAnuladosCotizaciones = !ocultarAnuladosCotizaciones;
  paginacionEstado.cotizaciones = 1;
  const btn = document.getElementById('btn-ocultar-anulados-cotizaciones');
  if (btn) {
    if (ocultarAnuladosCotizaciones) {
      btn.className = 'px-3 py-1 rounded-full text-xs font-semibold bg-zinc-900 text-amber-400 border border-amber-500/40 shadow-sm flex items-center gap-1 transition';
      btn.innerHTML = '<i data-lucide="eye-off" class="w-3.5 h-3.5"></i> Ocultando rechazadas';
    } else {
      btn.className = 'px-3 py-1 rounded-full text-xs font-semibold bg-slate-100 text-slate-700 hover:bg-slate-200 shadow-sm flex items-center gap-1 transition';
      btn.innerHTML = '<i data-lucide="eye" class="w-3.5 h-3.5"></i> Ocultar rechazadas';
    }
    lucide.createIcons({ root: btn });
  }
  cargarCotizaciones();
}

let cotizacionesFiltradas = [];

function renderTablaCotizaciones() {
  const tbody = document.getElementById('cotizaciones-tabla-body');
  if (!tbody) return;
  if (!cotizacionesFiltradas || cotizacionesFiltradas.length === 0) {
    tbody.innerHTML = `<tr><td colspan="8" class="py-8 text-center text-slate-400">No hay cotizaciones para mostrar.</td></tr>`;
    renderPaginacion('cotizaciones-paginacion', 'cotizaciones', 0, 1, ITEMS_POR_PAGINA);
    return;
  }

  const paginaActual = paginacionEstado.cotizaciones || 1;
  const totalItems = cotizacionesFiltradas.length;
  const totalPaginas = Math.max(1, Math.ceil(totalItems / ITEMS_POR_PAGINA));
  const pag = Math.min(paginaActual, totalPaginas);
  paginacionEstado.cotizaciones = pag;
  const inicio = (pag - 1) * ITEMS_POR_PAGINA;
  const items = cotizacionesFiltradas.slice(inicio, inicio + ITEMS_POR_PAGINA);

  tbody.innerHTML = items.map(c => {
    let badge = '';
    if (c.estado === 'Pendiente') badge = '<span class="px-2.5 py-0.5 rounded-full text-xs font-semibold bg-indigo-100 text-indigo-800">Pendiente</span>';
    else if (c.estado === 'Aprobada') badge = '<span class="px-2.5 py-0.5 rounded-full text-xs font-bold bg-emerald-100 text-emerald-800">Aprobada</span>';
    else if (c.estado === 'Convertida') badge = '<span class="px-2.5 py-0.5 rounded-full text-xs font-bold bg-purple-100 text-purple-800">Convertida a Pedido</span>';
    else badge = '<span class="px-2.5 py-0.5 rounded-full text-xs font-semibold bg-red-100 text-red-800">Rechazada</span>';

    const itemsDesc = c.detalles.map(d => `${d.descripcion_libre || 'Ítem'} (x${d.cantidad})`).join(', ');

    return `
      <tr class="hover:bg-slate-50 transition">
        <td class="py-2 px-3 font-mono font-bold text-slate-800 tabular-nums">#${c.id}</td>
        <td class="py-2 px-3 text-xs text-slate-500 tabular-nums font-mono">${c.fecha ? c.fecha.substring(0, 16).replace('T', ' ') : ''}</td>
        <td class="py-2 px-3">
          <span class="font-bold text-slate-900">${c.cliente_nombre}</span>
          ${c.cliente_contacto ? `<span class="block text-xs text-slate-400">${c.cliente_contacto}</span>` : ''}
        </td>
        <td class="py-2 px-3"><span class="px-2 py-0.5 rounded text-xs font-bold bg-slate-100 text-slate-700">${c.tipo_cliente}</span></td>
        <td class="py-2 px-3 text-xs text-slate-600 max-w-xs truncate" title="${itemsDesc}">${itemsDesc}</td>
        <td class="py-2 px-3 text-right font-black text-slate-900 tabular-nums font-mono">S/ ${c.total.toFixed(2)}</td>
        <td class="py-2 px-3 text-center">${badge}</td>
        <td class="py-2 px-3 text-center">
          <div class="flex items-center justify-center gap-1.5">
            ${c.estado === 'Pendiente' ? `
              <button onclick="cambiarEstadoCotizacion(${c.id}, 'Aprobada')" class="px-2 py-1 bg-emerald-600 hover:bg-emerald-700 text-white rounded text-xs font-semibold" title="Aprobar propuesta">Aprobar</button>
              <button onclick="cambiarEstadoCotizacion(${c.id}, 'Rechazada')" class="px-2 py-1 bg-slate-200 hover:bg-slate-300 text-slate-700 rounded text-xs font-semibold">Rechazar</button>
              <button onclick="eliminarCotizacion(${c.id})" class="p-1 text-slate-400 hover:text-red-600 rounded" title="Eliminar cotización"><i data-lucide="trash-2" class="w-4 h-4"></i></button>
            ` : ''}
            ${c.estado === 'Aprobada' ? `
              <button onclick="convertirCotizacionAPedido(${c.id})" class="px-2.5 py-1 bg-purple-600 hover:bg-purple-700 text-white rounded text-xs font-bold shadow-sm transition flex items-center gap-1">
                <i data-lucide="arrow-right-circle" class="w-3.5 h-3.5"></i> Convertir
              </button>
            ` : ''}
            <a href="/cotizaciones/${c.id}/pdf" target="_blank" class="px-2 py-1 bg-amber-50 hover:bg-amber-100 text-amber-800 border border-amber-300 rounded text-xs font-semibold flex items-center gap-1 transition" title="Descargar Cotización en PDF">
              <i data-lucide="file-down" class="w-3.5 h-3.5"></i> PDF
            </a>
            <button onclick="verDetalleCotizacion(${c.id})" class="p-1 text-slate-400 hover:text-purple-600" title="Ver detalle completo">
              <i data-lucide="eye" class="w-4 h-4"></i>
            </button>
          </div>
        </td>
      </tr>
    `;
  }).join('');

  renderPaginacion('cotizaciones-paginacion', 'cotizaciones', totalItems, pag, ITEMS_POR_PAGINA);
  lucide.createIcons();
}

async function cargarCotizaciones() {
  try {
    let url = '/cotizaciones?';
    if (filtroCotEstado) url += `estado=${filtroCotEstado}`;
    const res = await fetch(url);
    if (!res.ok) return;
    cotizacionesLista = await res.json();

    let lista = cotizacionesLista;
    if (ocultarAnuladosCotizaciones) {
      lista = lista.filter(c => c.estado !== 'Rechazada');
    }
    cotizacionesFiltradas = lista;
    renderTablaCotizaciones();
  } catch (e) {
    console.error('Error cargando cotizaciones:', e);
  }
}

function filtrarCotizaciones(estado) {
  filtroCotEstado = estado;
  paginacionEstado.cotizaciones = 1;
  document.querySelectorAll('.cot-filtro-btn').forEach(btn => {
    if (btn.getAttribute('data-filtro') === estado) {
      btn.className = 'cot-filtro-btn px-3 py-1 rounded-full text-xs font-semibold bg-zinc-900 text-amber-400 border border-amber-500/40 shadow-sm';
    } else {
      btn.className = 'cot-filtro-btn px-3 py-1 rounded-full text-xs font-semibold bg-slate-100 text-slate-700 hover:bg-slate-200 border border-transparent';
    }
  });
  cargarCotizaciones();
}

function abrirModalCotizacion() {
  document.getElementById('form-cotizacion').reset();
  const container = document.getElementById('cot-items-container');
  container.innerHTML = '';
  agregarLineaCotizacion();
  calcularTotalCotizacion();
  document.getElementById('modal-cotizacion').classList.remove('hidden');
}

function cerrarModalCotizacion() {
  document.getElementById('modal-cotizacion').classList.add('hidden');
  document.querySelectorAll('.prod-search-dropdown').forEach(d => d.classList.add('hidden'));
}

function agregarLineaCotizacion() {
  const container = document.getElementById('cot-items-container');
  const div = document.createElement('div');
  div.className = 'cot-item-row flex flex-wrap sm:flex-nowrap gap-2 items-center bg-slate-50 p-2 rounded-lg border border-slate-200';
  div.innerHTML = `
    <select class="cot-tipo-item text-xs px-2 py-1.5 border rounded bg-white w-24" onchange="cambiarTipoItemCot(this)">
      <option value="producto">Perfume</option>
      <option value="pack">Pack/Combo</option>
    </select>
    <div class="cot-selector-container flex-1">
      <div class="cot-prod-search-wrap w-full"></div>
      <input type="hidden" class="cot-item-select" data-tipo="producto">
    </div>
    <div class="flex items-center gap-1">
      <input type="number" class="cot-item-cant w-16 px-2 py-1.5 border rounded text-xs text-center font-bold" value="1" min="1" required oninput="autoPrecioCotizacion(this)" title="Cantidad">
      <span class="text-xs text-slate-400">u.</span>
    </div>
    <div class="flex items-center gap-1">
      <span class="text-xs text-slate-400">S/</span>
      <input type="number" step="0.1" class="cot-item-precio w-20 px-2 py-1.5 border rounded text-xs text-right font-medium" value="0.0" min="0" required oninput="calcularTotalCotizacion()" title="Precio Unitario">
    </div>
    <div class="w-20 text-right font-bold text-xs text-purple-900 cot-item-subtotal">S/ 0.00</div>
    <button type="button" onclick="this.parentElement.remove(); calcularTotalCotizacion();" class="p-1 text-slate-400 hover:text-red-500"><i data-lucide="trash-2" class="w-4 h-4"></i></button>
  `;
  container.appendChild(div);
  lucide.createIcons({ root: div });

  // Inicializar buscador de producto para esta línea
  const searchWrap = div.querySelector('.cot-prod-search-wrap');
  const hiddenSel = div.querySelector('.cot-item-select');
  crearBuscadorProducto(searchWrap, (prod) => {
    hiddenSel.value = prod.id;
    hiddenSel.dataset.consultar = prod.es_consultar;
    hiddenSel.dataset.b2c = prod.precio_b2c;
    hiddenSel.dataset.b2b6 = prod.precio_b2b_6;
    hiddenSel.dataset.b2b12 = prod.precio_b2b_12;
    autoPrecioCotizacion(hiddenSel);
  });
  autoPrecioCotizacion(hiddenSel);
}

function cambiarTipoItemCot(selectTipo) {
  const row = selectTipo.closest('.cot-item-row');
  const container = row.querySelector('.cot-selector-container');
  const tipo = selectTipo.value;

  if (tipo === 'producto') {
    container.innerHTML = `
      <div class="cot-prod-search-wrap w-full"></div>
      <input type="hidden" class="cot-item-select" data-tipo="producto">
    `;
    const searchWrap = container.querySelector('.cot-prod-search-wrap');
    const hiddenSel = container.querySelector('.cot-item-select');
    crearBuscadorProducto(searchWrap, (prod) => {
      hiddenSel.value = prod.id;
      hiddenSel.dataset.consultar = prod.es_consultar;
      hiddenSel.dataset.b2c = prod.precio_b2c;
      hiddenSel.dataset.b2b6 = prod.precio_b2b_6;
      hiddenSel.dataset.b2b12 = prod.precio_b2b_12;
      autoPrecioCotizacion(hiddenSel);
    });
    autoPrecioCotizacion(hiddenSel);
  } else {
    container.innerHTML = `
      <select class="cot-item-select w-full px-2 py-1.5 border rounded text-xs bg-white" onchange="autoPrecioCotizacion(this)" required>
        <option value="">-- Seleccione Combo/Pack --</option>
        ${listaPacks.map(pk => `<option value="${pk.id}" data-precio="${pk.precio}">[PACK] ${pk.nombre} (S/ ${pk.precio.toFixed(2)})</option>`).join('')}
      </select>
    `;
    autoPrecioCotizacion(container.querySelector('.cot-item-select'));
  }
}

async function autoPrecioCotizacion(elem) {
  const row = elem.closest('.cot-item-row');
  const tipo = row.querySelector('.cot-tipo-item').value;
  const selectElem = row.querySelector('.cot-item-select');
  const id = selectElem.value;
  const cant = parseInt(row.querySelector('.cot-item-cant').value) || 1;
  const precioInput = row.querySelector('.cot-item-precio');

  if (!id) {
    precioInput.value = '0.00';
    calcularTotalCotizacion();
    return;
  }

  if (tipo === 'pack') {
    const pk = listaPacks.find(p => p.id === parseInt(id));
    if (pk) precioInput.value = pk.precio.toFixed(2);
    calcularTotalCotizacion();
  } else {
    // Es producto: leer datos desde hidden input data-* o buscar en catalogoProductosTodos
    let esConsultar = selectElem.dataset.consultar === 'true';
    let b2c = parseFloat(selectElem.dataset.b2c);
    let b2b6 = parseFloat(selectElem.dataset.b2b6);
    let b2b12 = parseFloat(selectElem.dataset.b2b12);

    // Si no tiene data-* (compatibilidad con selects), buscar en catálogo completo
    if (isNaN(b2c)) {
      const prod = catalogoProductosTodos.find(p => p.id === parseInt(id));
      if (prod) {
        esConsultar = prod.es_consultar;
        b2c = prod.precio_b2c;
        b2b6 = prod.precio_b2b_6;
        b2b12 = prod.precio_b2b_12;
      }
    }

    if (esConsultar) {
      precioInput.placeholder = 'Manual';
    } else {
      if (cant < 6) precioInput.value = b2c.toFixed(2);
      else if (cant < 12) precioInput.value = b2b6.toFixed(2);
      else precioInput.value = b2b12.toFixed(2);
    }
    calcularTotalCotizacion();
  }
}

function calcularTotalCotizacion() {
  let subtotal = 0;
  const rows = document.querySelectorAll('.cot-item-row');
  rows.forEach(r => {
    const cant = parseInt(r.querySelector('.cot-item-cant')?.value) || 0;
    const precio = parseFloat(r.querySelector('.cot-item-precio')?.value) || 0;
    const sub = cant * precio;
    subtotal += sub;
    const subElem = r.querySelector('.cot-item-subtotal');
    if (subElem) subElem.textContent = `S/ ${sub.toFixed(2)}`;
  });

  const subtotalElem = document.getElementById('cot-subtotal-calculado');
  if (subtotalElem) subtotalElem.textContent = `S/ ${subtotal.toFixed(2)}`;

  let igv = 0;
  const filaIgv = document.getElementById('cot-fila-igv');
  if (configActual.igv_activo) {
    igv = subtotal * (configActual.igv_porcentaje / 100.0);
    if (filaIgv) filaIgv.classList.remove('hidden');
    const igvEtiqueta = document.getElementById('cot-igv-etiqueta');
    if (igvEtiqueta) igvEtiqueta.textContent = `IGV (${configActual.igv_porcentaje.toFixed(2)}%):`;
    const igvElem = document.getElementById('cot-igv-calculado');
    if (igvElem) igvElem.textContent = `S/ ${igv.toFixed(2)}`;
  } else {
    if (filaIgv) filaIgv.classList.add('hidden');
  }

  const total = subtotal + igv;
  document.getElementById('cot-total-calculado').textContent = `S/ ${total.toFixed(2)}`;
}

async function guardarCotizacion(e) {
  e.preventDefault();
  const cliente = document.getElementById('cot-cliente-nombre').value.trim();
  const contacto = document.getElementById('cot-cliente-contacto').value.trim();
  const tipoCliente = document.getElementById('cot-tipo-cliente').value;

  const rows = document.querySelectorAll('.cot-item-row');
  const detalles = [];

  rows.forEach(r => {
    const tipo = r.querySelector('.cot-tipo-item').value;
    const idVal = parseInt(r.querySelector('.cot-item-select').value);
    const cant = parseInt(r.querySelector('.cot-item-cant').value);
    const precio = parseFloat(r.querySelector('.cot-item-precio').value);

    if (idVal && cant > 0) {
      if (tipo === 'producto') {
        detalles.push({ producto_id: idVal, cantidad: cant, precio_unitario: precio });
      } else {
        detalles.push({ pack_id: idVal, cantidad: cant, precio_unitario: precio });
      }
    }
  });

  if (detalles.length === 0) return showToast('Agregue al menos una línea a la cotización', 'error');

  try {
    const res = await fetch('/cotizaciones', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        cliente_nombre: cliente,
        cliente_contacto: contacto,
        tipo_cliente: tipoCliente,
        detalles: detalles
      })
    });

    if (res.ok) {
      showToast('Cotización registrada exitosamente');
      cerrarModalCotizacion();
      cargarCotizaciones();
      cargarDashboard();
    } else {
      const err = await res.json();
      showToast(err.detail || 'Error al guardar cotización', 'error');
    }
  } catch (e) {
    showToast('Error de conexión', 'error');
  }
}

async function cambiarEstadoCotizacion(id, nuevoEstado) {
  try {
    const res = await fetch(`/cotizaciones/${id}/estado`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ estado: nuevoEstado })
    });
    if (res.ok) {
      showToast(`Cotización #${id} marcada como ${nuevoEstado}`);
      cargarCotizaciones();
      cargarDashboard();
    } else {
      const err = await res.json();
      showToast(err.detail || 'Error al cambiar estado', 'error');
    }
  } catch (e) {
    showToast('Error de conexión', 'error');
  }
}

async function convertirCotizacionAPedido(id) {
  if (!confirm(`¿Convertir la Cotización #${id} en un nuevo Pedido?`)) return;
  try {
    const res = await fetch(`/cotizaciones/${id}/convertir-a-pedido`, { method: 'POST' });
    if (res.ok) {
      const nuevoPedido = await res.json();
      showToast(`¡Cotización convertida con éxito en el Pedido #${nuevoPedido.id}!`);
      cargarCotizaciones();
      cargarPedidos();
      cargarDashboard();
      switchTab('pedidos');
    } else {
      const err = await res.json();
      showToast(err.detail || 'Error al convertir a pedido', 'error');
    }
  } catch (e) {
    showToast('Error de conexión', 'error');
  }
}

function verDetalleCotizacion(id) {
  const cot = cotizacionesLista.find(c => c.id === id);
  if (!cot) return;

  const modal = document.getElementById('modal-detalle-generico');
  document.getElementById('modal-detalle-titulo').textContent = `Cotización #${cot.id} — ${cot.cliente_nombre}`;

  const lineasHtml = cot.detalles.map(d => `
    <div class="flex justify-between items-center py-2 border-b border-slate-100 text-xs">
      <div>
        <span class="font-semibold text-slate-800">${d.descripcion_libre || (d.producto ? d.producto.nombre : 'Ítem')}</span>
        <span class="block text-slate-400">Cant: ${d.cantidad} x S/ ${d.precio_unitario.toFixed(2)}</span>
      </div>
      <span class="font-bold text-slate-900">S/ ${d.subtotal.toFixed(2)}</span>
    </div>
  `).join('');

  const subtotal = cot.subtotal !== undefined && cot.subtotal !== null ? cot.subtotal : cot.detalles.reduce((acc, d) => acc + d.subtotal, 0);
  const igv = cot.igv !== undefined && cot.igv !== null ? cot.igv : (cot.total - subtotal > 0.01 ? cot.total - subtotal : 0);

  document.getElementById('modal-detalle-contenido').innerHTML = `
    <div class="p-3 bg-slate-50 rounded-lg text-xs space-y-1">
      <div><strong>Cliente:</strong> ${cot.cliente_nombre}</div>
      <div><strong>Contacto:</strong> ${cot.cliente_contacto || 'No especificado'}</div>
      <div><strong>Tipo de Cliente:</strong> ${cot.tipo_cliente}</div>
      <div><strong>Estado:</strong> ${cot.estado}</div>
      <div><strong>Fecha:</strong> ${cot.fecha.replace('T', ' ')}</div>
    </div>
    <div class="mt-3 font-semibold text-xs text-slate-700">Líneas cotizadas:</div>
    ${lineasHtml}
    <div class="pt-3 space-y-1 text-xs border-t border-slate-200 mt-2">
      <div class="flex justify-between items-center text-slate-600">
        <span>Subtotal:</span>
        <span class="font-semibold text-slate-800">S/ ${subtotal.toFixed(2)}</span>
      </div>
      ${igv > 0.001 ? `
        <div class="flex justify-between items-center text-slate-600">
          <span>IGV:</span>
          <span class="font-semibold text-slate-800">S/ ${igv.toFixed(2)}</span>
        </div>
      ` : ''}
      <div class="flex justify-between items-center text-sm font-bold text-amber-950 pt-1 border-t border-slate-100">
        <span>Total Cotizado:</span>
        <span class="text-base text-amber-900 font-black">S/ ${cot.total.toFixed(2)}</span>
      </div>
    </div>
    <div class="pt-3 flex justify-end">
      <a href="/cotizaciones/${cot.id}/pdf" target="_blank" class="px-3.5 py-1.5 bg-amber-500 hover:bg-amber-600 text-white rounded-lg text-xs font-bold flex items-center gap-1.5 shadow-sm transition">
        <i data-lucide="file-down" class="w-4 h-4"></i> Descargar PDF
      </a>
    </div>
  `;

  modal.classList.remove('hidden');
  lucide.createIcons({ root: modal });
}

// --- PEDIDOS ---
let pedidosLista = [];
let filtroPedEstado = '';

function toggleOcultarAnuladosPedidos() {
  ocultarAnuladosPedidos = !ocultarAnuladosPedidos;
  paginacionEstado.pedidos = 1;
  const btn = document.getElementById('btn-ocultar-anulados-pedidos');
  if (btn) {
    if (ocultarAnuladosPedidos) {
      btn.className = 'px-3 py-1 rounded-full text-xs font-semibold bg-zinc-900 text-amber-400 border border-amber-500/40 shadow-sm flex items-center gap-1 transition';
      btn.innerHTML = '<i data-lucide="eye-off" class="w-3.5 h-3.5"></i> Ocultando cancelados';
    } else {
      btn.className = 'px-3 py-1 rounded-full text-xs font-semibold bg-slate-100 text-slate-700 hover:bg-slate-200 shadow-sm flex items-center gap-1 transition';
      btn.innerHTML = '<i data-lucide="eye" class="w-3.5 h-3.5"></i> Ocultar cancelados';
    }
    lucide.createIcons({ root: btn });
  }
  cargarPedidos();
}

let pedidosFiltrados = [];

function renderTablaPedidos() {
  const tbody = document.getElementById('pedidos-tabla-body');
  if (!tbody) return;
  if (!pedidosFiltrados || pedidosFiltrados.length === 0) {
    tbody.innerHTML = `<tr><td colspan="8" class="py-8 text-center text-slate-400">No hay pedidos registrados con este criterio.</td></tr>`;
    renderPaginacion('pedidos-paginacion', 'pedidos', 0, 1, ITEMS_POR_PAGINA);
    return;
  }

  const paginaActual = paginacionEstado.pedidos || 1;
  const totalItems = pedidosFiltrados.length;
  const totalPaginas = Math.max(1, Math.ceil(totalItems / ITEMS_POR_PAGINA));
  const pag = Math.min(paginaActual, totalPaginas);
  paginacionEstado.pedidos = pag;
  const inicio = (pag - 1) * ITEMS_POR_PAGINA;
  const items = pedidosFiltrados.slice(inicio, inicio + ITEMS_POR_PAGINA);

  tbody.innerHTML = items.map(p => {
    let badge = '';
    if (p.estado === 'Pendiente') badge = '<span class="px-2.5 py-0.5 rounded-full text-xs font-semibold bg-amber-100 text-amber-800">Pendiente</span>';
    else if (p.estado === 'Confirmado') badge = '<span class="px-2.5 py-0.5 rounded-full text-xs font-bold bg-blue-100 text-blue-800">Confirmado</span>';
    else if (p.estado === 'Enviado') badge = '<span class="px-2.5 py-0.5 rounded-full text-xs font-semibold bg-purple-100 text-purple-800">Enviado</span>';
    else if (p.estado === 'Entregado') badge = '<span class="px-2.5 py-0.5 rounded-full text-xs font-bold bg-emerald-100 text-emerald-800">Entregado</span>';
    else badge = '<span class="px-2.5 py-0.5 rounded-full text-xs font-semibold bg-red-100 text-red-800">Cancelado</span>';

    const pagoBadge = p.pago_completo
      ? `<span class="px-2 py-0.5 rounded text-[10px] font-bold bg-emerald-50 text-emerald-700 border border-emerald-200">Pagado (${p.metodo_pago})</span>`
      : `<span class="px-2 py-0.5 rounded text-[10px] font-medium bg-slate-100 text-slate-600">Por cobrar (${p.metodo_pago})</span>`;

    const esIncompleto = Boolean(
      p.cotizacion_origen_id && (
        !p.metodo_pago || p.metodo_pago === 'Por definir' ||
        !p.canal || p.canal === 'Por definir'
      )
    );

    return `
      <tr class="hover:bg-slate-50 transition">
        <td class="py-2 px-3 font-mono font-bold text-slate-800 tabular-nums">
          <div class="flex items-center gap-1.5">
            <span>#${p.id}</span>
            ${esIncompleto ? `
              <span class="inline-flex items-center text-amber-500 cursor-help" title="Faltan datos de envío/pago -- complétalos antes de confirmar">
                <i data-lucide="alert-triangle" class="w-3.5 h-3.5 text-amber-500"></i>
              </span>
            ` : ''}
          </div>
          ${p.cotizacion_origen_id ? `
            <div class="flex items-center gap-1 mt-0.5">
              <span class="text-[10px] text-purple-600 font-sans font-normal">Cot #${p.cotizacion_origen_id}</span>
              ${esIncompleto ? `
                <span class="inline-flex items-center gap-0.5 px-1.5 py-0.2 rounded text-[9px] font-semibold bg-amber-100 text-amber-800 border border-amber-300 cursor-help" title="Faltan datos de envío/pago -- complétalos antes de confirmar">
                  <i data-lucide="alert-circle" class="w-2.5 h-2.5 text-amber-600"></i> Incompleto
                </span>
              ` : ''}
            </div>
          ` : ''}
        </td>
        <td class="py-2 px-3 text-xs text-slate-500 tabular-nums font-mono">${p.fecha ? p.fecha.substring(0, 16).replace('T', ' ') : ''}</td>
        <td class="py-2 px-3">
          <span class="font-bold text-slate-900">${p.cliente_nombre}</span>
          <span class="block text-xs text-slate-400">${p.cliente_contacto || ''}</span>
          ${p.direccion_envio ? `<span class="block text-[11px] text-slate-500 truncate max-w-[200px]" title="${p.direccion_envio}"><i data-lucide="map-pin" class="w-3 h-3 inline text-slate-400"></i> ${p.direccion_envio}</span>` : ''}
        </td>
        <td class="py-2 px-3 text-xs font-medium text-slate-700">${p.canal}</td>
        <td class="py-2 px-3">${pagoBadge}</td>
        <td class="py-2 px-3 text-right font-black text-slate-900 tabular-nums font-mono">S/ ${p.total.toFixed(2)}</td>
        <td class="py-2 px-3 text-center">${badge}</td>
        <td class="py-2 px-3 text-center">
          <div class="flex items-center justify-center gap-1.5">
            ${p.estado === 'Pendiente' ? `
              <button onclick="editarPedido(${p.id})" class="p-1 text-slate-500 hover:text-amber-600 rounded transition" title="Editar pedido">
                <i data-lucide="pencil" class="w-4 h-4"></i>
              </button>
              <button onclick="cambiarEstadoPedido(${p.id}, 'Confirmado')" class="px-2.5 py-1 bg-blue-600 hover:bg-blue-700 text-white rounded text-xs font-bold shadow-sm transition" title="Valida stock y lo descuenta">
                Confirmar
              </button>
              <button onclick="cambiarEstadoPedido(${p.id}, 'Cancelado')" class="p-1 text-slate-400 hover:text-red-500" title="Cancelar">
                <i data-lucide="x-circle" class="w-4 h-4"></i>
              </button>
              <button onclick="eliminarPedido(${p.id})" class="p-1 text-slate-400 hover:text-red-600 rounded" title="Eliminar pedido"><i data-lucide="trash-2" class="w-4 h-4"></i></button>
            ` : ''}
            ${p.estado === 'Confirmado' ? `
              <button onclick="cambiarEstadoPedido(${p.id}, 'Enviado')" class="px-2 py-1 bg-purple-600 hover:bg-purple-700 text-white rounded text-xs font-semibold">
                Marcar Envío
              </button>
              <button onclick="cambiarEstadoPedido(${p.id}, 'Cancelado')" class="text-xs text-red-500 hover:text-red-700 font-medium" title="Revertirá el stock restado">
                Cancelar
              </button>
            ` : ''}
            ${p.estado === 'Enviado' ? `
              <button onclick="cambiarEstadoPedido(${p.id}, 'Entregado')" class="px-2 py-1 bg-emerald-600 hover:bg-emerald-700 text-white rounded text-xs font-bold">
                Entregado
              </button>
            ` : ''}
            ${['Confirmado', 'Enviado', 'Entregado'].includes(p.estado) ? `
              <a href="/pedidos/${p.id}/guia" target="_blank" class="px-2 py-1 bg-amber-50 hover:bg-amber-100 text-amber-800 border border-amber-300 rounded text-xs font-semibold flex items-center gap-1 transition" title="Descargar Guía de Despacho">
                <i data-lucide="file-text" class="w-3.5 h-3.5"></i> Guía
              </a>
            ` : ''}
            <button onclick="verDetallePedido(${p.id})" class="p-1 text-slate-400 hover:text-purple-600" title="Ver detalle">
              <i data-lucide="eye" class="w-4 h-4"></i>
            </button>
          </div>
        </td>
      </tr>
    `;
  }).join('');

  renderPaginacion('pedidos-paginacion', 'pedidos', totalItems, pag, ITEMS_POR_PAGINA);
  lucide.createIcons();
}

async function cargarPedidos() {
  try {
    let url = '/pedidos?';
    if (filtroPedEstado) url += `estado=${filtroPedEstado}`;
    const res = await fetch(url);
    if (!res.ok) return;
    pedidosLista = await res.json();

    let lista = pedidosLista;
    if (ocultarAnuladosPedidos) {
      lista = lista.filter(p => p.estado !== 'Cancelado');
    }
    pedidosFiltrados = lista;
    renderTablaPedidos();
  } catch (e) {
    console.error('Error cargando pedidos:', e);
  }
}

function filtrarPedidos(estado) {
  filtroPedEstado = estado;
  paginacionEstado.pedidos = 1;
  document.querySelectorAll('.ped-filtro-btn').forEach(btn => {
    if (btn.getAttribute('data-filtro') === estado) {
      btn.className = 'ped-filtro-btn px-3 py-1 rounded-full text-xs font-semibold bg-zinc-900 text-amber-400 border border-amber-500/40 shadow-sm';
    } else {
      btn.className = 'ped-filtro-btn px-3 py-1 rounded-full text-xs font-semibold bg-slate-100 text-slate-700 hover:bg-slate-200 border border-transparent';
    }
  });
  cargarPedidos();
}

async function cambiarEstadoPedido(id, nuevoEstado) {
  if (nuevoEstado === 'Confirmado') {
    if (!confirm(`¿Confirmar Pedido #${id}? El sistema verificará y descontará el stock de cada producto y pack.`)) return;
  }
  if (nuevoEstado === 'Cancelado') {
    if (!confirm(`¿Cancelar Pedido #${id}? Si ya había descontado stock, las unidades volverán automáticamente al inventario.`)) return;
  }

  try {
    const res = await fetch(`/pedidos/${id}/estado`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ estado: nuevoEstado })
    });

    if (res.ok) {
      showToast(`Pedido #${id} actualizado a estado '${nuevoEstado}'`);
      cargarPedidos();
      cargarProductos();
      cargarDashboard();
    } else {
      const err = await res.json();
      // Mostrar mensaje detallado de falta de stock si ocurrió
      alert(err.detail || 'Error al cambiar estado del pedido');
    }
  } catch (e) {
    showToast('Error de conexión', 'error');
  }
}

function verDetallePedido(id) {
  const p = pedidosLista.find(item => item.id === id);
  if (!p) return;

  const modal = document.getElementById('modal-detalle-generico');
  document.getElementById('modal-detalle-titulo').textContent = `Pedido #${p.id} — ${p.cliente_nombre}`;

  const lineasHtml = p.detalles.map(d => `
    <div class="flex justify-between items-center py-2 border-b border-slate-100 text-xs">
      <div>
        <span class="font-semibold text-slate-800">${d.descripcion_libre || (d.producto ? d.producto.nombre : 'Ítem')}</span>
        <span class="block text-slate-400">Cant: ${d.cantidad} x S/ ${d.precio_unitario.toFixed(2)}</span>
      </div>
      <span class="font-bold text-slate-900">S/ ${d.subtotal.toFixed(2)}</span>
    </div>
  `).join('');

  const subtotal = p.subtotal !== undefined && p.subtotal !== null ? p.subtotal : p.detalles.reduce((acc, d) => acc + d.subtotal, 0);
  const igv = p.igv !== undefined && p.igv !== null ? p.igv : (p.total - subtotal > 0.01 ? p.total - subtotal : 0);

  document.getElementById('modal-detalle-contenido').innerHTML = `
    <div class="p-3 bg-slate-50 rounded-lg text-xs space-y-1">
      <div><strong>Cliente:</strong> ${p.cliente_nombre}</div>
      <div><strong>Contacto:</strong> ${p.cliente_contacto || 'No especificado'}</div>
      <div><strong>Canal de Envío:</strong> ${p.canal}</div>
      <div><strong>Dirección de Envío:</strong> ${p.direccion_envio ? `<span class="text-slate-800 font-semibold">${p.direccion_envio}</span>` : '<span class="text-slate-400 italic">No registrada</span>'}</div>
      <div><strong>Método de Pago:</strong> ${p.metodo_pago} (${p.pago_completo ? 'Completado' : 'Pendiente de cobro'})</div>
      <div><strong>Estado:</strong> ${p.estado}</div>
      <div><strong>Fecha:</strong> ${p.fecha.replace('T', ' ')}</div>
    </div>
    <div class="mt-3 font-semibold text-xs text-slate-700">Artículos del Pedido:</div>
    ${lineasHtml}
    <div class="pt-3 space-y-1 text-xs border-t border-slate-200 mt-2">
      <div class="flex justify-between items-center text-slate-600">
        <span>Subtotal:</span>
        <span class="font-semibold text-slate-800">S/ ${subtotal.toFixed(2)}</span>
      </div>
      ${igv > 0.001 ? `
        <div class="flex justify-between items-center text-slate-600">
          <span>IGV:</span>
          <span class="font-semibold text-slate-800">S/ ${igv.toFixed(2)}</span>
        </div>
      ` : ''}
      <div class="flex justify-between items-center text-sm font-bold text-slate-900 pt-1 border-t border-slate-100">
        <span>Total a Cobrar:</span>
        <span class="text-base text-purple-900 font-black">S/ ${p.total.toFixed(2)}</span>
      </div>
    </div>
    ${['Confirmado', 'Enviado', 'Entregado'].includes(p.estado) ? `
      <div class="pt-3 flex justify-end">
        <a href="/pedidos/${p.id}/guia" target="_blank" class="px-3.5 py-1.5 bg-amber-500 hover:bg-amber-600 text-white rounded-lg text-xs font-bold flex items-center gap-1.5 shadow-sm transition">
          <i data-lucide="file-text" class="w-4 h-4"></i> Descargar Guía de Despacho
        </a>
      </div>
    ` : ''}
  `;

  modal.classList.remove('hidden');
  lucide.createIcons({ root: modal });
}

function descargarGuiaGeneralDia() {
  const fechaInput = document.getElementById('guia-general-fecha');
  const fecha = fechaInput ? fechaInput.value : '';
  const url = fecha ? `/pedidos/guia-general?fecha=${fecha}` : '/pedidos/guia-general';
  window.open(url, '_blank');
}

function actualizarRecomendacionDireccion() {
  const canal = document.getElementById('ped-canal')?.value;
  const input = document.getElementById('ped-direccion-envio');
  const hint = document.getElementById('ped-dir-hint');
  const esEnvio = ['Shalom', 'Marvisur', 'Delivery'].includes(canal);
  if (hint) {
    if (esEnvio) hint.classList.remove('hidden');
    else hint.classList.add('hidden');
  }
  if (input) {
    if (esEnvio) {
      input.classList.add('border-amber-400', 'bg-amber-50/20');
      input.placeholder = canal === 'Delivery'
        ? 'Ej. Jr. Las Flores 456, Dpto 302, San Isidro (Referencia de entrega)'
        : `Ej. Agencia ${canal} - Sede Chiclayo, Av. Central 123 (Nombre y DNI de quien recoge)`;
    } else {
      input.classList.remove('border-amber-400', 'bg-amber-50/20');
      input.placeholder = 'Ej. Jr. Las Flores 456, San Isidro / Agencia Shalom Chiclayo';
    }
  }
}

// --- NUEVO PEDIDO MANUAL O EDITAR ---
function abrirModalPedidoManual() {
  document.getElementById('form-pedido').reset();
  const idInput = document.getElementById('ped-id-editar');
  if (idInput) idInput.value = '';
  const dirInput = document.getElementById('ped-direccion-envio');
  if (dirInput) dirInput.value = '';
  actualizarRecomendacionDireccion();
  const titulo = document.getElementById('modal-pedido-titulo');
  if (titulo) titulo.textContent = 'Registrar Nuevo Pedido Directo';
  const submitBtn = document.getElementById('ped-submit-btn');
  if (submitBtn) submitBtn.textContent = 'Crear Pedido (Pendiente)';

  const container = document.getElementById('ped-items-container');
  container.innerHTML = '';
  agregarLineaPedido();
  calcularTotalPedido();
  document.getElementById('modal-pedido').classList.remove('hidden');
  lucide.createIcons();
}

function editarPedido(id) {
  const p = pedidosLista.find(item => item.id === id);
  if (!p) return;

  if (p.estado !== 'Pendiente') {
    return showToast('Solo se pueden editar pedidos en estado Pendiente', 'warning');
  }

  document.getElementById('form-pedido').reset();
  const idInput = document.getElementById('ped-id-editar');
  if (idInput) idInput.value = p.id;
  const titulo = document.getElementById('modal-pedido-titulo');
  if (titulo) titulo.textContent = `Editar Pedido #${p.id} (Pendiente)`;
  const submitBtn = document.getElementById('ped-submit-btn');
  if (submitBtn) submitBtn.textContent = 'Guardar Cambios';

  document.getElementById('ped-cliente-nombre').value = p.cliente_nombre || '';
  document.getElementById('ped-cliente-contacto').value = p.cliente_contacto || '';

  const dirInput = document.getElementById('ped-direccion-envio');
  if (dirInput) dirInput.value = p.direccion_envio || '';

  const canalSel = document.getElementById('ped-canal');
  if (canalSel) canalSel.value = p.canal || 'Por definir';

  actualizarRecomendacionDireccion();

  const metodoSel = document.getElementById('ped-metodo-pago');
  if (metodoSel) metodoSel.value = p.metodo_pago || 'Por definir';

  const pagoChk = document.getElementById('ped-pago-completo');
  if (pagoChk) pagoChk.checked = !!p.pago_completo;

  const container = document.getElementById('ped-items-container');
  container.innerHTML = '';

  if (p.detalles && p.detalles.length > 0) {
    p.detalles.forEach(d => {
      agregarLineaPedidoConDatos(d);
    });
  } else {
    agregarLineaPedido();
  }

  calcularTotalPedido();
  document.getElementById('modal-pedido').classList.remove('hidden');
  lucide.createIcons();
}

function agregarLineaPedidoConDatos(d) {
  const container = document.getElementById('ped-items-container');
  const div = document.createElement('div');
  div.className = 'ped-item-row flex flex-wrap sm:flex-nowrap gap-2 items-center bg-slate-50 p-2 rounded-lg border border-slate-200';

  const isPack = Boolean(d.pack_id);
  const tipo = isPack ? 'pack' : 'producto';

  div.innerHTML = `
    <select class="ped-tipo-item text-xs px-2 py-1.5 border rounded bg-white w-24" onchange="cambiarTipoItemPed(this)">
      <option value="producto" ${!isPack ? 'selected' : ''}>Perfume</option>
      <option value="pack" ${isPack ? 'selected' : ''}>Pack/Combo</option>
    </select>
    <div class="ped-selector-container flex-1">
      ${isPack ? `
        <select class="ped-item-select w-full px-2 py-1.5 border rounded text-xs bg-white" onchange="autoPrecioPedido(this)" required>
          <option value="">-- Seleccione Combo/Pack --</option>
          ${listaPacks.map(pk => `<option value="${pk.id}" data-precio="${pk.precio}" ${pk.id === d.pack_id ? 'selected' : ''}>[PACK] ${pk.nombre} (S/ ${pk.precio.toFixed(2)})</option>`).join('')}
        </select>
      ` : `
        <div class="ped-prod-search-wrap w-full"></div>
        <input type="hidden" class="ped-item-select" data-tipo="producto">
      `}
    </div>
    <div class="flex items-center gap-1">
      <input type="number" class="ped-item-cant w-16 px-2 py-1.5 border rounded text-xs text-center font-bold" value="${d.cantidad || 1}" min="1" required oninput="autoPrecioPedido(this)" title="Cantidad">
      <span class="text-xs text-slate-400">u.</span>
    </div>
    <div class="flex items-center gap-1">
      <span class="text-xs text-slate-400">S/</span>
      <input type="number" step="0.1" class="ped-item-precio w-20 px-2 py-1.5 border rounded text-xs text-right font-medium" value="${(d.precio_unitario != null ? d.precio_unitario : 0).toFixed(2)}" min="0" required oninput="calcularTotalPedido()" title="Precio Unitario">
    </div>
    <div class="w-20 text-right font-bold text-xs text-purple-900 ped-item-subtotal">S/ ${(d.subtotal != null ? d.subtotal : (d.cantidad || 1) * (d.precio_unitario || 0)).toFixed(2)}</div>
    <button type="button" onclick="this.parentElement.remove(); calcularTotalPedido();" class="p-1 text-slate-400 hover:text-red-500"><i data-lucide="trash-2" class="w-4 h-4"></i></button>
  `;
  container.appendChild(div);
  lucide.createIcons({ root: div });

  if (!isPack) {
    const searchWrap = div.querySelector('.ped-prod-search-wrap');
    const hiddenSel = div.querySelector('.ped-item-select');
    crearBuscadorProducto(searchWrap, (prod) => {
      hiddenSel.value = prod.id;
      hiddenSel.dataset.consultar = prod.es_consultar;
      hiddenSel.dataset.b2c = prod.precio_b2c;
      hiddenSel.dataset.b2b6 = prod.precio_b2b_6;
      hiddenSel.dataset.b2b12 = prod.precio_b2b_12;
      autoPrecioPedido(hiddenSel);
    });

    if (d.producto_id) {
      hiddenSel.value = d.producto_id;
      const prodObj = catalogoProductosTodos.find(p => p.id === d.producto_id) || d.producto;
      if (prodObj) {
        hiddenSel.dataset.consultar = prodObj.es_consultar;
        hiddenSel.dataset.b2c = prodObj.precio_b2c;
        hiddenSel.dataset.b2b6 = prodObj.precio_b2b_6;
        hiddenSel.dataset.b2b12 = prodObj.precio_b2b_12;
        const input = searchWrap.querySelector('.prod-search-input');
        if (input) input.value = `[${prodObj.sku}] ${prodObj.nombre}`;
        const lbl = searchWrap.querySelector('.prod-selected-label');
        if (lbl) {
          lbl.textContent = `Stock actual: ${prodObj.stock_actual ?? ''}`;
          lbl.classList.remove('hidden');
        }
      }
    } else if (d.descripcion_libre) {
      div.dataset.descripcionLibre = d.descripcion_libre;
      const input = searchWrap.querySelector('.prod-search-input');
      if (input) input.value = d.descripcion_libre;
    }
  }
}

function cerrarModalPedidoManual() {
  document.getElementById('modal-pedido').classList.add('hidden');
  document.querySelectorAll('.prod-search-dropdown').forEach(d => d.classList.add('hidden'));
}

function agregarLineaPedido() {
  const container = document.getElementById('ped-items-container');
  const div = document.createElement('div');
  div.className = 'ped-item-row flex flex-wrap sm:flex-nowrap gap-2 items-center bg-slate-50 p-2 rounded-lg border border-slate-200';
  div.innerHTML = `
    <select class="ped-tipo-item text-xs px-2 py-1.5 border rounded bg-white w-24" onchange="cambiarTipoItemPed(this)">
      <option value="producto">Perfume</option>
      <option value="pack">Pack/Combo</option>
    </select>
    <div class="ped-selector-container flex-1">
      <div class="ped-prod-search-wrap w-full"></div>
      <input type="hidden" class="ped-item-select" data-tipo="producto">
    </div>
    <div class="flex items-center gap-1">
      <input type="number" class="ped-item-cant w-16 px-2 py-1.5 border rounded text-xs text-center font-bold" value="1" min="1" required oninput="autoPrecioPedido(this)" title="Cantidad">
      <span class="text-xs text-slate-400">u.</span>
    </div>
    <div class="flex items-center gap-1">
      <span class="text-xs text-slate-400">S/</span>
      <input type="number" step="0.1" class="ped-item-precio w-20 px-2 py-1.5 border rounded text-xs text-right font-medium" value="0.0" min="0" required oninput="calcularTotalPedido()" title="Precio Unitario">
    </div>
    <div class="w-20 text-right font-bold text-xs text-purple-900 ped-item-subtotal">S/ 0.00</div>
    <button type="button" onclick="this.parentElement.remove(); calcularTotalPedido();" class="p-1 text-slate-400 hover:text-red-500"><i data-lucide="trash-2" class="w-4 h-4"></i></button>
  `;
  container.appendChild(div);
  lucide.createIcons({ root: div });

  const searchWrap = div.querySelector('.ped-prod-search-wrap');
  const hiddenSel = div.querySelector('.ped-item-select');
  crearBuscadorProducto(searchWrap, (prod) => {
    hiddenSel.value = prod.id;
    hiddenSel.dataset.consultar = prod.es_consultar;
    hiddenSel.dataset.b2c = prod.precio_b2c;
    hiddenSel.dataset.b2b6 = prod.precio_b2b_6;
    hiddenSel.dataset.b2b12 = prod.precio_b2b_12;
    autoPrecioPedido(hiddenSel);
  });
  autoPrecioPedido(hiddenSel);
}

function cambiarTipoItemPed(selectTipo) {
  const row = selectTipo.closest('.ped-item-row');
  const container = row.querySelector('.ped-selector-container');
  const tipo = selectTipo.value;

  if (tipo === 'producto') {
    container.innerHTML = `
      <div class="ped-prod-search-wrap w-full"></div>
      <input type="hidden" class="ped-item-select" data-tipo="producto">
    `;
    const searchWrap = container.querySelector('.ped-prod-search-wrap');
    const hiddenSel = container.querySelector('.ped-item-select');
    crearBuscadorProducto(searchWrap, (prod) => {
      hiddenSel.value = prod.id;
      hiddenSel.dataset.consultar = prod.es_consultar;
      hiddenSel.dataset.b2c = prod.precio_b2c;
      hiddenSel.dataset.b2b6 = prod.precio_b2b_6;
      hiddenSel.dataset.b2b12 = prod.precio_b2b_12;
      autoPrecioPedido(hiddenSel);
    });
    autoPrecioPedido(hiddenSel);
  } else {
    container.innerHTML = `
      <select class="ped-item-select w-full px-2 py-1.5 border rounded text-xs bg-white" onchange="autoPrecioPedido(this)" required>
        <option value="">-- Seleccione Combo/Pack --</option>
        ${listaPacks.map(pk => `<option value="${pk.id}" data-precio="${pk.precio}">[PACK] ${pk.nombre} (S/ ${pk.precio.toFixed(2)})</option>`).join('')}
      </select>
    `;
    autoPrecioPedido(container.querySelector('.ped-item-select'));
  }
}

async function autoPrecioPedido(elem) {
  const row = elem.closest('.ped-item-row');
  const tipo = row.querySelector('.ped-tipo-item').value;
  const selectElem = row.querySelector('.ped-item-select');
  const id = selectElem.value;
  const cant = parseInt(row.querySelector('.ped-item-cant').value) || 1;
  const precioInput = row.querySelector('.ped-item-precio');

  if (!id) {
    precioInput.value = '0.00';
    calcularTotalPedido();
    return;
  }

  if (tipo === 'pack') {
    const pk = listaPacks.find(p => p.id === parseInt(id));
    if (pk) precioInput.value = pk.precio.toFixed(2);
    calcularTotalPedido();
  } else {
    let esConsultar = selectElem.dataset.consultar === 'true';
    let b2c = parseFloat(selectElem.dataset.b2c);
    let b2b6 = parseFloat(selectElem.dataset.b2b6);
    let b2b12 = parseFloat(selectElem.dataset.b2b12);

    if (isNaN(b2c)) {
      const prod = catalogoProductosTodos.find(p => p.id === parseInt(id));
      if (prod) {
        esConsultar = prod.es_consultar;
        b2c = prod.precio_b2c;
        b2b6 = prod.precio_b2b_6;
        b2b12 = prod.precio_b2b_12;
      }
    }

    if (esConsultar) {
      precioInput.placeholder = 'Manual';
    } else {
      if (cant < 6) precioInput.value = b2c.toFixed(2);
      else if (cant < 12) precioInput.value = b2b6.toFixed(2);
      else precioInput.value = b2b12.toFixed(2);
    }
    calcularTotalPedido();
  }
}

function calcularTotalPedido() {
  let subtotal = 0;
  const rows = document.querySelectorAll('.ped-item-row');
  rows.forEach(r => {
    const cant = parseInt(r.querySelector('.ped-item-cant')?.value) || 0;
    const precio = parseFloat(r.querySelector('.ped-item-precio')?.value) || 0;
    const sub = cant * precio;
    subtotal += sub;
    const subElem = r.querySelector('.ped-item-subtotal');
    if (subElem) subElem.textContent = `S/ ${sub.toFixed(2)}`;
  });

  const subtotalElem = document.getElementById('ped-subtotal-calculado');
  if (subtotalElem) subtotalElem.textContent = `S/ ${subtotal.toFixed(2)}`;

  let igv = 0;
  const filaIgv = document.getElementById('ped-fila-igv');
  if (configActual.igv_activo) {
    igv = subtotal * (configActual.igv_porcentaje / 100.0);
    if (filaIgv) filaIgv.classList.remove('hidden');
    const igvEtiqueta = document.getElementById('ped-igv-etiqueta');
    if (igvEtiqueta) igvEtiqueta.textContent = `IGV (${configActual.igv_porcentaje.toFixed(2)}%):`;
    const igvElem = document.getElementById('ped-igv-calculado');
    if (igvElem) igvElem.textContent = `S/ ${igv.toFixed(2)}`;
  } else {
    if (filaIgv) filaIgv.classList.add('hidden');
  }

  const total = subtotal + igv;
  document.getElementById('ped-total-calculado').textContent = `S/ ${total.toFixed(2)}`;
}

async function guardarPedidoDirecto(e) {
  e.preventDefault();
  const idEditar = document.getElementById('ped-id-editar')?.value;
  const cliente = document.getElementById('ped-cliente-nombre').value.trim();
  const contacto = document.getElementById('ped-cliente-contacto').value.trim();
  const canal = document.getElementById('ped-canal').value;
  const direccionEnvio = document.getElementById('ped-direccion-envio')?.value.trim() || null;
  const metodoPago = document.getElementById('ped-metodo-pago').value;
  const pagoCompleto = document.getElementById('ped-pago-completo').checked;

  const rows = document.querySelectorAll('.ped-item-row');
  const detalles = [];

  rows.forEach(r => {
    const tipo = r.querySelector('.ped-tipo-item').value;
    const selectElem = r.querySelector('.ped-item-select');
    const idVal = parseInt(selectElem?.value);
    const cant = parseInt(r.querySelector('.ped-item-cant').value);
    const precio = parseFloat(r.querySelector('.ped-item-precio').value);

    if (idVal && cant > 0) {
      if (tipo === 'producto') {
        detalles.push({ producto_id: idVal, cantidad: cant, precio_unitario: precio });
      } else {
        detalles.push({ pack_id: idVal, cantidad: cant, precio_unitario: precio });
      }
    } else if (r.dataset.descripcionLibre && cant > 0) {
      detalles.push({ descripcion_libre: r.dataset.descripcionLibre, cantidad: cant, precio_unitario: precio });
    }
  });

  if (detalles.length === 0) return showToast('Agregue al menos un producto al pedido', 'error');

  try {
    const url = idEditar ? `/pedidos/${idEditar}` : '/pedidos';
    const method = idEditar ? 'PUT' : 'POST';
    const res = await fetch(url, {
      method: method,
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        cliente_nombre: cliente,
        cliente_contacto: contacto,
        canal: canal,
        direccion_envio: direccionEnvio,
        metodo_pago: metodoPago,
        pago_completo: pagoCompleto,
        detalles: detalles
      })
    });

    if (res.ok) {
      showToast(idEditar ? 'Pedido actualizado exitosamente.' : 'Pedido registrado en estado Pendiente.');
      cerrarModalPedidoManual();
      cargarPedidos();
      cargarDashboard();
    } else {
      const err = await res.json();
      showToast(err.detail || 'Error al guardar pedido', 'error');
    }
  } catch (e) {
    showToast('Error de conexión', 'error');
  }
}

// --- KARDEX ---
let movimientosLista = [];

function renderTablaKardex() {
  const tbody = document.getElementById('kardex-tabla-body');
  if (!tbody) return;
  if (!movimientosLista || movimientosLista.length === 0) {
    tbody.innerHTML = `<tr><td colspan="6" class="py-8 text-center text-slate-400">No hay movimientos registrados.</td></tr>`;
    renderPaginacion('kardex-paginacion', 'kardex', 0, 1, ITEMS_POR_PAGINA);
    return;
  }

  const paginaActual = paginacionEstado.kardex || 1;
  const totalItems = movimientosLista.length;
  const totalPaginas = Math.max(1, Math.ceil(totalItems / ITEMS_POR_PAGINA));
  const pag = Math.min(paginaActual, totalPaginas);
  paginacionEstado.kardex = pag;
  const inicio = (pag - 1) * ITEMS_POR_PAGINA;
  const items = movimientosLista.slice(inicio, inicio + ITEMS_POR_PAGINA);

  tbody.innerHTML = items.map(m => {
    let tipoBadge = '';
    if (m.tipo === 'Entrada') tipoBadge = '<span class="px-2 py-0.5 rounded text-xs font-bold bg-emerald-100 text-emerald-800 flex items-center gap-1 w-max"><i data-lucide="arrow-down-left" class="w-3.5 h-3.5"></i> Entrada</span>';
    else if (m.tipo === 'Salida') tipoBadge = '<span class="px-2 py-0.5 rounded text-xs font-bold bg-red-100 text-red-800 flex items-center gap-1 w-max"><i data-lucide="arrow-up-right" class="w-3.5 h-3.5"></i> Salida</span>';
    else tipoBadge = '<span class="px-2 py-0.5 rounded text-xs font-bold bg-blue-100 text-blue-800 flex items-center gap-1 w-max"><i data-lucide="refresh-cw" class="w-3.5 h-3.5"></i> Ajuste</span>';

    const cantBadge = m.tipo === 'Entrada'
      ? `<span class="font-bold text-emerald-600 tabular-nums font-mono">+${m.cantidad}</span>`
      : m.tipo === 'Salida'
      ? `<span class="font-bold text-red-600 tabular-nums font-mono">-${m.cantidad}</span>`
      : `<span class="font-bold text-blue-600 tabular-nums font-mono">${m.cantidad}</span>`;

    return `
      <tr class="hover:bg-slate-50 transition">
        <td class="py-1.5 px-3 text-xs font-mono text-slate-500 tabular-nums">${m.fecha ? m.fecha.substring(0, 16).replace('T', ' ') : ''}</td>
        <td class="py-1.5 px-3 font-semibold text-slate-900">${m.producto ? m.producto.nombre : `Producto #${m.producto_id}`}</td>
        <td class="py-1.5 px-3">${tipoBadge}</td>
        <td class="py-1.5 px-3 text-center">${cantBadge}</td>
        <td class="py-1.5 px-3 text-xs text-slate-600">${m.motivo}</td>
        <td class="py-1.5 px-3 text-xs font-semibold text-slate-500">${m.referencia_tipo || '—'} ${m.referencia_id ? `#${m.referencia_id}` : ''}</td>
      </tr>
    `;
  }).join('');

  renderPaginacion('kardex-paginacion', 'kardex', totalItems, pag, ITEMS_POR_PAGINA);
  lucide.createIcons();
}

async function cargarKardex() {
  try {
    const tipoFiltro = document.getElementById('kardex-filtro-tipo')?.value || '';
    let url = '/inventario/movimientos?';
    if (tipoFiltro) url += `tipo=${tipoFiltro}`;

    const res = await fetch(url);
    if (!res.ok) return;
    movimientosLista = await res.json();
    paginacionEstado.kardex = 1;
    renderTablaKardex();
  } catch (e) {
    console.error('Error cargando kardex:', e);
  }
}

function cerrarModalDetalle() {
  document.getElementById('modal-detalle-generico').classList.add('hidden');
}
