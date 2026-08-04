import base64
import io
import os
from datetime import datetime
import pandas as pd
import streamlit as st
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.platypus import Image as RLImage
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

try:
  from supabase import create_client
except ImportError:
  create_client = None

st.set_page_config(
    page_title="Gestión de Presupuestos - Taller",
    page_icon="📋",
    layout="wide",
)

# --- CONEXIÓN SUPABASE ---
SUPABASE_URL = st.secrets.get("SUPABASE_URL", "")
SUPABASE_KEY = st.secrets.get("SUPABASE_KEY", "")

supabase = None
if create_client and SUPABASE_URL and SUPABASE_KEY:
  try:
    supabase = create_client(SUPABASE_URL, SUPABASE_KEY)
  except Exception as e:
    st.error(f"Error al conectar con Supabase: {e}")


def desencriptar(texto_enc):
  return texto_enc


# --- FUNCIÓN DE LOGIN ---
def check_password():
  def password_entered():
    if (
        st.session_state["username"] in st.secrets["passwords"]
        and st.session_state["password"]
        == st.secrets["passwords"][st.session_state["username"]]
    ):
      st.session_state["password_correct"] = True
      st.session_state["logged_user"] = st.session_state["username"]
      del st.session_state["password"]
    else:
      st.session_state["password_correct"] = False

  if st.session_state.get("password_correct") is not True:
    c_l1, c_l2, c_l3 = st.columns([1.2, 1, 1.2])
    with c_l2:
      st.markdown(
          "<h2 style='text-align: center;'>📋 Taller Dashboard</h2>",
          unsafe_allow_html=True,
      )
      st.markdown(
          "<h4 style='text-align: center;'>Acceso al Sistema</h4>",
          unsafe_allow_html=True,
      )
      with st.form("login_form"):
        st.text_input("Usuario", key="username")
        st.text_input("Contraseña", type="password", key="password")
        st.form_submit_button(
            "Ingresar", on_click=password_entered, use_container_width=True
        )
      if st.session_state.get("password_correct") == False:
        st.error("😕 Usuario o contraseña incorrectos")
    return False
  return True


# --- GENERADOR DE PDF CON LOGO ---
def generar_pdf(
    datos_empresa, datos_cliente, df_items, totales, condiciones, logo_b64=None
):
  buffer = io.BytesIO()
  doc = SimpleDocTemplate(
      buffer,
      pagesize=letter,
      rightMargin=30,
      leftMargin=30,
      topMargin=30,
      bottomMargin=30,
  )
  elements = []
  styles = getSampleStyleSheet()

  titulo_estilo = ParagraphStyle(
      "TituloEstilo",
      parent=styles["Heading1"],
      fontName="Helvetica-Bold",
      fontSize=16,
      textColor=colors.HexColor("#1A202C"),
      spaceAfter=4,
  )
  normal_estilo = ParagraphStyle(
      "NormalEstilo", parent=styles["Normal"], fontSize=9, leading=13
  )
  bold_estilo = ParagraphStyle(
      "BoldEstilo",
      parent=styles["Normal"],
      fontName="Helvetica-Bold",
      fontSize=9,
      leading=13,
  )

  header_taller_cells = []
  if logo_b64:
    try:
      img_data = base64.b64decode(logo_b64)
      img_buffer = io.BytesIO(img_data)
      logo_rl = RLImage(img_buffer, width=110, height=45)
      header_taller_cells.append(logo_rl)
    except:
      header_taller_cells.append(
          Paragraph(f"<b>{datos_empresa['nombre']}</b>", titulo_estilo)
      )
  else:
    header_taller_cells.append(
        Paragraph(f"<b>{datos_empresa['nombre']}</b>", titulo_estilo)
    )

  info_taller_text = f"""
    <b>E-mail:</b> {datos_empresa['email']}<br/>
    <b>Dirección:</b> {datos_empresa['direccion']} - {datos_empresa['ciudad']}<br/>
    <b>Tel/Cel:</b> {datos_empresa['telefono']} / {datos_empresa['celular']}
    """
  header_taller_cells.append(Paragraph(info_taller_text, normal_estilo))

  t_top = Table([header_taller_cells], colWidths=[130, 370])
  t_top.setStyle(
      TableStyle([
          ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
          ("BOTTOMPADDING", (0, 0), (-1, -1), 10),
      ])
  )
  elements.append(t_top)
  elements.append(Spacer(1, 10))

  header_data = [
      [
          Paragraph(f"<b>PRESUPUESTO Nro.:</b> {datos_empresa['nro']}", normal_estilo),
          Paragraph(f"<b>FECHA:</b> {datos_empresa['fecha']}", normal_estilo),
      ],
      [
          Paragraph(f"<b>CLIENTE:</b> {datos_cliente['nombre']}", normal_estilo),
          Paragraph(f"<b>TELÉFONO:</b> {datos_cliente['tel']}", normal_estilo),
      ],
      [
          Paragraph(
              f"<b>DIRECCIÓN:</b> {datos_cliente['dir']} ({datos_cliente['ciudad']})",
              normal_estilo,
          ),
          "",
      ],
  ]
  t_header = Table(header_data, colWidths=[250, 250])
  t_header.setStyle(
      TableStyle([
          ("VALIGN", (0, 0), (-1, -1), "TOP"),
          ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#F7FAFC")),
          ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E0")),
          ("PADDING", (0, 0), (-1, -1), 6),
      ])
  )
  elements.append(t_header)
  elements.append(Spacer(1, 12))

  table_data = [["Item", "Cantidad", "Código", "Descripción", "Unitario", "Importe"]]
  for index, row in df_items.iterrows():
    table_data.append([
        str(index + 1),
        f"{float(row['Cantidad']):.2f}",
        str(row["Código"]),
        str(row["Descripción"]),
        f"$ {float(row['Unitario']):,.2f}",
        f"$ {float(row['Importe']):,.2f}",
    ])

  t_items = Table(table_data, colWidths=[30, 55, 65, 210, 75, 65])
  t_items.setStyle(
      TableStyle([
          ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#2D3748")),
          ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
          ("ALIGN", (0, 0), (-1, -1), "CENTER"),
          ("ALIGN", (3, 1), (3, -1), "LEFT"),
          ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
          ("FONTSIZE", (0, 0), (-1, 0), 9),
          ("BOTTOMPADDING", (0, 0), (-1, 0), 6),
          ("BACKGROUND", (0, 1), (-1, -1), colors.HexColor("#FFFFFF")),
          ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E0")),
          ("FONTSIZE", (0, 1), (-1, -1), 9),
      ])
  )
  elements.append(t_items)
  elements.append(Spacer(1, 10))

  totales_data = [
      ["", "", "", "NETO:", f"$ {totales['neto']:,.2f}"],
      ["", "", "", "IVA (21%):", f"$ {totales['iva']:,.2f}"],
      ["", "", "", "TOTAL:", f"$ {totales['total']:,.2f}"],
  ]
  t_totales = Table(totales_data, colWidths=[150, 95, 65, 120, 70])
  t_totales.setStyle(
      TableStyle([
          ("ALIGN", (3, 0), (-1, -1), "RIGHT"),
          ("FONTNAME", (3, 0), (3, -1), "Helvetica-Bold"),
          ("FONTNAME", (4, 2), (4, 2), "Helvetica-Bold"),
          ("LINEABOVE", (3, 2), (4, 2), 1, colors.black),
      ])
  )
  elements.append(t_totales)
  elements.append(Spacer(1, 10))

  elements.append(Paragraph("<b>CONDICIONES COMERCIALES</b>", bold_estilo))
  cond_data = [
      [
          Paragraph(
              f"<b>Validez de oferta:</b> {condiciones['validez']}",
              normal_estilo,
          ),
          Paragraph(
              f"<b>Plazo de entrega:</b> {condiciones['entrega']}",
              normal_estilo,
          ),
      ],
      [
          Paragraph(
              f"<b>Condiciones de pago:</b> {condiciones['pago']}",
              normal_estilo,
          ),
          Paragraph(f"<b>Vendedor:</b> {condiciones['vendedor']}", normal_estilo),
      ],
      [
          Paragraph(
              f"<b>Observaciones:</b> {condiciones['obs']}", normal_estilo
          ),
          "",
      ],
  ]
  t_cond = Table(cond_data, colWidths=[250, 250])
  t_cond.setStyle(
      TableStyle([
          ("VALIGN", (0, 0), (-1, -1), "TOP"),
          ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#EDF2F7")),
          ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E0")),
          ("PADDING", (0, 0), (-1, -1), 6),
      ])
  )
  elements.append(t_cond)

  doc.build(elements)
  buffer.seek(0)
  return buffer


# --- FLUJO PRINCIPAL ---
if check_password():
  st.title("🛠️ Generador y Gestión de Presupuestos - Taller")
  st.write(
      f"Usuario conectado: **{st.session_state.get('logged_user', '')}**"
  )

  # --- BARRA LATERAL (CONFIGURACIÓN Y LOGO) ---
  with st.sidebar:
    st.header("⚙️ Configuración del Taller")

    t_nombre = st.text_input("Nombre del Taller", "JOMAC COMERCIAL S.C.")
    t_email = st.text_input("E-mail", "ventas@jomac.com.ar")
    t_dir = st.text_input("Dirección", "JJ. Lastra 1120")
    t_ciudad = st.text_input("Ciudad", "Neuquén Capital")
    t_tel = st.text_input("Teléfono", "0299-4434271")
    t_cel = st.text_input("Celular", "2995328146")

    st.divider()
    st.subheader("🖼️ Logo Institucional")

    # Obtener Logo actual de Supabase
    logo_activo_b64 = None
    if supabase:
      try:
        res_logo = (
            supabase.table("taller_config")
            .select("*")
            .eq("nombre_clave", "logo_activo")
            .execute()
        )
        if res_logo.data:
          logo_activo_b64 = res_logo.data[0].get("imagen_base64")
      except:
        pass

    if logo_activo_b64:
      st.image(
          base64.b64decode(logo_activo_b64),
          width=150,
          caption="Logo Actual en BD",
      )
    else:
      st.info("Sin logo cargado en la Base de Datos.")

    archivo_logo = st.file_uploader(
        "Subir / Cambiar Logo", type=["png", "jpg", "jpeg"]
    )
    if archivo_logo:
      if st.button("💾 Guardar Logo en BD", type="primary"):
        b64_str = base64.b64encode(archivo_logo.read()).decode("utf-8")
        if supabase:
          try:
            supabase.table("taller_config").upsert(
                {
                    "nombre_clave": "logo_activo",
                    "valor_texto": archivo_logo.name,
                    "imagen_base64": b64_str,
                },
                on_conflict=["nombre_clave"],
            ).execute()
            st.success("¡Logo guardado en Supabase con éxito!")
            st.rerun()
          except Exception as e:
            st.error(f"Error al guardar logo: {e}")

  # --- CUERPO PRINCIPAL ---

  # Obtener Clientes y Plantillas de Supabase
  clientes_db = []
  plantillas_db = []
  if supabase:
    try:
      res_cli = supabase.table("clientes_taller").select("*").execute()
      if res_cli.data:
        clientes_db = res_cli.data
    except:
      pass

    try:
      res_p = supabase.table("presupuestos_plantillas").select("*").execute()
      if res_p.data:
        plantillas_db = res_p.data
    except:
      pass

  # 1. Selector Estratégico para Cargar Plantilla
  plantilla_cargada = None
  if plantillas_db:
    nombres_p = ["-- Seleccionar Plantilla para Cargar --"] + [
        p["nombre_plantilla"] for p in plantillas_db
    ]
    sel_p = st.selectbox("⚡ Cargar Plantilla Predeterminada", nombres_p)
    if sel_p != "-- Seleccionar Plantilla para Cargar --":
      plantilla_cargada = next(
          p for p in plantillas_db if p["nombre_plantilla"] == sel_p
      )

  st.divider()

  # 2. Gestión de Clientes (Botones estratégicos arriba)
  st.subheader("👤 Datos del Cliente")

  cliente_nombre_val = ""
  cliente_dir_val = ""
  cliente_ciudad_val = "Neuquén (8300)"
  cliente_tel_val = ""

  if clientes_db:
    nombres_clientes = ["-- Cargar Cliente Existente --"] + [
        c["nombre"] for c in clientes_db
    ]
    cliente_elegido_combo = st.selectbox(
        "📂 Seleccionar de la Base de Datos", nombres_clientes
    )
    if cliente_elegido_combo != "-- Cargar Cliente Existente --":
      cli_obj = next(
          c for c in clientes_db if c["nombre"] == cliente_elegido_combo
      )
      cliente_nombre_val = cli_obj.get("nombre", "")
      cliente_dir_val = cli_obj.get("direccion", "")
      cliente_ciudad_val = cli_obj.get("ciudad", "Neuquén (8300)")
      cliente_tel_val = cli_obj.get("telefono", "")

  col1, col2, col3 = st.columns(3)
  with col1:
    nro_presupuesto = st.text_input("Número de Presupuesto", "135")
    fecha_presupuesto = st.date_input("Fecha")
  with col2:
    cliente_nombre = st.text_input(
        "Cliente / Razón Social", value=cliente_nombre_val
    )
    cliente_dir = st.text_input("Dirección del Cliente", value=cliente_dir_val)
  with col3:
    cliente_ciudad = st.text_input("Ciudad / C.P.", value=cliente_ciudad_val)
    cliente_tel = st.text_input("Teléfono del Cliente", value=cliente_tel_val)

  if st.button("💾 Guardar Cliente en Base de Datos"):
    if not cliente_nombre:
      st.warning("Ingresá al menos el nombre del cliente.")
    else:
      if supabase:
        try:
          existente = [
              c for c in clientes_db if c["nombre"].lower() == cliente_nombre.lower()
          ]
          if existente:
            st.info(
                f"El cliente '{cliente_nombre}' ya figura en la base de datos."
            )
          else:
            supabase.table("clientes_taller").insert({
                "nombre": cliente_nombre,
                "direccion": cliente_dir,
                "ciudad": cliente_ciudad,
                "telefono": cliente_tel,
            }).execute()
            st.success(f"¡Cliente '{cliente_nombre}' guardado en Supabase!")
            st.rerun()
        except Exception as e:
          st.error(f"Error al guardar cliente: {e}")

  st.divider()
  st.subheader("📦 Detalle de Repuestos y Servicios")

  # Determinar ítems iniciales según plantilla seleccionada
  if plantilla_cargada and plantilla_cargada.get("detalles"):
    df_inicial = pd.DataFrame(plantilla_cargada["detalles"])
  else:
    df_inicial = pd.DataFrame([
        {
            "Cantidad": 1.0,
            "Código": "",
            "Descripción": "",
            "Unitario": 0.0,
        }
    ])

  edited_df = st.data_editor(
      df_inicial,
      num_rows="dynamic",
      use_container_width=True,
      key="editor_items",
  )

  # Botón intuitivo para guardar el estado actual como plantilla
  col_pl1, col_pl2 = st.columns([2, 1])
  with col_pl1:
    nombre_nueva_plantilla = st.text_input(
        "Nombre para guardar como nueva plantilla",
        placeholder="Ej: Service Hilux 2.8",
    )
  with col_pl2:
    st.write("")  # Alineación visual
    st.write("")
    if st.button("📑 Guardar Estado Actual como Plantilla"):
      if not nombre_nueva_plantilla:
        st.warning("Escribí un nombre para la plantilla.")
      else:
        items_a_guardar = edited_df.to_dict(orient="records")
        if supabase:
          try:
            supabase.table("presupuestos_plantillas").upsert(
                {
                    "nombre_plantilla": nombre_nueva_plantilla,
                    "detalles": items_a_guardar,
                },
                on_conflict=["nombre_plantilla"],
            ).execute()
            st.success(
                f"¡Plantilla '{nombre_nueva_plantilla}' guardada en Supabase!"
            )
            st.rerun()
          except Exception as ex:
            st.error(f"Error al guardar plantilla: {ex}")

  # Cálculos de Totales
  if not edited_df.empty and "Cantidad" in edited_df.columns:
    edited_df["Importe"] = edited_df["Cantidad"].astype(float) * edited_df[
        "Unitario"
    ].astype(float)
    subtotal_neto = edited_df["Importe"].sum()
  else:
    subtotal_neto = 0.0

  iva = subtotal_neto * 0.21
  total_final = subtotal_neto + iva

  st.markdown("---")
  col_cond, col_tot = st.columns([2, 1])

  with col_cond:
    st.subheader("Condiciones Comerciales")
    c_validez = st.text_input("Mantenimiento de la oferta", "7 días")
    c_entrega = st.text_input("Plazo de entrega", "Inmediata")
    c_pago = st.text_input(
        "Condiciones de pago", "Cuenta corriente / Transferencia"
    )
    c_vendedor = st.text_input("Vendedor / Mecánico", "Jomac")
    c_obs = st.text_area("Observaciones", "Precios sin IVA incluido.")

  with col_tot:
    st.subheader("Totales")
    st.write(f"**NETO:** $ {subtotal_neto:,.2f}")
    st.write(f"**IVA (21%):** $ {iva:,.2f}")
    st.markdown(f"### **TOTAL: $ {total_final:,.2f}**")

  st.divider()

  if st.button("📄 Generar y Descargar PDF del Presupuesto", type="primary"):
    if not cliente_nombre:
      st.warning("¡Falta ingresar el nombre del cliente!")
    else:
      datos_empresa = {
          "nombre": t_nombre,
          "email": t_email,
          "direccion": t_dir,
          "ciudad": t_ciudad,
          "telefono": t_tel,
          "celular": t_cel,
          "nro": nro_presupuesto,
          "fecha": fecha_presupuesto.strftime("%d.%m.%Y"),
      }
      datos_cliente = {
          "nombre": cliente_nombre,
          "dir": cliente_dir,
          "ciudad": cliente_ciudad,
          "tel": cliente_tel,
      }
      totales = {"neto": subtotal_neto, "iva": iva, "total": total_final}
      condiciones = {
          "validez": c_validez,
          "entrega": c_entrega,
          "pago": c_pago,
          "vendedor": c_vendedor,
          "obs": c_obs,
      }

      # Guardar en historial de presupuestos emitidos en Supabase
      if supabase:
        try:
          payload = {
              "nro_presupuesto": nro_presupuesto,
              "fecha": str(fecha_presupuesto),
              "cliente": cliente_nombre,
              "cliente_dir": cliente_dir,
              "cliente_tel": cliente_tel,
              "total": float(total_final),
              "usuario": st.session_state.get("logged_user"),
              "detalles": edited_df.to_dict(orient="records"),
              "condiciones": condiciones,
          }
          supabase.table("presupuestos_taller").upsert(
              payload, on_conflict=["nro_presupuesto"]
          ).execute()
        except:
          pass

      pdf_buffer = generar_pdf(
          datos_empresa,
          datos_cliente,
          edited_df,
          totales,
          condiciones,
          logo_activo_b64,
      )
      st.download_button(
          label="📥 Descargar Archivo PDF",
          data=pdf_buffer,
          file_name=(
              f"Presupuesto_{nro_presupuesto}_{cliente_nombre.replace(' ', '_')}.pdf"
          ),
          mime="application/pdf",
      )
