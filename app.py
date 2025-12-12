import streamlit as st
from PIL import Image, ImageDraw, ImageFont
from fpdf import FPDF
from pypdf import PdfReader, PdfWriter
import io
import os
import fitz  # PyMuPDF
from streamlit_sortables import sort_items
import base64

# --- CONFIGURACIÓN DE CATEGORÍAS ---
MAPA_CATEGORIAS = {
    "BUZOS Y SHORTS": "BUZOS",
    "POLERAS": "POLERAS",
    "CONJUNTOS": "CONJUNTOS",
    "POLOS": "POLOS"
}
LISTA_CATS = list(MAPA_CATEGORIAS.keys())

# --- GESTIÓN DE ESTADO ---
if 'paginas_catalogo' not in st.session_state: st.session_state.paginas_catalogo = [] 
if 'lote_temporal' not in st.session_state: st.session_state.lote_temporal = []
if 'master_cargado' not in st.session_state: st.session_state.master_cargado = False
if 'edit_index' not in st.session_state: st.session_state.edit_index = None 
if 'uploader_key' not in st.session_state: st.session_state.uploader_key = 0
if 'form_reset_trigger' not in st.session_state: st.session_state.form_reset_trigger = 0
if 'datos_copiados' not in st.session_state: st.session_state.datos_copiados = None
if 'vista_actual' not in st.session_state: st.session_state.vista_actual = "🎨 Creador de Hojas"

# --- FUNCIONES ---
def formatear_lista_con_y(lista):
    if not lista: return ""
    if len(lista) == 1: return lista[0]
    orden = ["XS", "S", "M", "L", "XL", "XXL", "3XL"]
    lista.sort(key=lambda x: orden.index(x) if x in orden else 99)
    return ", ".join(lista[:-1]) + " y " + lista[-1]

def img_to_base64(img):
    buffered = io.BytesIO()
    img.save(buffered, format="PNG")
    return base64.b64encode(buffered.getvalue()).decode()

def cargar_master():
    nombre_master = "catalogo_master.pdf"
    if os.path.exists(nombre_master):
        doc = fitz.open(nombre_master)
        nuevas_paginas = []
        seccion_actual = "PORTADA"
        
        for i, page in enumerate(doc):
            pix = page.get_pixmap(matrix=fitz.Matrix(0.3, 0.3))
            img_data = pix.tobytes("png")
            preview_img = Image.open(io.BytesIO(img_data))
            
            # DETECCIÓN DE SECCIONES (SOLO SI TIENE LA PALABRA "SECCIÓN:")
            texto_pag = page.get_text("text").upper().strip()
            es_separador = False
            
            if "SECCIÓN:" in texto_pag or "SECCION:" in texto_pag:
                # Evitar confundir con el índice
                if "ÍNDICE" not in texto_pag and "INDICE" not in texto_pag:
                    for cat, keyword in MAPA_CATEGORIAS.items():
                        if keyword in texto_pag:
                            seccion_actual = cat
                            es_separador = True
                            break
            
            # Nombre limpio para el sistema
            nombre_display = f"Pág {i+1}"
            if es_separador: nombre_display = f"📂 {seccion_actual}"

            nuevas_paginas.append({
                "id": f"M_{i}", 
                "tipo": "master", 
                "origen_idx": i,
                "preview": preview_img, 
                "nombre": nombre_display,
                "es_separador": es_separador, 
                "seccion": seccion_actual,
                "raw_data": {}
            })
        
        existentes = [p for p in st.session_state.paginas_catalogo if p["tipo"] == "nueva"]
        st.session_state.paginas_catalogo = nuevas_paginas + existentes
        st.session_state.master_cargado = True

def insertar_inteligente(items_a_insertar):
    lista_actual = st.session_state.paginas_catalogo
    for nuevo_item in items_a_insertar:
        cat_destino = nuevo_item.get("categoria", "VARIOS")
        idx_destino = len(lista_actual)
        
        idx_inicio = -1
        # 1. Buscar inicio sección
        for i, pag in enumerate(lista_actual):
            if pag.get("es_separador") and pag.get("seccion") == cat_destino:
                idx_inicio = i
                break
        
        if idx_inicio == -1:
            lista_actual.append(nuevo_item)
            continue
            
        # 2. Buscar fin sección
        for j in range(idx_inicio + 1, len(lista_actual)):
            if lista_actual[j].get("es_separador"):
                idx_destino = j
                break
        else:
            idx_destino = len(lista_actual)
        
        lista_actual.insert(idx_destino, nuevo_item)
    st.session_state.paginas_catalogo = lista_actual

# --- CONFIGURACIÓN CSS ---
st.set_page_config(page_title="Gritt Studio V45", layout="wide")
st.markdown("""
    <style>
    .stApp {background-color: #0e1117;}
    
    /* ESTILOS PARA LA BARRA DE ARRASTRE (TEXTO LIMPIO) */
    div[data-testid="stVerticalBlock"] > div > div > div > div {
        display: flex !important; flex-wrap: wrap !important; gap: 6px !important; justify-content: center !important;
    }
    div[draggable="true"] {
        border: 1px solid #444; border-radius: 4px; background-color: #262730; 
        color: #eee; font-size: 11px; padding: 6px 12px; margin: 3px; width: auto !important;
        text-align: center; cursor: grab; box-shadow: 0 1px 3px rgba(0,0,0,0.3);
    }
    div[draggable="true"]:hover {
        border-color: #FF4B4B; color: #fff;
    }

    /* MESA DE LUZ (GRID 8) */
    div[data-testid="column"] {
        border: 1px solid #333; border-radius: 6px; padding: 4px; background-color: #161a24; text-align: center;
    }
    .stButton button { width: 100%; padding: 0px !important; font-size: 10px !important; min-height: 20px !important; }
    </style>
    """, unsafe_allow_html=True)

# --- SIDEBAR ---
with st.sidebar:
    st.title("GRITT STUDIO")
    st.markdown("---")
    modo = st.radio("Ir a:", ["🎨 Creador de Hojas", "🗂️ Organizador Master"], index=0 if st.session_state.vista_actual == "🎨 Creador de Hojas" else 1)
    if modo != st.session_state.vista_actual:
        st.session_state.vista_actual = modo
        st.rerun()
    st.markdown("---")
    target_page = st.number_input("Link Botón Rojo (Pág):", min_value=1, value=2)
    
    if st.button("🔄 Recargar Master"):
        st.session_state.paginas_catalogo = []; st.session_state.master_cargado = False; st.rerun()

if not st.session_state.master_cargado: cargar_master()

# ==============================================================================
# VISTA 1: CREADOR (INTACTO - NO TOCAR)
# ==============================================================================
if st.session_state.vista_actual == "🎨 Creador de Hojas":
    st.subheader("Fábrica de Productos")
    c_inputs, c_preview, c_batch = st.columns([1, 1.2, 1])

    datos = {"nombre": "Prenda", "p_reg": "", "t_reg": [], "p_xl": "", "t_xl": [], "mat": "Algodón 30/1", "cat": LISTA_CATS[0]}
    if st.session_state.edit_index is not None:
        try: idx = st.session_state.edit_index; datos = st.session_state.lote_temporal[idx]["raw_data"]
        except: st.session_state.edit_index = None

    with c_inputs:
        st.markdown("#### 1. Datos")
        if st.session_state.edit_index is not None:
            st.warning(f"✏️ Editando: {datos['nombre']}")
            if st.button("Cancelar"):
                st.session_state.edit_index = None; st.session_state.form_reset_trigger += 1; st.rerun()

        k = st.session_state.form_reset_trigger
        cat_selec = st.selectbox("📂 Sección Destino", LISTA_CATS, index=LISTA_CATS.index(datos.get("cat", LISTA_CATS[0])), key=f"cat_{k}")
        nombre = st.text_input("Producto", value=datos["nombre"], key=f"n_{k}")
        c1a, c1b = st.columns(2)
        pr = c1a.text_input("Precio Reg", value=datos["p_reg"], placeholder="19.00", key=f"pr_{k}")
        px = c1b.text_input("Precio XL", value=datos["p_xl"], placeholder="20.00", key=f"px_{k}")
        tr = st.multiselect("Tallas Reg", ["XS", "S", "M", "L"], default=datos["t_reg"], key=f"tr_{k}")
        tx = st.multiselect("Tallas XL", ["XL", "XXL", "3XL"], default=datos["t_xl"], key=f"tx_{k}")
        mat = st.text_input("Material", value=datos["mat"], key=f"m_{k}")
        archivo = st.file_uploader("Foto", type=["png", "jpg", "jpeg"], key=f"up_{st.session_state.uploader_key}")

    with c_preview:
        st.markdown("#### 2. Vista Previa")
        foto = None
        if archivo: foto = Image.open(archivo).convert("RGBA")
        elif st.session_state.edit_index is not None:
            item = st.session_state.lote_temporal[st.session_state.edit_index]
            foto = Image.open(io.BytesIO(item["source_img_bytes"])).convert("RGBA")

        try:
            if not os.path.exists("plantilla.png"): st.error("Falta plantilla.png")
            else:
                canvas = Image.open("plantilla.png").convert("RGBA")
                if foto:
                    H_X, H_Y, MAX_W, MAX_H = 66, 322, 949, 1378
                    ratio = min(MAX_W / float(foto.width), MAX_H / float(foto.height))
                    nw, nh = int(foto.width * ratio), int(foto.height * ratio)
                    foto_r = foto.resize((nw, nh))
                    px_pos = H_X + (MAX_W // 2) - (nw // 2)
                    py_pos = H_Y + (MAX_H // 2) - (nh // 2)
                    canvas.paste(foto_r, (px_pos, py_pos), mask=foto_r)

                draw = ImageDraw.Draw(canvas)
                try: font_t = ImageFont.truetype("fuente.ttf", 57)
                except: font_t = ImageFont.load_default()
                try: font_i = ImageFont.truetype("fuente.ttf", 45)
                except: font_i = ImageFont.load_default()
                try: font_f = ImageFont.truetype("fuente.ttf", 40)
                except: font_f = ImageFont.load_default()

                txt_r = formatear_lista_con_y(tr)
                txt_x = formatear_lista_con_y(tx)
                txt_tot = formatear_lista_con_y(list(set(tr + tx)))
                p_r_str = f"S/. {pr}" if pr else ""
                p_x_str = f"S/. {px}" if px else ""

                draw.text((65, 56), nombre, font=font_t, fill="white")
                draw.text((65, 170), p_r_str, font=font_i, fill="white") 
                draw.text((367, 170), txt_r, font=font_i, fill="white") 
                draw.text((65, 230), p_x_str, font=font_i, fill="white")
                draw.text((367, 230), txt_x, font=font_i, fill="white")
                draw.text((139, 1734), f"{mat}", font=font_f, fill="white")
                draw.text((139, 1794), f"Tallas  {txt_tot}", font=font_f, fill="white")

                st.image(canvas, caption=f"Destino: {cat_selec}", width=350)

                btn_lbl = "🔄 ACTUALIZAR" if st.session_state.edit_index is not None else "➕ AGREGAR A LA COLA"
                if st.button(btn_lbl, type="primary"):
                    if not foto: st.error("Falta foto")
                    elif not os.path.exists("catalogo_master.pdf"): st.error("Falta Master")
                    else:
                        rm=PdfReader("catalogo_master.pdf"); pg=rm.pages[0].mediabox
                        wm,hm=float(pg.width),float(pg.height)
                        b=io.BytesIO(); canvas.convert("RGB").save(b, format="JPEG", quality=90)
                        pdf=FPDF(unit="pt",format=[wm,hm]); pdf.add_page(); pdf.image(b,x=0,y=0,w=wm,h=hm)
                        ib=io.BytesIO()
                        if archivo: archivo.seek(0); ib.write(archivo.read()) 
                        else: foto.save(ib,"PNG")
                        uid = f"N_{len(st.session_state.lote_temporal)}_{st.session_state.uploader_key}"
                        nuevo_item = {
                            "id": uid, "tipo": "nueva", "categoria": cat_selec, "nombre": nombre,
                            "pdf_bytes": bytes(pdf.output()), "preview": canvas, 
                            "source_img_bytes": ib.getvalue(),
                            "raw_data": {"nombre": nombre, "p_reg": pr, "t_reg": tr, "p_xl": px, "t_xl": tx, "mat": mat, "cat": cat_selec},
                            "w": wm, "h": hm, "img_w": canvas.width, "img_h": canvas.height
                        }
                        if st.session_state.edit_index is not None:
                            st.session_state.lote_temporal[st.session_state.edit_index] = nuevo_item
                            st.session_state.edit_index = None; st.success("Actualizado")
                        else:
                            st.session_state.lote_temporal.append(nuevo_item); st.success("Encolado")
                        st.session_state.uploader_key += 1; st.session_state.form_reset_trigger += 1; st.rerun()
        except Exception as e: st.error(str(e))

    with c_batch:
        st.markdown(f"#### 3. Cola ({len(st.session_state.lote_temporal)})")
        if not st.session_state.lote_temporal: st.info("Vacía.")
        else:
            for i, item in enumerate(st.session_state.lote_temporal):
                with st.container(border=True):
                    c1, c2 = st.columns([1, 2])
                    c1.image(item["preview"], use_container_width=True)
                    c2.caption(f"📂 {item['categoria']}")
                    c2.write(item['nombre'])
                    b1, b2, b3 = c2.columns(3)
                    if b1.button("✏️", key=f"e_{i}"):
                        st.session_state.edit_index = i; st.session_state.form_reset_trigger += 1; st.rerun()
                    if b2.button("📑", key=f"dp_{i}"):
                        clon = item.copy(); clon["id"] = f"{item['id']}_c_{st.session_state.uploader_key}"
                        clon["raw_data"] = item["raw_data"].copy(); st.session_state.lote_temporal.append(clon); st.rerun()
                    if b3.button("🗑️", key=f"d_{i}"): 
                        st.session_state.lote_temporal.pop(i)
                        if st.session_state.edit_index == i: st.session_state.edit_index = None
                        st.rerun()
            st.markdown("---")
            if st.button("🚀 ENVIAR AL MASTER INTELIGENTE", type="primary", use_container_width=True):
                insertar_inteligente(st.session_state.lote_temporal)
                st.session_state.lote_temporal = [] 
                st.success("¡Insertado!"); st.balloons()

# ==============================================================================
# VISTA 2: ORGANIZADOR (TEXTO LIMPIO EN BOTONES)
# ==============================================================================
elif st.session_state.vista_actual == "🗂️ Organizador Master":
    
    st.subheader("Mesa de Trabajo Visual")
    st.info("✋ **Arrastra las etiquetas** para ordenar. Mira el resultado en la cuadrícula.")
    
    if not st.session_state.paginas_catalogo:
        st.warning("Vacío.")
    else:
        # 1. CONSTRUIR LISTA DE ETIQUETAS ÚNICAS
        items_labels = []
        mapa_label_obj = {} # Para traducir Texto -> Objeto
        counts = {} # Para manejar duplicados
        
        for item in st.session_state.paginas_catalogo:
            # Determinamos el nombre base
            if item.get("es_separador"):
                base_name = f"📂 {item['seccion']}"
            elif item["tipo"] == "master":
                base_name = f"Pág {item['origen_idx'] + 1}"
            else:
                base_name = f"✨ {item['nombre']}"
            
            # Garantizar unicidad para el Sortable (sin mostrar IDs feos)
            if base_name in counts:
                counts[base_name] += 1
                label = f"{base_name} ({counts[base_name]})"
            else:
                counts[base_name] = 1
                label = base_name
            
            items_labels.append(label)
            mapa_label_obj[label] = item

        # 2. RENDERIZAR SORTABLE
        sorted_labels = sort_items(items_labels, direction="horizontal")
        
        # 3. REORDENAR SI HUBO CAMBIOS
        if sorted_labels != items_labels:
            st.session_state.paginas_catalogo = [mapa_label_obj[lbl] for lbl in sorted_labels]
            st.rerun()

        st.markdown("---")
        
        # 4. MESA DE LUZ (8 COLUMNAS)
        COLUMNAS = 8
        items = st.session_state.paginas_catalogo
        filas = [items[i:i + COLUMNAS] for i in range(0, len(items), COLUMNAS)]
        
        for fila in filas:
            cols = st.columns(COLUMNAS)
            for idx, item in enumerate(fila):
                with cols[idx]:
                    st.image(item["preview"], use_container_width=True)
                    
                    # Título de la imagen
                    idx_real = st.session_state.paginas_catalogo.index(item) + 1
                    if item.get("es_separador"):
                        st.markdown(f"**📂 {item['seccion']}**")
                    else:
                        st.caption(f"Pág {idx_real}")
                    
                    if st.button("❌", key=f"del_{item['id']}"):
                        idx_del = st.session_state.paginas_catalogo.index(item)
                        st.session_state.paginas_catalogo.pop(idx_del)
                        st.rerun()

    st.markdown("---")
    c1, c2 = st.columns([3, 1])
    with c1:
        if st.button("🚀 GENERAR PDF FINAL", type="primary", use_container_width=True):
            with st.spinner("Procesando..."):
                try:
                    w = PdfWriter(); r_m = PdfReader("catalogo_master.pdf")
                    mb = r_m.pages[0].mediabox; Mw, Mh = float(mb.width), float(mb.height)
                    for item in st.session_state.paginas_catalogo:
                        if item["tipo"] == "master": w.add_page(r_m.pages[item["origen_idx"]])
                        else:
                            r_t = PdfReader(io.BytesIO(item["pdf_bytes"])); w.add_page(r_t.pages[0])
                            try:
                                p=w.pages[-1]; sx=Mw/item["img_w"]; sy=Mh/item["img_h"]
                                rx1,ry1 = 860*sx, Mh-(1750+150)*sy; rx2,ry2 = 1010*sx, Mh-1750*sy
                                idx_t = max(0, min(target_page-1, len(w.pages)-1))
                                try: ref=w.pages[idx_t].indirect_reference
                                except: ref=w.pages[idx_t].indirect_ref
                                lnk=DictionaryObject()
                                lnk[NameObject("/Type")]=NameObject("/Annot"); lnk[NameObject("/Subtype")]=NameObject("/Link")
                                lnk[NameObject("/Rect")]=ArrayObject([FloatObject(rx1),FloatObject(ry1),FloatObject(rx2),FloatObject(ry2)])
                                lnk[NameObject("/Border")]=ArrayObject([NumberObject(0),NumberObject(0),NumberObject(0)])
                                lnk[NameObject("/Dest")]=ArrayObject([ref,NameObject("/Fit")])
                                if NameObject("/Annots") not in p: p[NameObject("/Annots")]=ArrayObject()
                                p[NameObject("/Annots")].append(lnk)
                            except: pass
                    out = io.BytesIO(); w.write(out)
                    st.download_button("💾 DESCARGAR", out.getvalue(), "Catalogo_Final.pdf", "application/pdf", use_container_width=True)
                except Exception as e: st.error(str(e))
    with c2:
        if st.button("⚠️ Reset"):
            st.session_state.paginas_catalogo = []; st.session_state.master_cargado = False; st.rerun()