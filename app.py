"""Pantalla local: revisar, evaluar y registrar una primera cotización."""
import base64
from datetime import date, datetime
from pathlib import Path
from uuid import uuid4
from zoneinfo import ZoneInfo
import streamlit as st
from extraer_pdf import extraer_pdf
from modelo import cargar_modelo, evaluar, carpeta_privada
from src.data.app_store import guardar, listar, actualizar_resultado

ROOT = Path(__file__).resolve().parent
DEMO = globals().get('QUOTESCORE_DEMO',False) is True
CLOUD = globals().get('QUOTESCORE_CLOUD',False) is True
PUBLIC = DEMO or CLOUD
st.set_page_config(page_title='Predictor de Cotizaciones · QuoteScore', page_icon='✈️', layout='wide')
today = datetime.now(ZoneInfo('America/Montevideo')).date()
PDF_DEFAULTS=dict(destino='',producto='Paquete',fecha_viaje=None,fecha_regreso=None,pax=None,menores=None,monto=None,moneda='USD',alcance='unknown')

st.markdown('''<style>
.stApp {background:#f3f8ff;color:#172b4d}
.block-container{max-width:1180px;padding-top:2rem}
h1,h2,h3{letter-spacing:-.035em} h1{font-size:2.7rem!important}
[data-testid="stForm"]{background:white;border:1px solid #dfeaf6;border-radius:20px;padding:24px}
.hero{padding:30px 0 22px}.eyebrow{color:#0080ff;font-size:12px;font-weight:700;letter-spacing:2px}
.hero p{color:#60738c;font-size:17px;max-width:700px}.logos{display:flex;align-items:center;gap:30px;background:white;border-radius:18px;padding:18px 24px}
.logos img:first-child{width:138px}.logos img:last-child{width:190px;border-left:1px solid #e0e8f1;padding-left:26px}
.badge{display:inline-block;background:#fff0cc;border-radius:30px;color:#775000;padding:6px 12px;font-size:12px;font-weight:600}
.score{background:white;border:1px solid #dce8f6;border-radius:20px;padding:26px;margin:18px 0}.score h2{margin:8px 0}.score p{color:#60738c}
[data-testid="stMetric"]{background:white;border:1px solid #dfeaf6;border-radius:16px;padding:18px}
.stButton button,.stFormSubmitButton button{border-radius:12px;min-height:44px}
footer{visibility:hidden}
[data-testid="stAppDeployButton"]{display:none}
[data-testid="stCheckbox"] label p{white-space:normal!important;overflow:visible!important;text-overflow:clip!important}
@media(max-width:600px){
    .block-container{padding-left:1rem;padding-right:1rem}
    .logos{gap:12px;padding:16px;flex-wrap:wrap}
    h1{font-size:2rem!important}.hero{padding-top:22px}
    [data-testid="stForm"]{padding:16px}
    .score{padding:18px}.score h2{font-size:1.5rem}
    [role="tablist"]{gap:0;width:100%}
    [role="tab"]{flex:1;min-width:0;padding-left:4px;padding-right:4px}
    [role="tab"] p{font-size:13px;white-space:normal}
}
</style>''', unsafe_allow_html=True)
font=ROOT/'assets'/'Poppins-Regular.ttf'
if font.exists():
    encoded=base64.b64encode(font.read_bytes()).decode()
    st.markdown(f'<style>@font-face{{font-family:Poppins;src:url(data:font/ttf;base64,{encoded})}}html,body,[class*="css"],.stApp,h1,h2,h3,p,button,label{{font-family:Poppins,sans-serif!important}}</style>',unsafe_allow_html=True)
st.markdown('<div class="logos"><strong style="color:#0080ff;font-size:26px">QuoteScore</strong><span style="color:#60738c;font-size:13px">Proyecto personal</span></div>',unsafe_allow_html=True)
badge='MODELO EXPERIMENTAL · PROYECTO PERSONAL' if CLOUD else ('DEMO PÚBLICA · DATOS FICTICIOS' if DEMO else 'MODELO EXPERIMENTAL · USO LOCAL')
st.markdown(f'<div class="hero"><div class="eyebrow">TUS COTIZACIONES, MÁS CLARAS</div><h1>Predictor de Cotizaciones</h1><p>Del PDF al seguimiento. Revisá una propuesta, explorá su posición y guardá lo que sabés desde el primer día.</p><span class="badge">{badge}</span></div>',unsafe_allow_html=True)
if PUBLIC:
    from demo_publica import cargar_demo,ejemplos,guardar_demo,listar_demo,actualizar_demo
    guardar,listar,actualizar_resultado=guardar_demo,listar_demo,actualizar_demo
if DEMO:
    st.info('Estás viendo un proyecto personal de portfolio. El modelo aprende de ejemplos inventados: sus resultados no predicen ventas reales. Probá el recorrido sin datos de clientes.')
if CLOUD:
    from cloud_model import cargar_cloud
    st.info('Proyecto personal con un modelo entrenado en casos históricos. La evaluación es experimental: no es una probabilidad validada de venta. Subí solo documentos sin datos personales.')
try:
    bundle=cargar_cloud() if CLOUD else (cargar_demo() if DEMO else cargar_modelo())
except (ValueError, OSError) as exc:
    st.error('No se pudo cargar el modelo del servidor.' if CLOUD else str(exc)); st.info('Revisá la configuración privada del modelo.' if CLOUD else 'Prepará el modelo siguiendo docs/local_app.md.'); st.stop()
root=None if PUBLIC else carpeta_privada()/'store'
if 'token' not in st.session_state:
    st.session_state.token=str(uuid4())
if 'upload_generation' not in st.session_state:
    st.session_state.upload_generation=0
if 'f_fecha_cotizacion' not in st.session_state:
    st.session_state.f_fecha_cotizacion = today

tab,history,about=st.tabs(['Evaluar','Seguimiento','Modelo'])
with tab:
    left,right=st.columns([1.1,1.9],gap='large')
    with left:
        st.subheader('01 · Cargá tu propuesta')
        st.write('Un PDF de texto alcanza para empezar. Vos confirmás los datos antes de evaluar.')
        demo_bytes=None
        uploaded=None
        read_example = False
        read_uploaded = False
        if PUBLIC:
            samples = ejemplos(today)
            sample = st.selectbox('Cotización ficticia para probar', list(samples))
            demo_bytes = samples[sample]
            read_example = st.button(
                'Leer PDF de ejemplo' if DEMO else 'Probar con una cotización ficticia',
                width='stretch',
            )
            st.download_button('Descargar PDF de ejemplo', demo_bytes,
                               file_name='quotescore-ejemplo.pdf', mime='application/pdf')
        if not DEMO:
            consent = True
            if CLOUD:
                st.caption('También podés cargar un PDF de texto. Se procesa en el servidor de Streamlit, en memoria. Retirá nombres, documentos, teléfonos, correos y localizadores antes de subirlo.')
                consent = st.checkbox('El PDF está libre de datos personales.', key='pdf_consent')
                st.caption('Al subirlo, aceptás su procesamiento en Streamlit. La app no lo guarda en disco ni lo usa para entrenar.')
            uploaded = st.file_uploader('PDF de cotización', type=['pdf'],
                                       key=f'pdf_{st.session_state.upload_generation}',
                                       disabled=not consent)
            read_uploaded = st.button('Leer PDF', disabled=uploaded is None or not consent,
                                      width='stretch')
        if read_example or read_uploaded:
            try:
                with st.spinner('Leyendo el PDF…'):
                    extracted=extraer_pdf(demo_bytes if read_example else uploaded.getvalue())
                for key,value in PDF_DEFAULTS.items():
                    st.session_state['f_'+key]=value
                st.session_state.f_confirmed=False
                st.session_state.f_puntos = 'No' if read_example else None
                st.session_state.f_canal = 'referido' if read_example and 'referido' in bundle['known_channels'] else None
                st.session_state.example_loaded = read_example
                st.session_state.token = str(uuid4())
                if read_example:
                    st.session_state.f_fecha_cotizacion = today
                for key,value in extracted.campos.items():
                    st.session_state['f_'+key]=value
                st.session_state.pdf_warnings=extracted.avisos
                st.session_state.pdf_fields=list(extracted.campos)
                # Compatibilidad con objetos creados antes de una recarga del módulo.
                st.session_state.pdf_prices=getattr(extracted,'opciones_precio',[])
                st.session_state.pop('pdf_price_choice',None)
                st.session_state.upload_generation+=1
                st.session_state.pop('prediction',None)
                st.rerun()
            except ValueError as exc:
                st.error(str(exc))
        st.caption('Procesamiento en memoria del servidor. Sin OCR para capturas o escaneos. Los registros duran solo tu sesión.' if CLOUD else 'La demo procesa solo los PDF ficticios incluidos, en memoria del servidor. No admite documentos de clientes.' if DEMO else 'El PDF se procesa en memoria. No se guarda ni se envía a servicios externos. No hay OCR para capturas o escaneos.')
        if st.session_state.get('example_loaded'):
            st.info('Estás usando una cotización ficticia. Revisá los datos y pulsá Evaluar para explorar el puntaje.')
        if 'pdf_fields' in st.session_state:
            labels=dict(destino='destino',producto='producto',fecha_viaje='salida',fecha_regreso='regreso',pax='pasajeros',menores='menores',monto='monto',moneda='moneda',alcance='alcance del precio',puntos='puntos')
            detected=st.session_state.pdf_fields
            if detected:
                st.success('PDF leído. Datos cargados: '+', '.join(labels.get(k,k) for k in detected)+'.')
            else:
                st.warning('PDF procesado, pero no se reconocieron campos. Completá el formulario manualmente.')
            missing=[labels[k] for k in ('destino','producto','fecha_viaje','pax','menores','monto') if k not in detected]
            if missing:st.caption('No se pudo leer: '+', '.join(missing)+'.')
            st.info('Ahora revisá los datos completados, agregá los pendientes, confirmá la primera propuesta y pulsá Evaluar. Leer PDF no ejecuta el modelo.')
            st.caption('Podés elegir otro ejemplo y volver a probar.' if st.session_state.get('example_loaded') else 'El archivo se retiró del cargador después de leerlo. Para leer otro, usá Upload.')
        for warning in st.session_state.get('pdf_warnings',[]):
            st.info(warning)
        prices=st.session_state.get('pdf_prices',[])
        if prices:
            choice=st.selectbox('Elegí el total de la alternativa',list(range(len(prices))),index=None,format_func=lambda i:f'Opción {i+1}: {prices[i]["moneda"]} {prices[i]["monto"]:,.2f}',key='pdf_price_choice')
            if st.button('Usar este precio',disabled=choice is None):
                for key,value in prices[choice].items():st.session_state['f_'+key]=value
                st.success('Precio cargado en el formulario.')
        if st.button('Nueva cotización',width='stretch'):
            defaults=dict(PDF_DEFAULTS,fecha_cotizacion=today,canal=None,puntos=None,confirmed=False)
            for key,value in defaults.items():st.session_state['f_'+key]=value
            for key in ('prediction','pdf_warnings','pdf_fields','pdf_prices','pdf_price_choice','saved','example_loaded'):st.session_state.pop(key,None)
            st.session_state.token=str(uuid4());st.session_state.upload_generation+=1;st.rerun()
        st.caption('Una evaluación representa una opción de la primera propuesta. No ingreses nombres, teléfonos ni localizadores.')
    with right:
        st.subheader('02 · Revisá los datos')
        with st.form('quote'):
            dest=st.text_input('Destino',key='f_destino',placeholder='Ej. Punta Cana',max_chars=120)
            a,b=st.columns(2)
            prod=a.selectbox('Producto',['Paquete','Pasaje','Hotel','Crucero','Mixto','Servicio'],key='f_producto')
            sent=b.date_input('Primera cotización enviada',value=None,max_value=today,key='f_fecha_cotizacion',format='DD/MM/YYYY')
            st.caption('Hoy viene seleccionado. Si cargás una propuesta anterior, indicá su fecha real de envío.')
            a,b=st.columns(2)
            departure=a.date_input('Salida (opcional)',value=None,key='f_fecha_viaje',format='DD/MM/YYYY')
            returning=b.date_input('Regreso (opcional)',value=None,key='f_fecha_regreso',format='DD/MM/YYYY')
            a,b=st.columns(2)
            pax=a.number_input('Pasajeros totales',min_value=1,max_value=999,value=None,step=1,key='f_pax')
            minors=b.number_input('Menores incluidos',min_value=0,max_value=999,value=None,step=1,key='f_menores')
            a,b=st.columns(2)
            channel=a.selectbox('Canal · completar manualmente',[None]+bundle['known_channels'],format_func=lambda v:v.capitalize() if v else 'Sin dato',key='f_canal')
            points=b.selectbox('¿Usa puntos? · revisar sugerencia',[None,'Sí','No','Pocos'],format_func=lambda v:v or 'Sin dato',key='f_puntos')
            with st.expander('Precio inicial · solo para el registro'):
                amount=st.number_input('Monto cotizado (opcional)',value=None,min_value=0.01,key='f_monto')
                currency=st.selectbox('Moneda',['USD','EUR','UYU'],key='f_moneda')
                scope=st.selectbox('Alcance',['unknown','group','per_person'],format_func=lambda v:{'unknown':'Sin confirmar','group':'Total del grupo','per_person':'Por persona'}[v],key='f_alcance')
                st.caption('Este modelo no usa el monto. Nunca reemplaces el precio inicial por el de venta.')
            confirmed=st.checkbox('Confirmo que son datos de la primera propuesta con precio.',key='f_confirmed')
            a,b=st.columns(2)
            run=a.form_submit_button('Evaluar',width='stretch')
            save=b.form_submit_button('Evaluar y guardar',type='primary',width='stretch')
        if run or save:
            datos=dict(destino=dest.strip(),producto=prod,fecha_cotizacion=sent.isoformat() if sent else None,fecha_viaje=departure.isoformat() if departure else None,fecha_regreso=returning.isoformat() if returning else None,pax=pax,menores=minors,canal=channel,puntos=points,monto=amount,moneda=currency,alcance=scope,primera_confirmada=confirmed)
            if PUBLIC:
                datos['es_ejemplo'] = st.session_state.get('example_loaded', False)
            try:
                prediction=evaluar(datos,bundle)
                st.session_state.prediction=prediction
                if save:
                    oid,created=guardar(root,datos,prediction,st.session_state.token)
                    st.success('Cotización guardada como abierta.' if created else 'Esta cotización ya estaba guardada; no se duplicó.')
            except (ValueError,OSError) as exc:
                st.session_state.pop('prediction',None);st.error(str(exc))
    if st.session_state.get('prediction'):
        p=st.session_state.prediction
        color={'Bajo':'#16845a','Medio':'#ad7100','Alto':'#cd4343'}[p['level']]
        titulo, explicacion, sugerencia = {
            'Alto': ('Potencial bajo de concretar la venta',
                     'El modelo encuentra una señal menos favorable de venta frente a las cotizaciones de referencia.',
                     'Consultá qué necesita el cliente para avanzar y acordá cuándo volver a hablar.'),
            'Medio': ('Potencial medio de concretar la venta',
                      'El modelo encuentra una señal intermedia de venta frente a las cotizaciones de referencia.',
                      'Confirmá si la propuesta se ajusta a lo que busca el cliente y acordá un próximo paso.'),
            'Bajo': ('Potencial alto de concretar la venta',
                     'El modelo encuentra una señal más favorable de venta frente a las cotizaciones de referencia.',
                     'Mantené el seguimiento y consultá si necesita algo para decidir.')
        }[p['level']]
        st.markdown(f'<div class="score"><h2 style="color:{color}">● {titulo}</h2><p>{explicacion}</p></div>', unsafe_allow_html=True)
        st.caption('Estimación experimental. La probabilidad real de concretar la venta todavía requiere validación con resultados confirmados.')
        st.subheader('Cómo seguir la conversación')
        st.write(sugerencia)
        st.caption('Las sugerencias son pautas generales de atención; el modelo no identifica por qué un cliente compraría o dejaría de comprar.')
        st.warning('Resultado de demostración basado en datos inventados. Este color no estima el riesgo de una venta real.' if DEMO else 'Herramienta en prueba: el color es orientativo, no garantiza una venta ni una pérdida. Usá también lo que te cuenta el cliente. Si cambiás los datos, volvé a evaluar.')
        with st.expander('Ver cómo se calculó el color'):
            st.write(f'El puntaje calculado supera al de {p["below"]} de las {p["total"]} cotizaciones de referencia ({p["percentile"]:.0f}%). No es un porcentaje de probabilidad de pérdida. Referencia al {p["reference_cutoff"]}.')
            st.caption('Bajo, medio y alto representan tres tramos de posición relativa. Todavía no están validados para decisiones comerciales.')
        for warning in p['warnings']:st.info(warning)
with history:
    st.subheader('El seguimiento empieza acá')
    if PUBLIC:st.caption('Solo los registros de esta sesión. No se comparten con otros visitantes ni se conservan permanentemente. No ingreses datos personales.')
    if DEMO:st.caption('Solo tus ejemplos de esta sesión. Se procesan en el servidor y pueden perderse al recargar o desconectarte. No ingreses datos reales.')
    rows=listar(root)
    a,b,c=st.columns(3)
    a.metric('Abiertas',sum(r['resultado']=='Abierta' for r in rows));b.metric('Ganadas',sum(r['resultado']=='Ganada' for r in rows));c.metric('Perdidas',sum(r['resultado']=='Perdida' for r in rows))
    if not rows:
        st.info('Todavía no guardaste cotizaciones en esta sesión.' if PUBLIC else 'Todavía no guardaste cotizaciones en esta app. Tus registros históricos se conservan por separado.')
    else:
        display_rows = [dict(row) for row in rows]
        for row in display_rows:
            row['potencial_de_venta'] = {'Bajo': 'Alto', 'Medio': 'Medio', 'Alto': 'Bajo'}.get(row.pop('nivel', None), 'Sin evaluar')
        st.dataframe(display_rows,width='stretch',hide_index=True)
        with st.form('outcome'):
            selected=st.selectbox('Oportunidad',rows,format_func=lambda r:f'{r["fecha_cotizacion"]} · {r["destino"]} · {r["id"][-6:]}')
            a,b=st.columns(2)
            state=a.selectbox('Resultado',['Ganada','Perdida','Abierta'])
            when=b.date_input('Fecha del resultado',value=today,max_value=today)
            reason=st.selectbox('Confirmación',['Venta confirmada','Cliente confirmó que no compra','Reactivación confirmada'])
            if st.form_submit_button('Guardar resultado',type='primary'):
                try:
                    expected={'Ganada':'Venta confirmada','Perdida':'Cliente confirmó que no compra','Abierta':'Reactivación confirmada'}[state]
                    if reason!=expected:raise ValueError('Elegí la confirmación correspondiente al resultado.')
                    actualizar_resultado(root,selected['id'],state,when.isoformat(),reason)
                    st.rerun()
                except (ValueError,OSError) as exc:st.error(str(exc))
        st.caption('El resultado conserva su historial y no modifica los datos de la primera cotización. El silencio no marca automáticamente una pérdida en esta app.')
with about:
    meta=bundle['metadata']
    st.subheader('Una prueba para aprender')
    if CLOUD:
        st.write('Regresión logística entrenada previamente con casos históricos. El modelo del servidor no se reentrena con tus documentos. Sus parámetros están configurados fuera del repositorio público.')
    else:
        st.write(f'Regresión logística · {meta["training_rows"]} casos '+('sintéticos' if DEMO else 'históricos')+f' · {meta["reference_count"]} ejemplos de referencia.')
    st.write('El semáforo muestra el potencial orientativo de concretar la venta. Verde indica potencial alto, amarillo medio y rojo bajo. Se obtiene invirtiendo los tres tramos del riesgo relativo calculado por el modelo. La probabilidad real de venta todavía requiere validación.')
    for limitation in meta['limitations']:st.write('• '+limitation)
    st.write('Guardar nuevas oportunidades no reentrena el modelo. Primero habrá que revisar sus resultados y validar una nueva versión.')
    st.caption('Modelo histórico experimental. Archivos procesados en memoria del servidor; registros aislados por sesión.' if CLOUD else 'Demo pública: modelo sintético generado en memoria; ejemplos guardados solo en tu sesión.' if DEMO else 'Código: app.py = pantalla; extraer_pdf.py = sugerencias del PDF; modelo.py = carga y evaluación. Los CSV y el modelo quedan fuera del repositorio.')
st.caption('QuoteScore · Proyecto personal · Procesado en Streamlit · Registros temporales por sesión' if CLOUD else 'QuoteScore · Proyecto personal · Demo sintética procesada en el servidor, sin almacenamiento permanente de tus ejemplos' if DEMO else 'QuoteScore · Proyecto personal · Tus datos permanecen en esta computadora')
st.markdown('''<div style="display:flex;align-items:center;justify-content:center;gap:8px;padding:16px 0 8px;color:#60738c;font-size:12px">
<span>by</span><a href="https://github.com/MathiasSuarez96" target="_blank" rel="noopener noreferrer" style="display:inline-flex;align-items:center;gap:7px;color:#60738c;text-decoration:none" aria-label="GitHub de MathiasSuarez96">
<svg width="18" height="18" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M12 .297C5.37.297 0 5.67 0 12.297c0 5.303 3.438 9.8 8.205 11.385.6.113.82-.258.82-.577 0-.285-.01-1.04-.015-2.04-3.338.724-4.043-1.61-4.043-1.61-.546-1.387-1.333-1.756-1.333-1.756-1.09-.745.083-.729.083-.729 1.205.084 1.838 1.237 1.838 1.237 1.07 1.835 2.809 1.305 3.495.998.108-.776.418-1.305.762-1.605-2.665-.305-5.467-1.334-5.467-5.931 0-1.31.469-2.381 1.236-3.221-.124-.303-.535-1.523.117-3.176 0 0 1.008-.322 3.301 1.23a11.52 11.52 0 0 1 3.003-.404c1.02.005 2.047.138 3.006.404 2.291-1.552 3.297-1.23 3.297-1.23.654 1.653.243 2.873.119 3.176.77.84 1.235 1.911 1.235 3.221 0 4.609-2.807 5.624-5.479 5.921.43.372.823 1.102.823 2.222 0 1.606-.015 2.898-.015 3.293 0 .322.216.694.825.576C20.565 22.092 24 17.597 24 12.297c0-6.627-5.373-12-12-12"/></svg>
<span>MathiasSuarez96</span></a></div>''',unsafe_allow_html=True)
