import io
import os
from datetime import datetime
import pandas as pd
import streamlit as st
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

try:
  from supabase import create_client
except ImportError:
  create_client = None

st.set_page_config(
    page_title="Gestión de Presupuestos - Taller", page_icon="🛠️", layout="wide"
)

# --- CONFIGURACIÓN DE SUPABASE ---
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
          "<h2 style='text-align: center;'>🛠️ Taller Dashboard</h2>",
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
    datos_empresa, datos_cliente, df_items, totales, condiciones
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
      spaceAfter=6,
  )
  normal_estilo = ParagraphStyle(
      "NormalEstilo", parent=styles["Normal"], fontSize=10, leading=14
  )
  bold_estilo = ParagraphStyle(
      "BoldEstilo",
      parent=styles["Normal"],
      fontName="Helvetica-Bold",
      fontSize=10,
      leading=14,
  )

  elements.append(
      Paragraph(f"<b>{datos_empresa['nombre']}</b>", titulo_estilo)
  )
  elements.append(
      Paragraph(f"E-mail: {datos_empresa['email']}", normal_estilo)
  )
  elements.append(
      Paragraph(
          f"Dirección: {datos_empresa['direccion']} - Ciudad:"
          f" {datos_empresa['ciudad']}",
          normal_estilo,
      )
  )
  elements.append(
      Paragraph(
          f"Tel/Cel: {datos_empresa['telefono']} / {datos_empresa['celular']}",
          normal_estilo,
      )
  )
  elements.append(Spacer(1, 15))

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
          ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
      ])
  )
  elements.append(t_header)
  elements.append(Spacer(1, 15))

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

  t_items = Table(table_data, colWidths=[35, 55, 65, 205, 75, 65])
  t_items.setStyle(
      TableStyle([
          ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#2D3748")),
          ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
          ("ALIGN", (0, 0), (-1, -1), "CENTER"),
          ("ALIGN", (3, 1), (3, -1), "LEFT"),
          ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
          ("FONTSIZE", (0, 0), (-1, 0), 9),
          ("BOTTOMPADDING", (0, 0), (-1, 0), 6),
          ("BACKGROUND", (0, 1), (-1, -1), colors.HexColor("#F7FAFC")),
          ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E0")),
          ("FONTSIZE", (0, 1), (-1, -1), 9),
      ])
  )
  elements.append(t_items)
  elements.append(Spacer(1, 15))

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
  elements.append(Spacer(1, 15))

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


# --- FLUJO PRINCIPAL CON ABM ---
if check_password():
  st.title("🛠️ Gestión Integral de Presupuestos - Taller")
  st.write(
      f"Usuario conectado: **{st.session_state.get('logged_user', '')}**"
  )

  # Menú de Navegación lateral para el ABM
  menu = st.sidebar.selectbox(
      "Menú de Operaciones",
      ["Nuevo Presupuesto", "Buscar / Modificar Presupuestos (ABM)", "Clientes"],
  )

  # Configuración general del taller en sidebar
  with st.sidebar.expander("⚙️ Datos del Taller (Emisor)"):
    t_nombre = st.text_input("Nombre del Taller", "TÉCNICA MECÁNICA H & F")
    t_email = st.text_input("E-mail", "tallermecanica@ejemplo.com")
    t_dir = st.text_input("Dirección", "Río Negro 475")
    t_ciudad = st.text_input("Ciudad", "Neuquén")
    t_tel = st.text_input("Teléfono", "2994434271")
    t_cel = st.text_input("Celular", "2995328146")

  # ==========================================
  # 1. NUEVO PRESUPUESTO
  # ==========================================
  if menu == "Nuevo Presupuesto":
    st.subheader("📝 Crear Nuevo Presupuesto")

    col1, col2, col3 = st.columns(3)
    with col1:
      nro_presupuesto = st.text_input("Número de Presupuesto", "25301")
      fecha_presupuesto = st.date_input("Fecha")
    with col2:
      cliente_nombre = st.text_input("Cliente / Razón Social")
      cliente_dir = st.text_input("Dirección del Cliente")
    with col3:
      cliente_ciudad = st.text_input("Ciudad / C.P.", "Neuquén (8300)")
      cliente_tel = st.text_input("Teléfono del Cliente")

    st.divider()
    st.subheader("Detalle de Repuestos y Servicios")

    if "df_items" not in st.session_state:
      st.session_state.df_items = pd.DataFrame([
          {
              "Cantidad": 1.0,
              "Código": "",
              "Descripción": "",
              "Unitario": 0.0,
          }
      ])

    edited_df = st.data_editor(
        st.session_state.df_items,
        num_rows="dynamic",
        use_container_width=True,
        key="editor_nuevo",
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
      c_pago = st.text_input("Condiciones de pago", "Cuenta corriente a 20 días")
      c_vendedor = st.text_input("Vendedor / Mecánico", "Hernán")
      c_obs = st.text_area("Observaciones", "Precios sin IVA incluido.")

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
            "fecha": fecha_presupuesto.strftime("%d/%m/%Y"),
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

        # Guardar en Supabase (tabla: presupuestos_taller)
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
            st.success("¡Presupuesto almacenado con éxito en Supabase!")
          except Exception as db_err:
            st.warning(
                "Aviso BD: No se pudo sincronizar con Supabase ("
                f"{db_err}). Igual podés descargar el PDF."
            )

        pdf_buffer = generar_pdf(
            datos_empresa, datos_cliente, edited_df, totales, condiciones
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
  # 2. BUSCAR / MODIFICAR (ABM - EDITAR / ELIMINAR)
  # ==========================================
  elif menu == "Buscar / Modificar Presupuestos (ABM)":
    st.subheader("🔍 Gestión y Modificación de Presupuestos Guardados")

    if not supabase:
      st.warning(
          "Se requiere conexión a Supabase activa para listar y modificar los"
          " registros guardados."
      )
    else:
      try:
        response = (
            supabase.table("presupuestos_taller")
            .select("*")
            .order("fecha", desc=True)
            .execute()
        )
        data = response.data

        if not data:
          st.info("No hay presupuestos cargados todavía.")
        else:
          df_presupuestos = pd.DataFrame(data)
          st.dataframe(
              df_presupuestos[
                  ["nro_presupuesto", "fecha", "cliente", "total", "usuario"]
              ],
              use_container_width=True,
          )

          nro_a_editar = st.selectbox(
              "Seleccioná el Nro de Presupuesto a Modificar o Consultar",
              df_presupuestos["nro_presupuesto"].tolist(),
          )

          if nro_a_editar:
            registro = next(
                item
                for item in data
                if item["nro_presupuesto"] == nro_a_editar
            )

            st.markdown(f"### Editando Presupuesto Nro: {nro_a_editar}")
            with st.form("edit_form"):
              e_cliente = st.text_input("Cliente", value=registro["cliente"])
              e_tel = st.text_input(
                  "Teléfono", value=registro.get("cliente_tel", "")
              )
              e_total = st.number_input(
                  "Total ($)", value=float(registro["total"])
              )

              # Cargamos el detalle guardado en JSON
              detalles_guardados = pd.DataFrame(registro.get("detalles", []))
              st.write("Ítems del Presupuesto:")
              e_detalles_ed = st.data_editor(
                  detalles_guardados, use_container_width=True
              )

              col_upd, col_del = st.columns(2)
              actualizar = col_upd.form_submit_button(
                  "Actualizar Presupuesto", type="primary"
              )
              eliminar = col_del.form_submit_button("Eliminar Registro")

              if actualizar:
                supabase.table("presupuestos_taller").update({
                    "cliente": e_cliente,
                    "cliente_tel": e_tel,
                    "total": e_total,
                    "detalles": e_detalles_ed.to_dict(orient="records"),
                }).eq("nro_presupuesto", nro_a_editar).execute()
                st.success(
                    f"¡Presupuesto {nro_a_editar} actualizado correctamente!"
                )
                st.rerun()

              if eliminar:
                supabase.table("presupuestos_taller").delete().eq(
                    "nro_presupuesto", nro_a_editar
                ).execute()
                st.warning(
                    f"¡Presupuesto {nro_a_editar} eliminado de la base de"
                    " datos!"
                )
                st.rerun()

      except Exception as e:
        st.error(f"Error al conectar con la tabla en Supabase: {e}")

  # ==========================================
  # 3. GESTIÓN DE CLIENTES
  # ==========================================
  elif menu == "Clientes":
    st.subheader("📇 Directorio de Clientes Frecuentes")
    st.write(
        "Acá podés visualizar y registrar los datos de los clientes para no"
        " tener que tipearlos a mano cada vez."
    )

    if supabase:
      try:
        res_cli = supabase.table("clientes_taller").select("*").execute()
        if res_cli.data:
          st.dataframe(pd.DataFrame(res_cli.data), use_container_width=True)
      except:
        pass

    with st.form("nuevo_cliente"):
      st.markdown("#### Registrar Nuevo Cliente")
      nc_nombre = st.text_input("Nombre / Razón Social")
      nc_dir = st.text_input("Dirección")
      nc_tel = st.text_input("Teléfono de Contacto")
      nc_submit = st.form_submit_button("Guardar Cliente")

      if nc_submit and nc_nombre and supabase:
        try:
          supabase.table("clientes_taller").insert({
              "nombre": nc_nombre,
              "direccion": nc_dir,
              "telefono": nc_tel,
          }).execute()
          st.success("¡Cliente guardado con éxito!")
        except Exception as err:
          st.error(f"Error al guardar cliente: {err}")
