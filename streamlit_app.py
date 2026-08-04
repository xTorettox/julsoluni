import base64
import io
import os
from datetime import datetime
import pandas as pd
from PIL import Image as PILImage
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
    page_title="Gestión de Presupuestos - Universal Servicios",
    page_icon="📋",
    layout="wide",
)

# --- CONEXIÓN SUPABASE ---
SUPABASE_URL = st.secrets.get("SUPABASE_URL") or st.secrets.get(
    "passwords", {}
).get("SUPABASE_URL", "")
SUPABASE_KEY = st.secrets.get("SUPABASE_KEY") or st.secrets.get(
    "passwords", {}
).get("SUPABASE_KEY", "")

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


# --- GENERADOR DE PDF ---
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

      pil_img = PILImage.open(img_buffer)
      orig_w, orig_h = pil_img.size

      max_w = 180.0
      max_h = 65.0

      ratio = min(max_w / orig_w, max_h / orig_h)
      new_w = orig_w * ratio
      new_h = orig_h * ratio

      img_buffer.seek(0)
      logo_rl = RLImage(img_buffer, width=new_w, height=new_h)
      logo_rl.hAlign = "LEFT"

      elements.append(logo_rl)
      elements.append(Spacer(1, 8))
    except Exception:
      elements.append(
          Paragraph(f"<b>{datos_empresa['nombre']}</b>", titulo_estilo)
      )
  else:
    elements.append(
        Paragraph(f"<b>{datos_empresa['nombre']}</b>", titulo_estilo)
    )

  info_taller_text = f"""
    <b>{datos_empresa['nombre']}</b><br/>
    <b>E-mail:</b> {datos_empresa['email']} | <b>Dirección:</b> {datos_empresa['direccion']} - {datos_empresa['ciudad']}<br/>
    <b>Tel/Cel:</b> {datos_empresa['telefono']} / {datos_empresa['celular']}
    """
  elements.append(Paragraph(info_taller_text, normal_estilo))
  elements.append(Spacer(1, 14))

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


# --- INICIALIZAR ESTADOS CLAVE ---
if "cli_nom_key" not in st.session_state:
  st.session_state.cli_nom_key = ""
  st.session_state.cli_dir_key = ""
  st.session_state.cli_ciu_key = "Neuquén (8300)"
  st.session_state.cli_tel_key = ""

if "obs_key" not in st.session_state:
  st.session_state.obs_key = "Precios sin IVA incluido."
if "pago_key" not in st.session_state:
  st.session_state.pago_key = "Cuenta corriente / Transferencia"

# --- FLUJO PRINCIPAL ---
if check_password():
  st.title("🛠️ Generador y Gestión Integral - Taller")

  if not supabase:
    st.error(
        "❌ No hay conexión con Supabase. Revisá las credenciales en"
        " secrets.toml"
    )

  with st.sidebar:
    st.header("Datos del Taller")
    t_nombre = st.text_input("Nombre del Taller", "Universal Servicios y Logística")
    t_email = st.text_input("E-mail", "julio.solari@universalservicios.com.ar")
    t_dir = st.text_input("Dirección", "Edelman 174")
    t_ciudad = st.text_input("Ciudad", "Neuquén Capital")
    t_tel = st.text_input("Teléfono", "+54 9 299 555-0177")
    t_cel = st.text_input("Celular", "+54 9 299 555-0177")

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

  clientes_db = []
  plantillas_db = []
  presupuestos_db = []

  if supabase:
    try:
      res_c = supabase.table("clientes_taller").select("*").execute()
      clientes_db = res_c.data if res_c.data else []
    except Exception as e:
      pass

    try:
      res_p = supabase.table("presupuestos_plantillas").select("*").execute()
      plantillas_db = res_p.data if res_p.data else []
    except Exception as e:
      pass

    try:
      res_pr = (
          supabase.table("presupuestos_taller")
          .select("*")
          .order("created_at", desc=True)
          .execute()
      )
      presupuestos_db = res_pr.data if res_pr.data else []
    except Exception as e:
      pass

  st.subheader("📄 Identificación del Presupuesto")
  siguiente_nro = 136
  if presupuestos_db:
    numeros = [
        int(p["nro_presupuesto"])
        for p in presupuestos_db
        if str(p.get("nro_presupuesto", "")).isdigit()
    ]
    if numeros:
      max_nro = max(numeros)
      if max_nro >= 135:
        siguiente_nro = max_nro + 1

  if "version_actual" not in st.session_state:
    st.session_state["version_actual"] = 0

  if "nro_presupuesto_val" not in st.session_state:
    st.session_state["nro_presupuesto_val"] = str(siguiente_nro)

  col_pres1, col_pres2, col_pres3 = st.columns(3)
  with col_pres1:
    nro_presupuesto = st.text_input(
        "Número de Presupuesto", value=st.session_state["nro_presupuesto_val"]
    )
  with col_pres2:
    fecha_presupuesto = st.date_input("Fecha")
  with col_pres3:
    v_curr = st.session_state.get("version_actual", 0)
    st.markdown(f"**Versión Actual:** `v{v_curr}`")

  st.divider()

  # ==========================================
  # SECCIÓN PLANTILLAS
  # ==========================================
  st.subheader("⚡ Cargar Plantilla")
  col_p1, col_p2, col_p3 = st.columns([3, 1, 1])

  with col_p1:
    nombres_p = ["-- Ninguna (Presupuesto en blanco) --"] + [
        p["nombre_plantilla"] for p in plantillas_db
    ]
    p_elegida = st.selectbox("Seleccionar Plantilla Predeterminada", nombres_p)

  with col_p2:
    st.write("")
    st.write("")
    if (
        st.button("📂 Cargar Plantilla")
        and p_elegida != "-- Ninguna (Presupuesto en blanco) --"
    ):
      plantilla_seleccionada = next(
          p for p in plantillas_db if p["nombre_plantilla"] == p_elegida
      )
      
      # Cargamos ítems
      st.session_state["items_actuales"] = plantilla_seleccionada.get(
          "detalles", []
      )
      
      # Concatenamos observaciones nuevas sin pisar todo
      obs_plantilla = plantilla_seleccionada.get("observaciones_defecto", "")
      obs_actual = st.session_state.get("obs_key", "")
      if obs_plantilla and obs_plantilla not in obs_actual:
          st.session_state.obs_key = f"{obs_actual}\n{obs_plantilla}".strip()
          
      # Cargamos la condición de pago de la plantilla
      pago_plantilla = plantilla_seleccionada.get("condiciones_pago", "")
      if pago_plantilla:
          st.session_state.pago_key = pago_plantilla
          
      st.success(f"¡Plantilla '{p_elegida}' cargada!")

  with col_p3:
    st.write("")
    st.write("")
    if (
        st.button("🗑️ Eliminar Plantilla")
        and p_elegida != "-- Ninguna (Presupuesto en blanco) --"
    ):
      if supabase:
        supabase.table("presupuestos_plantillas").delete().eq(
            "nombre_plantilla", p_elegida
        ).execute()
        st.success(f"Plantilla '{p_elegida}' eliminada.")
        st.rerun()

  st.divider()

  # ==========================================
  # SECCIÓN CLIENTES (USANDO KEYS)
  # ==========================================
  st.subheader("👤 Datos del Cliente")

  col_cli_sel, col_cli_btn1, col_cli_btn2 = st.columns([3, 1, 1])

  with col_cli_sel:
    nombres_cli = ["-- Seleccionar Cliente Guardado --"] + [
        c["nombre"] for c in clientes_db
    ]
    cli_elegido = st.selectbox("Buscar en Agenda de Clientes", nombres_cli)

  with col_cli_btn1:
    st.write("")
    st.write("")
    if (
        st.button("📂 Cargar Datos")
        and cli_elegido != "-- Seleccionar Cliente Guardado --"
    ):
      c_obj = next(c for c in clientes_db if c["nombre"] == cli_elegido)
      # Al usar las session_state keys ligadas a los inputs, se fuerzan los updates reales
      st.session_state.cli_nom_key = c_obj.get("nombre", "")
      st.session_state.cli_dir_key = c_obj.get("direccion", "")
      st.session_state.cli_ciu_key = c_obj.get("ciudad", "Neuquén (8300)")
      st.session_state.cli_tel_key = c_obj.get("telefono", "")
      st.success(f"Datos de '{cli_elegido}' cargados.")

  with col_cli_btn2:
    st.write("")
    st.write("")
    if (
        st.button("🗑️ Eliminar Cliente")
        and cli_elegido != "-- Seleccionar Cliente Guardado --"
    ):
      if supabase:
        supabase.table("clientes_taller").delete().eq(
            "nombre", cli_elegido
        ).execute()
        st.success(f"Cliente '{cli_elegido}' eliminado de la BD.")
        st.rerun()

  col_c1, col_c2 = st.columns(2)
  with col_c1:
    c_nom = st.text_input("Cliente / Razón Social", key="cli_nom_key")
    c_dir = st.text_input("Dirección del Cliente", key="cli_dir_key")
  with col_c2:
    c_tel = st.text_input("Teléfono del Cliente", key="cli_tel_key")
    c_ciu = st.text_input("Ciudad / C.P.", key="cli_ciu_key")

  col_abm_c1, col_abm_c2 = st.columns(2)
  with col_abm_c1:
    if st.button("💾 Guardar como Nuevo Cliente"):
      if not c_nom:
        st.warning("Escribí al menos el nombre del cliente.")
      elif supabase:
        supabase.table("clientes_taller").insert({
            "nombre": c_nom,
            "direccion": c_dir,
            "ciudad": c_ciu,
            "telefono": c_tel,
        }).execute()
        st.success(f"¡Cliente '{c_nom}' guardado en Supabase!")
        st.rerun()

  with col_abm_c2:
    if st.button("✏️ Modificar Cliente Actual"):
      if not c_nom:
        st.warning("Seleccioná o escribí el cliente a modificar.")
      elif supabase:
        supabase.table("clientes_taller").update({
            "direccion": c_dir,
            "ciudad": c_ciu,
            "telefono": c_tel,
        }).eq("nombre", c_nom).execute()
        st.success(f"¡Cliente '{c_nom}' actualizado!")
        st.rerun()

  st.divider()

  # ==========================================
  # SECCIÓN ÍTEMS Y GUARDADO DE PLANTILLA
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

  # Cálculos de la tabla para los totales
  if not edited_df.empty and "Cantidad" in edited_df.columns:
    edited_df["Importe"] = edited_df["Cantidad"].astype(float) * edited_df[
        "Unitario"
    ].astype(float)
    subtotal_neto = edited_df["Importe"].sum()
  else:
    subtotal_neto = 0.0

  iva = subtotal_neto * 0.21
  total_final = subtotal_neto + iva

  # --- CONDICIONES COMERCIALES (CON KEYS) ---
  st.markdown("---")
  col_cond, col_tot = st.columns([2, 1])

  with col_cond:
    st.subheader("Condiciones Comerciales")
    c_validez = st.text_input("Mantenimiento de la oferta", "7 días")
    c_entrega = st.text_input("Plazo de entrega", "Inmediata")
    c_pago = st.text_input("Condiciones de pago", key="pago_key")
    c_vendedor = st.text_input("Vendedor / Mecánico", "Julio Solari")
    c_obs = st.text_area("Observaciones", key="obs_key")

  with col_tot:
    st.subheader("Totales")
    st.write(f"**NETO:** $ {subtotal_neto:,.2f}")
    st.write(f"**IVA (21%):** $ {iva:,.2f}")
    st.markdown(f"### **TOTAL: $ {total_final:,.2f}**")

  # --- BOTÓN PARA GUARDAR COMO PLANTILLA (SUMANDO OBS Y PAGO) ---
  st.write("")
  col_pl1, col_pl2 = st.columns([2, 1])
  with col_pl1:
    nombre_nueva_plantilla = st.text_input(
        "Nombre para guardar estos ítems y condiciones como Plantilla",
        placeholder="Ej: Service Toyota Hilux",
    )
  with col_pl2:
    st.write("")
    st.write("")
    if st.button("📑 Guardar como Nueva Plantilla"):
      if not nombre_nueva_plantilla:
        st.warning("Escribí un nombre para la plantilla.")
      elif supabase:
        items_list = edited_df.to_dict(orient="records")
        supabase.table("presupuestos_plantillas").upsert(
            {
                "nombre_plantilla": nombre_nueva_plantilla,
                "detalles": items_list,
                "observaciones_defecto": st.session_state.obs_key,
                "condiciones_pago": st.session_state.pago_key
            },
            on_conflict=["nombre_plantilla"],
        ).execute()
        st.success(f"¡Plantilla '{nombre_nueva_plantilla}' guardada!")
        st.rerun()

  st.divider()

  if st.button("📄 Generar y Descargar PDF del Presupuesto", type="primary"):
    if not c_nom:
      st.warning("¡Falta ingresar el nombre del cliente!")
    else:
      v_actual = st.session_state.get("version_actual", 0)
      es_edit = st.session_state.get("es_edicion", False)
      existe_en_db = any(
          p["nro_presupuesto"] == nro_presupuesto for p in presupuestos_db
      )

      if es_edit or existe_en_db:
        version_final = v_actual + 1
      else:
        version_final = 0

      st.session_state["version_actual"] = version_final
      st.session_state["es_edicion"] = True

      datos_empresa = {
          "nombre": t_nombre,
          "email": t_email,
          "direccion": t_dir,
          "ciudad": t_ciudad,
          "telefono": t_tel,
          "celular": t_cel,
          "nro": nro_presupuesto,
          "version": version_final,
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

      if supabase:
        payload = {
            "nro_presupuesto": nro_presupuesto,
            "version": version_final,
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

      pdf_buffer = generar_pdf(
          datos_empresa,
          datos_cliente,
          edited_df,
          totales,
          condiciones,
          logo_activo_b64,
      )
      st.download_button(
          label=f"📥 Descargar PDF (v{version_final})",
          data=pdf_buffer,
          file_name=(
              f"Presupuesto_{nro_presupuesto}_v{version_final}_{c_nom.replace(' ', '_')}.pdf"
          ),
          mime="application/pdf",
      )

  # ==========================================
  # HISTORIAL DE PRESUPUESTOS (ABM)
  # ==========================================
  with st.expander("📂 Historial de Presupuestos Emitidos (ABM)"):
    if presupuestos_db:
      df_pres_hist = pd.DataFrame(presupuestos_db)
      columnas_mostrar = [
          c
          for c in [
              "nro_presupuesto",
              "version",
              "fecha",
              "cliente",
              "total",
              "usuario",
          ]
          if c in df_pres_hist.columns
      ]
      st.dataframe(df_pres_hist[columnas_mostrar], use_container_width=True)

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
          st.session_state["nro_presupuesto_val"] = str(
              p_obj.get("nro_presupuesto", "")
          )
          
          # Actualizar Clientes y Condiciones vía keys
          st.session_state.cli_nom_key = p_obj.get("cliente", "")
          st.session_state.cli_dir_key = p_obj.get("cliente_dir", "")
          st.session_state.cli_tel_key = p_obj.get("cliente_tel", "")
          
          cond = p_obj.get("condiciones", {})
          if cond:
              st.session_state.obs_key = cond.get("obs", "")
              st.session_state.pago_key = cond.get("pago", "")
          
          st.session_state["items_actuales"] = p_obj.get("detalles", [])
          st.session_state["version_actual"] = int(p_obj.get("version", 0))
          st.session_state["es_edicion"] = True
          
          st.success(
              f"Presupuesto N° {nro_a_cargar}"
              f" (v{st.session_state['version_actual']}) cargado."
          )
          st.rerun()

      with col_h2:
        st.write("")
        st.write("")
        if (
            st.button("🗑️ Eliminar de la BD")
            and nro_a_cargar != "-- Elegir --"
        ):
          if supabase:
            supabase.table("presupuestos_taller").delete().eq(
                "nro_presupuesto", nro_a_cargar
            ).execute()
            st.success(f"Presupuesto N° {nro_a_cargar} eliminado.")
            st.rerun()
