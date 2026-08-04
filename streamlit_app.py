import base64
import io
import os
from datetime import datetime
import pandas as pd
from PIL import Image as PILImage  # <--- Importante para calcular el aspect ratio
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
    st.error(f"Error crítico al conectar con Supabase: {e}")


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
      fontSize=14,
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

  # --- CABECERA: LOGO ARRIBA Y DATOS ABAJO ---
  if logo_b64:
    try:
      img_data = base64.b64decode(logo_b64)
      img_buffer = io.BytesIO(img_data)

      # 1. Leemos las dimensiones reales para no deformar la imagen
      pil_img = PILImage.open(img_buffer)
      orig_w, orig_h = pil_img.size

      # 2. Fijamos topes máximos (ancho y alto)
      max_w = 180.0
      max_h = 65.0

      # 3. Calculamos la escala manteniendo la proporción exacta
      ratio = min(max_w / orig_w, max_h / orig_h)
      new_w = orig_w * ratio
      new_h = orig_h * ratio

      img_buffer.seek(0)
      logo_rl = RLImage(img_buffer, width=new_w, height=new_h)
      logo_rl.hAlign = "LEFT"

      elements.append(logo_rl)
      elements.append(Spacer(1, 8))
    except Exception as e:
      elements.append(
          Paragraph(f"<b>{datos_empresa['nombre']}</b>", titulo_estilo)
      )
  else:
    elements.append(
        Paragraph(f"<b>{datos_empresa['nombre']}</b>", titulo_estilo)
    )

  # Datos del Emisor colocados justo debajo del logo
  info_taller_text = f"""
    <b>{datos_empresa['nombre']}</b><br/>
    <b>E-mail:</b> {datos_empresa['email']} | <b>Dirección:</b> {datos_empresa['direccion']} - {datos_empresa['ciudad']}<br/>
    <b>Tel/Cel:</b> {datos_empresa['telefono']} / {datos_empresa['celular']}
    """
  elements.append(Paragraph(info_taller_text, normal_estilo))
  elements.append(Spacer(1, 14))

  # Texto con número y versión
  nro_ver_str = f"{datos_empresa['nro']} (v{datos_empresa.get('version', 0)})"

  header_data = [
      [
          Paragraph(f"<b>PRESUPUESTO Nro.:</b> {nro_ver_str}", normal_estilo),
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
        str(row.get("Código", "")),
        str(row.get("Descripción", "")),
        f"$ {float(row.get('Unitario', 0)):,.2f}",
        f"$ {float(row.get('Importe', 0)):,.2f}",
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
  st.title("🛠️ Generador y Gestión Integral - Taller")

  # Mover indicadores de conexión
  if not supabase:
    st.error(
        "❌ No hay conexión con Supabase. Revisá que SUPABASE_URL y"
        " SUPABASE_KEY estén en secrets.toml"
    )

  # --- BARRA LATERAL (DATOS EMISOR Y LOGO) ---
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
      except Exception as err:
        st.caption(f"Aviso lectura logo: {err}")

    if logo_activo_b64:
      st.image(
          base64.b64decode(logo_activo_b64),
          width=160,
          caption="Logo Activo en Supabase",
      )
    else:
      st.info("Sin logo guardado en BD.")

    archivo_logo = st.file_uploader(
        "Subir Imagen de Logo", type=["png", "jpg", "jpeg"]
    )
    if archivo_logo and st.button("💾 Guardar Logo en Base de Datos"):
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
          st.success("¡Logo guardado exitosamente en Supabase!")
          st.rerun()
        except Exception as err_l:
          st.error(f"Error al guardar logo: {err_l}")

  # --- OBTENER DATOS DE BASE DE DATOS ---
  clientes_db = []
  plantillas_db = []
  presupuestos_db = []

  if supabase:
    try:
      res_c = supabase.table("clientes_taller").select("*").execute()
      clientes_db = res_c.data if res_c.data else []
    except Exception as e:
      st.error(f"Error leyendo clientes: {e}")

    try:
      res_p = supabase.table("presupuestos_plantillas").select("*").execute()
      plantillas_db = res_p.data if res_p.data else []
    except Exception as e:
      st.error(f"Error leyendo plantillas: {e}")

    try:
      res_pr = (
          supabase.table("presupuestos_taller")
          .select("*")
          .order("created_at", desc=True)
          .execute()
      )
      presupuestos_db = res_pr.data if res_pr.data else []
    except Exception as e:
      st.error(f"Error leyendo presupuestos: {e}")

  # ==========================================
  # SECCIÓN 1: PLANTILLAS (CARGAR / ELIMINAR)
  # ==========================================
  st.subheader("⚡ Plantillas de Presupuesto")
  col_p1, col_p2, col_p3 = st.columns([3, 1, 1])

  plantilla_seleccionada = None
  with col_p1:
    nombres_p = ["-- Ninguna (Presupuesto en blanco) --"] + [
        p["nombre_plantilla"] for p in plantillas_db
    ]
    p_elegida = st.selectbox("Seleccionar Plantilla", nombres_p)

  with col_p2:
    st.write("")
    st.write("")
    if st.button("📂 Cargar Plantilla") and p_elegida != "-- Ninguna (Presupuesto en blanco) --":
      plantilla_seleccionada = next(
          p for p in plantillas_db if p["nombre_plantilla"] == p_elegida
      )
      st.session_state["items_actuales"] = plantilla_seleccionada.get(
          "detalles", []
      )
      st.success(f"¡Plantilla '{p_elegida}' cargada!")

  with col_p3:
    st.write("")
    st.write("")
    if (
        st.button("🗑️ Eliminar Plantilla")
        and p_elegida != "-- Ninguna (Presupuesto en blanco) --"
    ):
      if supabase:
        try:
          supabase.table("presupuestos_plantillas").delete().eq(
              "nombre_plantilla", p_elegida
          ).execute()
          st.success(f"Plantilla '{p_elegida}' eliminada.")
          st.rerun()
        except Exception as ex:
          st.error(f"Error al eliminar plantilla: {ex}")

  st.divider()

  # ==========================================
  # SECCIÓN 2: CLIENTES (CARGAR / GUARDAR / MODIFICAR / ELIMINAR)
  # ==========================================
  st.subheader("👤 Datos del Cliente")

  col_cli_sel, col_cli_btn1, col_cli_btn2 = st.columns([3, 1, 1])

  with col_cli_sel:
    nombres_cli = ["-- Seleccionar Cliente Guardado --"] + [
        c["nombre"] for c in clientes_db
    ]
    cli_elegido = st.selectbox("Buscar en Agenda de Clientes", nombres_cli)

  if "cli_nombre" not in st.session_state:
    st.session_state["cli_nombre"] = ""
    st.session_state["cli_dir"] = ""
    st.session_state["cli_ciudad"] = "Neuquén (8300)"
    st.session_state["cli_tel"] = ""

  with col_cli_btn1:
    st.write("")
    st.write("")
    if st.button("📂 Cargar Datos") and cli_elegido != "-- Seleccionar Cliente Guardado --":
      c_obj = next(c for c in clientes_db if c["nombre"] == cli_elegido)
      st.session_state["cli_nombre"] = c_obj.get("nombre", "")
      st.session_state["cli_dir"] = c_obj.get("direccion", "")
      st.session_state["cli_ciudad"] = c_obj.get("ciudad", "Neuquén (8300)")
      st.session_state["cli_tel"] = c_obj.get("telefono", "")
      st.success(f"Datos de '{cli_elegido}' cargados.")

  with col_cli_btn2:
    st.write("")
    st.write("")
    if st.button("🗑️ Eliminar Cliente") and cli_elegido != "-- Seleccionar Cliente Guardado --":
      if supabase:
        try:
          supabase.table("clientes_taller").delete().eq(
              "nombre", cli_elegido
          ).execute()
          st.success(f"Cliente '{cli_elegido}' eliminado de la BD.")
          st.rerun()
        except Exception as ex:
          st.error(f"Error al eliminar cliente: {ex}")

  # Formulario del Cliente
  col1, col2, col3 = st.columns(3)
  with col1:
    nro_presupuesto = st.text_input("Número de Presupuesto", "135")
    fecha_presupuesto = st.date_input("Fecha")
  with col2:
    c_nom = st.text_input(
        "Cliente / Razón Social", value=st.session_state["cli_nombre"]
    )
    c_dir = st.text_input(
        "Dirección del Cliente", value=st.session_state["cli_dir"]
    )
  with col3:
    c_ciu = st.text_input(
        "Ciudad / C.P.", value=st.session_state["cli_ciudad"]
    )
    c_tel = st.text_input(
        "Teléfono del Cliente", value=st.session_state["cli_tel"]
    )

  col_abm_c1, col_abm_c2 = st.columns(2)
  with col_abm_c1:
    if st.button("💾 Guardar como Nuevo Cliente"):
      if not c_nom:
        st.warning("Escribí al menos el nombre del cliente.")
      elif supabase:
        try:
          supabase.table("clientes_taller").insert({
              "nombre": c_nom,
              "direccion": c_dir,
              "ciudad": c_ciu,
              "telefono": c_tel,
          }).execute()
          st.success(f"¡Cliente '{c_nom}' guardado en Supabase!")
          st.rerun()
        except Exception as err_c:
          st.error(f"Error al guardar cliente: {err_c}")

  with col_abm_c2:
    if st.button("✏️ Modificar Cliente Actual"):
      if not c_nom:
        st.warning("Seleccioná o escribí el cliente a modificar.")
      elif supabase:
        try:
          supabase.table("clientes_taller").update({
              "direccion": c_dir,
              "ciudad": c_ciu,
              "telefono": c_tel,
          }).eq("nombre", c_nom).execute()
          st.success(f"¡Cliente '{c_nom}' actualizado!")
          st.rerun()
        except Exception as err_u:
          st.error(f"Error al actualizar cliente: {err_u}")

  st.divider()

  # ==========================================
  # SECCIÓN 3: DETALLE DE ÍTEMS Y PLANTILLAS
  # ==========================================
  st.subheader("📦 Detalle de Repuestos y Servicios")

  if "items_actuales" not in st.session_state:
    st.session_state["items_actuales"] = [
        {"Cantidad": 1.0, "Código": "", "Descripción": "", "Unitario": 0.0}
    ]

  df_inicial = pd.DataFrame(st.session_state["items_actuales"])
  edited_df = st.data_editor(
      df_inicial,
      num_rows="dynamic",
      use_container_width=True,
      key="editor_items",
  )

  # Botón para Guardar la Tabla actual como Plantilla
  col_pl1, col_pl2 = st.columns([2, 1])
  with col_pl1:
    nombre_nueva_plantilla = st.text_input(
        "Nombre para guardar estos ítems como Plantilla",
        placeholder="Ej: Service Toyota Hilux",
    )
  with col_pl2:
    st.write("")
    st.write("")
    if st.button("📑 Guardar como Nueva Plantilla"):
      if not nombre_nueva_plantilla:
        st.warning("Escribí un nombre para la plantilla.")
      elif supabase:
        try:
          items_list = edited_df.to_dict(orient="records")
          supabase.table("presupuestos_plantillas").upsert(
              {
                  "nombre_plantilla": nombre_nueva_plantilla,
                  "detalles": items_list,
              },
              on_conflict=["nombre_plantilla"],
          ).execute()
          st.success(
              f"¡Plantilla '{nombre_nueva_plantilla}' guardada en Supabase!"
          )
          st.rerun()
        except Exception as ex_p:
          st.error(f"Error al guardar plantilla: {ex_p}")

  # Cálculos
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
    if not c_nom:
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
          "nombre": c_nom,
          "dir": c_dir,
          "ciudad": c_ciu,
          "tel": c_tel,
      }
      totales = {"neto": subtotal_neto, "iva": iva, "total": total_final}
      condiciones = {
          "validez": c_validez,
          "entrega": c_entrega,
          "pago": c_pago,
          "vendedor": c_vendedor,
          "obs": c_obs,
      }

      # Guardar presupuesto en Supabase
      if supabase:
        try:
          payload = {
              "nro_presupuesto": nro_presupuesto,
              "fecha": str(fecha_presupuesto),
              "cliente": c_nom,
              "cliente_dir": c_dir,
              "cliente_tel": c_tel,
              "total": float(total_final),
              "usuario": st.session_state.get("logged_user"),
              "detalles": edited_df.to_dict(orient="records"),
              "condiciones": condiciones,
          }
          supabase.table("presupuestos_taller").upsert(
              payload, on_conflict=["nro_presupuesto"]
          ).execute()
          st.success("¡Presupuesto guardado en el historial de Supabase!")
        except Exception as err_pr:
          st.error(f"Error al guardar presupuesto en BD: {err_pr}")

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
          file_name=f"Presupuesto_{nro_presupuesto}_{c_nom.replace(' ', '_')}.pdf",
          mime="application/pdf",
      )

  # ==========================================
  # SECCIÓN 4: HISTORIAL DE PRESUPUESTOS (ABM)
  # ==========================================
  with st.expander("📂 Historial de Presupuestos Emitidos (ABM)"):
    if presupuestos_db:
      df_pres_hist = pd.DataFrame(presupuestos_db)
      st.dataframe(
          df_pres_hist[
              ["nro_presupuesto", "fecha", "cliente", "total", "usuario"]
          ],
          use_container_width=True,
      )

      col_h1, col_h2 = st.columns(2)
      with col_h1:
        nro_a_cargar = st.selectbox(
            "Seleccionar Nro para Cargar / Editar",
            ["-- Elegir --"] + df_pres_hist["nro_presupuesto"].tolist(),
        )
        if (
            st.button("📂 Recargar Presupuesto en Pantalla")
            and nro_a_cargar != "-- Elegir --"
        ):
          p_obj = next(
              p
              for p in presupuestos_db
              if p["nro_presupuesto"] == nro_a_cargar
          )
          st.session_state["cli_nombre"] = p_obj.get("cliente", "")
          st.session_state["cli_dir"] = p_obj.get("cliente_dir", "")
          st.session_state["cli_tel"] = p_obj.get("cliente_tel", "")
          st.session_state["items_actuales"] = p_obj.get("detalles", [])
          st.success(f"Presupuesto N° {nro_a_cargar} cargado en el editor.")
          st.rerun()

      with col_h2:
        st.write("")
        st.write("")
        if (
            st.button("🗑️ Eliminar de la BD")
            and nro_a_cargar != "-- Elegir --"
        ):
          if supabase:
            try:
              supabase.table("presupuestos_taller").delete().eq(
                  "nro_presupuesto", nro_a_cargar
              ).execute()
              st.success(f"Presupuesto N° {nro_a_cargar} eliminado.")
              st.rerun()
            except Exception as ex_d:
              st.error(f"Error al eliminar: {ex_d}")
