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

# Configuración inicial de la página con icono de formulario/sistema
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


# --- GENERADOR DE PDF CON SOPORTE DE LOGO ---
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

  # Si hay logo en Base64, lo incrustamos en una tabla junto a los datos del taller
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

  # Datos del Presupuesto y Cliente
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

  # Tabla de Ítems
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

  # Totales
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

  # Condiciones Comerciales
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
  st.title("🛠️ Gestión Integral de Presupuestos - Taller")
  st.write(
      f"Usuario conectado: **{st.session_state.get('logged_user', '')}**"
  )

  # Menú Principal en Sidebar
  menu = st.sidebar.selectbox(
      "Menú de Operaciones",
      [
          "Nuevo Presupuesto",
          "Gestionar Plantillas",
          "ABM Logos",
          "Buscar / Modificar Presupuestos",
          "Clientes",
      ],
  )

  # Cargar Logo activo desde Supabase si existe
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

  # Configuración general del taller en sidebar
  with st.sidebar.expander("⚙️ Datos del Taller (Emisor)"):
    t_nombre = st.text_input("Nombre del Taller", "JOMAC COMERCIAL S.C.")
    t_email = st.text_input("E-mail", "ventas@jomac.com.ar")
    t_dir = st.text_input("Dirección", "JJ. Lastra 1120")
    t_ciudad = st.text_input("Ciudad", "Neuquén Capital")
    t_tel = st.text_input("Teléfono", "0299-4434271")
    t_cel = st.text_input("Celular", "2995328146")

  # ==========================================
  # 1. NUEVO PRESUPUESTO (CON PLANTILLAS)
  # ==========================================
  if menu == "Nuevo Presupuesto":
    st.subheader("📝 Crear Nuevo Presupuesto")

    # Selector de Plantillas
    plantilla_seleccionada = None
    if supabase:
      try:
        res_p = supabase.table("presupuestos_plantillas").select("*").execute()
        if res_p.data:
          nombres_plantillas = ["-- Ninguna (En blanco) --"] + [
              p["nombre_plantilla"] for p in res_p.data
          ]
          p_elegida = st.selectbox(
              "Cargar desde Plantilla Predeterminada", nombres_plantillas
          )
          if p_elegida != "-- Ninguna (En blanco) --":
            plantilla_seleccionada = next(
                p for p in res_p.data if p["nombre_plantilla"] == p_elegida
            )
      except:
        pass

    # Valores por defecto según plantilla o en blanco
    def_obs = (
        plantilla_seleccionada["observaciones_defecto"]
        if plantilla_seleccionada
        else "Precios sin IVA incluido."
    )
    def_pago = (
        plantilla_seleccionada["condiciones_pago"]
        if plantilla_seleccionada
        else "Efectivo / Transferencia"
    )
    def_detalles = (
        plantilla_seleccionada["detalles"]
        if plantilla_seleccionada
        and plantilla_seleccionada.get("detalles")
        else [{
            "Cantidad": 1.0,
            "Código": "",
            "Descripción": "",
            "Unitario": 0.0,
        }]
    )

    col1, col2, col3 = st.columns(3)
    with col1:
      nro_presupuesto = st.text_input("Número de Presupuesto", "25300")
      fecha_presupuesto = st.date_input("Fecha")
    with col2:
      cliente_nombre = st.text_input("Cliente / Razón Social")
      cliente_dir = st.text_input("Dirección del Cliente")
    with col3:
      cliente_ciudad = st.text_input("Ciudad / C.P.", "Neuquén (8300)")
      cliente_tel = st.text_input("Teléfono del Cliente")

    st.divider()
    st.subheader("Detalle de Repuestos y Servicios")

    df_inicial = pd.DataFrame(def_detalles)
    edited_df = st.data_editor(
        df_inicial, num_rows="dynamic", use_container_width=True, key="editor_p"
    )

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
      c_pago = st.text_input("Condiciones de pago", value=def_pago)
      c_vendedor = st.text_input("Vendedor / Mecánico", "Jomac")
      c_obs = st.text_area("Observaciones", value=def_obs)

    with col_tot:
      st.subheader("Totales")
      st.write(f"**NETO:** $ {subtotal_neto:,.2f}")
      st.write(f"**IVA (21%):** $ {iva:,.2f}")
      st.markdown(f"### **TOTAL: $ {total_final:,.2f}**")

    st.divider()

    if st.button("💾 Guardar y Generar PDF", type="primary"):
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
          except Exception as db_err:
            st.warning(f"Error al sincronizar con BD: {db_err}")

        pdf_buffer = generar_pdf(
            datos_empresa,
            datos_cliente,
            edited_df,
            totales,
            condiciones,
            logo_activo_b64,
        )
        st.download_button(
            label="📄 Descargar PDF del Presupuesto",
            data=pdf_buffer,
            file_name=(
                f"Presupuesto_{nro_presupuesto}_{cliente_nombre.replace(' ', '_')}.pdf"
            ),
            mime="application/pdf",
        )

  # ==========================================
  # 2. GESTIÓN DE PLANTILLAS (ABM DE PLANTILLAS)
  # ==========================================
  elif menu == "Gestionar Plantillas":
    st.subheader("📋 ABM de Plantillas de Presupuesto")
    st.write(
        "Acá podés crear plantillas predefinidas (como la de Service con sus"
        " filtros y repuestos) para cargarlas en un clic."
    )

    if supabase:
      try:
        res_all_p = supabase.table("presupuestos_plantillas").select("*").execute()
        if res_all_p.data:
          st.markdown("#### Plantillas Guardadas")
          st.dataframe(
              pd.DataFrame(res_all_p.data)[
                  ["nombre_plantilla", "condiciones_pago"]
              ],
              use_container_width=True,
          )
      except:
        pass

    with st.form("form_nueva_plantilla"):
      st.markdown("#### Crear / Registrar Nueva Plantilla")
      np_nombre = st.text_input(
          "Nombre de la Plantilla (ej: Plantilla Service Hilux)"
      )
      np_pago = st.text_input(
          "Condiciones de Pago por Defecto", "Efectivo / Transferencia"
      )
      np_obs = st.text_area(
          "Observaciones por Defecto", "Precios sujetos a variación."
      )

      st.write("Ítems precargados de la plantilla:")
      df_plantilla_base = pd.DataFrame([
          {
              "Cantidad": 1.0,
              "Código": "LX4368",
              "Descripción": "F AIR TOYOTA HILUX 2016 MAHLE",
              "Unitario": 47922.27,
          },
          {
              "Cantidad": 1.0,
              "Código": "OC988",
              "Descripción": "F ACEI TOYOTA HILUX OC988 MAHLE",
              "Unitario": 9024.34,
          },
      ])
      df_p_edit = st.data_editor(
          df_plantilla_base, num_rows="dynamic", use_container_width=True
      )

      btn_guardar_p = st.form_submit_button(
          "Guardar Plantilla en Base de Datos"
      )

      if btn_guardar_p and np_nombre and supabase:
        try:
          supabase.table("presupuestos_plantillas").upsert(
              {
                  "nombre_plantilla": np_nombre,
                  "condiciones_pago": np_pago,
                  "observaciones_defecto": np_obs,
                  "detalles": df_p_edit.to_dict(orient="records"),
              },
              on_conflict=["nombre_plantilla"],
          ).execute()
          st.success(
              f"¡Plantilla '{np_nombre}' guardada con éxito en Supabase!"
          )
          st.rerun()
        except Exception as e:
          st.error(f"Error al guardar plantilla: {e}")

  # ==========================================
  # 3. ABM LOGOS (GESTIÓN DE IMÁGENES)
  # ==========================================
  elif menu == "ABM Logos":
    st.subheader("🖼️ ABM y Gestión del Logo Institucional")
    st.write(
        "Subí el logo de tu taller. Se almacenará en la base de datos y se"
        " usará automáticamente en los PDFs."
    )

    if logo_activo_b64:
      st.markdown("#### Logo Actual en Uso:")
      st.image(
          base64.b64decode(logo_activo_b64), width=200, caption="Logo Activo"
      )
    else:
      st.info("No hay ningún logo activo cargado todavía.")

    st.divider()
    archivo_logo = st.file_uploader(
        "Seleccionar archivo de imagen (PNG / JPG)", type=["png", "jpg", "jpeg"]
    )

    if archivo_logo and st.button("Guardar y Activar Logo", type="primary"):
      bytes_img = archivo_logo.read()
      b64_str = base64.b64encode(bytes_img).decode("utf-8")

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
          st.success("¡Logo actualizado y guardado en la base de datos!")
          st.rerun()
        except Exception as e:
          st.error(f"Error al guardar el logo en Supabase: {e}")

  # ==========================================
  # 4. BUSCAR / MODIFICAR PRESUPUESTOS
  # ==========================================
  elif menu == "Buscar / Modificar Presupuestos":
    st.subheader("🔍 Consultar y Editar Presupuestos Emitidos")

    if supabase:
      try:
        res_pres = (
            supabase.table("presupuestos_taller")
            .select("*")
            .order("fecha", desc=True)
            .execute()
        )
        if res_pres.data:
          df_hist = pd.DataFrame(res_pres.data)
          st.dataframe(
              df_hist[
                  ["nro_presupuesto", "fecha", "cliente", "total", "usuario"]
              ],
              use_container_width=True,
          )

          nro_sel = st.selectbox(
              "Seleccioná Nro de Presupuesto para Editar",
              df_hist["nro_presupuesto"].tolist(),
          )
          if nro_sel:
            reg = next(
                item for item in res_pres.data if item["nro_presupuesto"] == nro_sel
            )
            with st.form("form_edit_pres"):
              e_cli = st.text_input("Cliente", value=reg["cliente"])
              e_tot = st.number_input("Total ($)", value=float(reg["total"]))
              detalles_previos = pd.DataFrame(reg.get("detalles", []))
              e_dets = st.data_editor(
                  detalles_previos, use_container_width=True
              )

              if st.form_submit_button("Actualizar Presupuesto"):
                supabase.table("presupuestos_taller").update({
                    "cliente": e_cli,
                    "total": e_tot,
                    "detalles": e_dets.to_dict(orient="records"),
                }).eq("nro_presupuesto", nro_sel).execute()
                st.success("¡Actualizado con éxito!")
                st.rerun()
      except Exception as ex:
        st.error(f"Error cargando historial: {ex}")

  # ==========================================
  # 5. CLIENTES
  # ==========================================
  elif menu == "Clientes":
    st.subheader("📇 Directorio de Clientes")
    if supabase:
      try:
        res_c = supabase.table("clientes_taller").select("*").execute()
        if res_c.data:
          st.dataframe(pd.DataFrame(res_c.data), use_container_width=True)
      except:
        pass

    with st.form("form_cliente"):
      nc_nom = st.text_input("Nombre / Razón Social")
      nc_dir = st.text_input("Dirección")
      nc_tel = st.text_input("Teléfono")
      if st.form_submit_button("Guardar Cliente") and nc_nom and supabase:
        supabase.table("clientes_taller").insert({
            "nombre": nc_nom,
            "direccion": nc_dir,
            "telefono": nc_tel,
        }).execute()
        st.success("¡Cliente guardado!")
        st.rerun()
