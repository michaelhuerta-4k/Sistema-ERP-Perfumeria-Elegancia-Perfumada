import io
import os
from datetime import datetime
from typing import List, Optional
from reportlab.lib.pagesizes import letter
from reportlab.lib import colors
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, Image, KeepTogether, HRFlowable
)
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch

from app.models import Cotizacion, Pedido, Configuracion

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

def _obtener_logo_path(logo_url: Optional[str]) -> Optional[str]:
    if not logo_url:
        return None
    # Eliminar leading slash si existe
    clean_url = logo_url.lstrip("/\\")
    full_path = os.path.join(BASE_DIR, "app", clean_url)
    if os.path.exists(full_path):
        return full_path
    alt_path = os.path.join(BASE_DIR, clean_url)
    if os.path.exists(alt_path):
        return alt_path
    return None

def generar_pdf_cotizacion(cot: Cotizacion, cfg: Configuracion) -> bytes:
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=letter,
        rightMargin=36,
        leftMargin=36,
        topMargin=36,
        bottomMargin=36
    )

    styles = getSampleStyleSheet()
    normal_style = styles["Normal"]
    normal_style.fontSize = 9
    normal_style.leading = 12

    title_style = ParagraphStyle(
        "TitleStyle",
        parent=styles["Heading1"],
        fontSize=18,
        leading=22,
        textColor=colors.HexColor("#18181b"),
        fontName="Helvetica-Bold"
    )

    header_gold = ParagraphStyle(
        "HeaderGold",
        parent=styles["Normal"],
        fontSize=10,
        leading=13,
        textColor=colors.HexColor("#b8960c"),
        fontName="Helvetica-Bold"
    )

    story = []

    # Encabezado con Logo y Datos de la Empresa
    logo_path = _obtener_logo_path(cfg.logo_url)
    logo_flowable = None
    if logo_path:
        try:
            logo_flowable = Image(logo_path, width=1.4 * inch, height=0.7 * inch, kind="proportional")
        except Exception:
            logo_flowable = None

    nombre_empresa = cfg.nombre_negocio or "Perfumería Royalty"
    empresa_info = f"<b>{nombre_empresa}</b><br/>Venta Minorista y Mayorista B2B & B2C<br/>Perfumería de Alta Gama"

    if logo_flowable:
        header_table = Table(
            [[logo_flowable, Paragraph(empresa_info, normal_style)]],
            colWidths=[1.6 * inch, 5.4 * inch]
        )
    else:
        header_table = Table(
            [[Paragraph(f"<font size=14 color='#b8960c'><b>{nombre_empresa}</b></font>", header_gold),
              Paragraph(empresa_info, normal_style)]],
            colWidths=[3.0 * inch, 4.0 * inch]
        )

    header_table.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("ALIGN", (0, 0), (0, 0), "LEFT"),
        ("ALIGN", (1, 0), (1, 0), "RIGHT"),
    ]))
    story.append(header_table)
    story.append(Spacer(1, 12))
    story.append(HRFlowable(width="100%", thickness=1.5, color=colors.HexColor("#d4af37"), spaceAfter=15))

    # Título y datos de la cotización
    fecha_str = cot.fecha.strftime("%d/%m/%Y %H:%M") if cot.fecha else datetime.now().strftime("%d/%m/%Y %H:%M")
    subtotal_val = cot.subtotal if cot.subtotal is not None else sum(d.subtotal for d in cot.detalles)
    igv_val = cot.igv if cot.igv is not None else 0.0
    total_val = cot.total

    igv_pct = cfg.igv_porcentaje if cfg.igv_porcentaje is not None else 18.0
    pct_str = f"{igv_pct:.0f}" if float(igv_pct).is_integer() else f"{igv_pct:.2f}"

    if cfg.igv_activo:
        condicion_igv_html = f"<b>Condición:</b> Precios unitarios no incluyen IGV. El IGV ({pct_str}%) se aplica sobre el subtotal para obtener el Total a Pagar."
    else:
        condicion_igv_html = "<b>Condición:</b> Operación no afecta a IGV"

    info_data = [
        [
            Paragraph(f"<b>COTIZACIÓN #{cot.id}</b>", title_style),
            Paragraph(f"<b>Fecha:</b> {fecha_str}<br/><b>Estado:</b> {cot.estado}", normal_style)
        ],
        [
            Paragraph(
                f"<b>Cliente:</b> {cot.cliente_nombre}<br/>"
                f"<b>Contacto:</b> {cot.cliente_contacto or 'No registrado'}<br/>"
                f"<b>Tipo Cliente:</b> {cot.tipo_cliente}",
                normal_style
            ),
            Paragraph(f"<b>Moneda:</b> Soles (S/.)<br/>{condicion_igv_html}", normal_style)
        ]
    ]
    info_table = Table(info_data, colWidths=[3.7 * inch, 3.3 * inch])
    info_table.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    story.append(info_table)
    story.append(Spacer(1, 15))

    # Tabla de líneas cotizadas
    headers_tabla = ["Ítem / Producto", "Cant.", "Precio Unit.", "Subtotal"]
    filas_tabla = [[
        Paragraph(f"<b>{h}</b>", ParagraphStyle("TH", parent=normal_style, fontName="Helvetica-Bold", textColor=colors.white))
        for h in headers_tabla
    ]]

    for d in cot.detalles:
        desc = d.descripcion_libre or (d.producto.nombre if d.producto else (d.pack.nombre if d.pack else "Ítem"))
        filas_tabla.append([
            Paragraph(desc, normal_style),
            Paragraph(str(d.cantidad), ParagraphStyle("TC", parent=normal_style, alignment=1)),
            Paragraph(f"S/ {d.precio_unitario:.2f}", ParagraphStyle("TR", parent=normal_style, alignment=2)),
            Paragraph(f"S/ {d.subtotal:.2f}", ParagraphStyle("TRB", parent=normal_style, alignment=2, fontName="Helvetica-Bold"))
        ])

    lineas_table = Table(filas_tabla, colWidths=[3.8 * inch, 0.9 * inch, 1.1 * inch, 1.2 * inch])
    t_style = [
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#18181b")),
        ("ALIGN", (1, 0), (1, -1), "CENTER"),
        ("ALIGN", (2, 0), (-1, -1), "RIGHT"),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#e2e8f0")),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f8fafc")]),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
    ]
    lineas_table.setStyle(TableStyle(t_style))
    story.append(lineas_table)
    story.append(Spacer(1, 12))

    # Desglose Subtotal / IGV / Total
    desglose_data = [
        ["", Paragraph("<b>Subtotal Líneas:</b>", normal_style), Paragraph(f"S/ {subtotal_val:.2f}", normal_style)]
    ]
    if cfg.igv_activo and igv_val > 0.001:
        desglose_data.append([
            "",
            Paragraph(f"<b>IGV ({pct_str}%):</b>", normal_style),
            Paragraph(f"S/ {igv_val:.2f}", normal_style)
        ])
    desglose_data.append([
        "",
        Paragraph(f"<b>TOTAL A PAGAR:</b>", ParagraphStyle("TotLabel", parent=normal_style, fontName="Helvetica-Bold", fontSize=11, textColor=colors.HexColor("#18181b"))),
        Paragraph(f"<b>S/ {total_val:.2f}</b>", ParagraphStyle("TotVal", parent=normal_style, fontName="Helvetica-Bold", fontSize=12, textColor=colors.HexColor("#b8960c"), alignment=2))
    ])

    totales_table = Table(desglose_data, colWidths=[4.2 * inch, 1.6 * inch, 1.2 * inch])
    totales_table.setStyle(TableStyle([
        ("ALIGN", (1, 0), (-1, -1), "RIGHT"),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ("LINEABOVE", (1, -1), (2, -1), 1, colors.HexColor("#d4af37")),
    ]))
    story.append(totales_table)
    story.append(Spacer(1, 14))

    # Nota sobre costo de envío cerca del total
    nota_envio_table = Table(
        [[Paragraph(
            "<b>Nota sobre el envío:</b> El costo de envío no está incluido en este monto y se coordinará por separado según la dirección de entrega.",
            ParagraphStyle("NotaEnvioCot", parent=normal_style, fontSize=8.5, leading=11, textColor=colors.HexColor("#334155"))
        )]],
        colWidths=[7.0 * inch]
    )
    nota_envio_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#f8fafc")),
        ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
        ("PADDING", (0, 0), (-1, -1), 6),
    ]))
    story.append(nota_envio_table)
    story.append(Spacer(1, 12))

    # Pie de página / Notas
    pie_text = (
        "<i>* Esta cotización tiene una vigencia de 7 días calendario sujeta a disponibilidad de stock al momento de la confirmación.<br/>"
        "El costo de envío no está incluido en este monto y se coordinará por separado según la dirección de entrega.<br/>"
        "Para proceder con el pedido, comuníquese con su asesor comercial o responda a este comprobante.</i>"
    )
    story.append(Paragraph(pie_text, ParagraphStyle("Pie", parent=normal_style, fontSize=8, textColor=colors.HexColor("#64748b"))))

    doc.build(story)
    return buffer.getvalue()


def generar_pdf_guia_pedido(pedido: Pedido, cfg: Configuracion) -> bytes:
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=letter,
        rightMargin=36,
        leftMargin=36,
        topMargin=36,
        bottomMargin=36
    )

    styles = getSampleStyleSheet()
    normal_style = styles["Normal"]
    normal_style.fontSize = 9
    normal_style.leading = 12

    title_style = ParagraphStyle(
        "GuiaTitle",
        parent=styles["Heading1"],
        fontSize=16,
        leading=20,
        textColor=colors.HexColor("#18181b"),
        fontName="Helvetica-Bold"
    )

    story = []

    # Encabezado
    logo_path = _obtener_logo_path(cfg.logo_url)
    logo_flowable = None
    if logo_path:
        try:
            logo_flowable = Image(logo_path, width=1.3 * inch, height=0.65 * inch, kind="proportional")
        except Exception:
            logo_flowable = None

    nombre_empresa = cfg.nombre_negocio or "Perfumería Royalty"
    empresa_info = f"<b>{nombre_empresa}</b><br/>Guía de Despacho / Remisión Interna"

    if logo_flowable:
        header_table = Table([[logo_flowable, Paragraph(empresa_info, normal_style)]], colWidths=[1.5 * inch, 5.5 * inch])
    else:
        header_table = Table([[Paragraph(f"<b>{nombre_empresa}</b>", normal_style), Paragraph(empresa_info, normal_style)]], colWidths=[3.0 * inch, 4.0 * inch])

    header_table.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("ALIGN", (1, 0), (1, 0), "RIGHT"),
    ]))
    story.append(header_table)
    story.append(Spacer(1, 10))
    story.append(HRFlowable(width="100%", thickness=1.5, color=colors.HexColor("#d4af37"), spaceAfter=12))

    fecha_str = pedido.fecha.strftime("%d/%m/%Y %H:%M") if pedido.fecha else datetime.now().strftime("%d/%m/%Y %H:%M")
    metodo_pago_texto = pedido.metodo_pago if pedido.metodo_pago else "Por definir"
    pago_completado_texto = "SÍ (100% completado)" if pedido.pago_completo else "NO (Pendiente de cobro)"
    dir_envio_html = f"<br/><b>Dirección / Agencia:</b> {pedido.direccion_envio}" if pedido.direccion_envio else "<br/><b>Dirección / Agencia:</b> No registrada"

    # Datos del pedido
    info_data = [
        [
            Paragraph(f"<b>GUÍA DE DESPACHO — PEDIDO #{pedido.id}</b>", title_style),
            Paragraph(f"<b>Fecha:</b> {fecha_str}<br/><b>Estado:</b> {pedido.estado}", normal_style)
        ],
        [
            Paragraph(
                f"<b>Destinatario / Cliente:</b> {pedido.cliente_nombre}<br/>"
                f"<b>Teléfono / Contacto:</b> {pedido.cliente_contacto or 'No registrado'}<br/>"
                f"<b>Canal de Despacho:</b> <font color='#b8960c'><b>{pedido.canal}</b></font>"
                f"{dir_envio_html}",
                normal_style
            ),
            Paragraph(
                f"<b>Método de Pago:</b> {metodo_pago_texto}<br/>"
                f"<b>Pago Completo:</b> {pago_completado_texto}<br/>"
                f"<b>Total Pedido:</b> S/ {pedido.total:.2f}",
                normal_style
            )
        ]
    ]
    info_table = Table(info_data, colWidths=[4.2 * inch, 2.8 * inch])
    info_table.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    story.append(info_table)
    story.append(Spacer(1, 15))

    # Tabla de productos a despachar
    headers_tabla = ["#", "Producto / Ítem a Despachar", "SKU / Detalle", "Cantidad", "Verificación"]
    filas_tabla = [[
        Paragraph(f"<b>{h}</b>", ParagraphStyle("TH2", parent=normal_style, fontName="Helvetica-Bold", textColor=colors.white))
        for h in headers_tabla
    ]]

    idx = 1
    for d in pedido.detalles:
        nombre_item = d.descripcion_libre or (d.producto.nombre if d.producto else (d.pack.nombre if d.pack else "Ítem"))
        sku_info = d.producto.sku if d.producto else ("Pack Promocional" if d.pack else "—")
        filas_tabla.append([
            Paragraph(str(idx), ParagraphStyle("TC", parent=normal_style, alignment=1)),
            Paragraph(nombre_item, normal_style),
            Paragraph(sku_info, normal_style),
            Paragraph(f"<b>{d.cantidad} u.</b>", ParagraphStyle("TCB", parent=normal_style, alignment=1, fontName="Helvetica-Bold")),
            Paragraph("[  ] Conforme", ParagraphStyle("TCheck", parent=normal_style, alignment=1, textColor=colors.HexColor("#64748b")))
        ])
        idx += 1

    prod_table = Table(filas_tabla, colWidths=[0.4 * inch, 3.6 * inch, 1.4 * inch, 0.8 * inch, 0.8 * inch])
    prod_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#18181b")),
        ("ALIGN", (0, 0), (0, -1), "CENTER"),
        ("ALIGN", (3, 0), (3, -1), "CENTER"),
        ("ALIGN", (4, 0), (4, -1), "CENTER"),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f8fafc")]),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
    ]))
    story.append(prod_table)
    story.append(Spacer(1, 14))

    # Nota sobre costo de envío en la Guía
    nota_guia_table = Table(
        [[Paragraph(
            "<b>Nota sobre el envío:</b> El costo de envío no está incluido en este documento. "
            "Se le enviará el monto correspondiente junto con su comprobante de pago por el medio de contacto registrado.",
            ParagraphStyle("NotaGuiaEnvio", parent=normal_style, fontSize=8.5, leading=11, textColor=colors.HexColor("#334155"))
        )]],
        colWidths=[7.0 * inch]
    )
    nota_guia_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#f8fafc")),
        ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
        ("PADDING", (0, 0), (-1, -1), 6),
    ]))
    story.append(nota_guia_table)
    story.append(Spacer(1, 25))

    # Sección de Firmas de Conformidad
    firmas_data = [
        [
            Paragraph("________________________________________<br/><b>Despachado por (Almacén)</b><br/>Nombre y Firma", ParagraphStyle("F1", parent=normal_style, alignment=1)),
            Paragraph("________________________________________<br/><b>Conformidad del Cliente / Transportista</b><br/>DNI / Firma / Fecha", ParagraphStyle("F2", parent=normal_style, alignment=1))
        ]
    ]
    firmas_table = Table(firmas_data, colWidths=[3.5 * inch, 3.5 * inch])
    firmas_table.setStyle(TableStyle([
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
    ]))
    story.append(KeepTogether(firmas_table))

    doc.build(story)
    return buffer.getvalue()


def generar_pdf_guia_general(pedidos: List[Pedido], fecha_filtro: str, cfg: Configuracion) -> bytes:
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=letter,
        rightMargin=36,
        leftMargin=36,
        topMargin=36,
        bottomMargin=36
    )

    styles = getSampleStyleSheet()
    normal_style = styles["Normal"]
    normal_style.fontSize = 8.5
    normal_style.leading = 11

    title_style = ParagraphStyle(
        "GuiaGenTitle",
        parent=styles["Heading1"],
        fontSize=15,
        leading=18,
        textColor=colors.HexColor("#18181b"),
        fontName="Helvetica-Bold"
    )

    story = []

    nombre_empresa = cfg.nombre_negocio or "Perfumería Royalty"
    header_table = Table(
        [[Paragraph(f"<b>{nombre_empresa}</b> — Logística & Despacho", ParagraphStyle("H1", parent=normal_style, fontName="Helvetica-Bold", fontSize=11, textColor=colors.HexColor("#b8960c"))),
          Paragraph(f"Fecha de Impresión: {datetime.now().strftime('%d/%m/%Y %H:%M')}", ParagraphStyle("HR", parent=normal_style, alignment=2))]],
        colWidths=[4.0 * inch, 3.0 * inch]
    )
    story.append(header_table)
    story.append(Spacer(1, 6))
    story.append(HRFlowable(width="100%", thickness=1.5, color=colors.HexColor("#d4af37"), spaceAfter=10))

    story.append(Paragraph(f"GUÍA GENERAL CONSOLIDADA DE DESPACHOS DEL DÍA — {fecha_filtro}", title_style))
    story.append(Paragraph(f"Total de pedidos programados para despacho (Confirmados / Enviados): <b>{len(pedidos)}</b>", normal_style))
    story.append(Spacer(1, 12))

    # Agrupar pedidos por canal
    canales_orden = ["Shalom", "Marvisur", "Recojo", "Delivery", "Por definir"]
    pedidos_por_canal = {c: [] for c in canales_orden}

    for p in pedidos:
        c = p.canal if p.canal in pedidos_por_canal else "Por definir"
        pedidos_por_canal[c].append(p)

    hay_pedidos = False
    for canal in canales_orden:
        lista_p = pedidos_por_canal[canal]
        if not lista_p:
            continue
        hay_pedidos = True

        story.append(Paragraph(f"<b>Canal: {canal.upper()} ({len(lista_p)} pedidos)</b>", ParagraphStyle("CanalH", parent=normal_style, fontName="Helvetica-Bold", fontSize=11, textColor=colors.HexColor("#b8960c"))))
        story.append(Spacer(1, 4))

        headers = ["ID", "Cliente / Contacto", "Estado", "Resumen de Productos a Despachar", "Total"]
        filas = [[
            Paragraph(f"<b>{h}</b>", ParagraphStyle("TH3", parent=normal_style, fontName="Helvetica-Bold", textColor=colors.white))
            for h in headers
        ]]

        for p in lista_p:
            items_str = "<br/>".join([
                f"• {d.descripcion_libre or (d.producto.nombre if d.producto else (d.pack.nombre if d.pack else 'Prod'))} <b>x{d.cantidad}</b>"
                for d in p.detalles
            ])
            contacto = f"<br/><font color='#64748b'>{p.cliente_contacto}</font>" if p.cliente_contacto else ""
            direccion = f"<br/><font color='#b8960c'><b>Destino:</b> {p.direccion_envio}</font>" if p.direccion_envio else ""
            filas.append([
                Paragraph(f"<b>#{p.id}</b>", ParagraphStyle("TC", parent=normal_style, alignment=1)),
                Paragraph(f"<b>{p.cliente_nombre}</b>{contacto}{direccion}", normal_style),
                Paragraph(p.estado, normal_style),
                Paragraph(items_str, normal_style),
                Paragraph(f"S/ {p.total:.2f}", ParagraphStyle("TR", parent=normal_style, alignment=2, fontName="Helvetica-Bold"))
            ])

        canal_table = Table(filas, colWidths=[0.6 * inch, 1.8 * inch, 0.9 * inch, 2.8 * inch, 0.9 * inch])
        canal_table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#18181b")),
            ("ALIGN", (0, 0), (0, -1), "CENTER"),
            ("ALIGN", (4, 0), (4, -1), "RIGHT"),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f8fafc")]),
            ("TOPPADDING", (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ]))
        story.append(canal_table)
        story.append(Spacer(1, 14))

    if not hay_pedidos:
        story.append(Paragraph("<i>No se encontraron pedidos en estado Confirmado o Enviado para esta fecha.</i>", normal_style))

    doc.build(story)
    return buffer.getvalue()
