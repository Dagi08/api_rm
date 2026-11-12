# -------- SERVIDOR RIESGOS (conexion DB_*) --------
# Parametros: inicio de la semana (lunes) y dia siguiente al fin (domingo + 1)
QUERY_RIESGO_VAL = """
select a.solicitud, a.ident_pwc_solicitud, d.identificador, d.ident_pwc_cliente,
       b.desc_respuesta, c.descripcion_detalle, e.PORC_CUOTA_INICIAL, g.ruc_empleador,
       d.i815_categoria_laboral_desc, h.ubigeo,
       e.monto_cuota, f.num1417_dec2 NET, d.total_ingreso_mensual_conyugal_sol, d.RCI, e.score_experian,
       i.filler_1n15, i.filler_2n15, d.dias_de_atraso,
       a.fech_creacion
from [MAFLISTSQL01,64581].[GOGENERALMAF].[dbo].[PWC_DATOSENTRADA] a
left join [MAFLISTSQL01,64581].[GOGENERALMAF].[dbo].[PWC_DATOSSALIDA] b on a.ident_pwc_solicitud = b.ident_pwc_solicitud
left join [MAFLISTSQL01,64581].[GOGENERALMAF].[dbo].[pwc_det_rpta_datossalida] c on b.ident_pwc_datossalida = c.ident_pwc_datossalida
left join [MAFLISTSQL01,64581].[GOGENERALMAF].[dbo].[pwc_cliente] d on a.ident_pwc_solicitud = d.ident_pwc_solicitud
left join [MAFLISTSQL01,64581].[GOGENERALMAF].[dbo].[pwc_solicitud] e on a.ident_pwc_solicitud = e.ident_pwc_solicitud
left join [MAFLISTSQL01,64581].[GOGENERALMAF].[dbo].[pwc_filler] f on a.ident_pwc_solicitud = f.ident_pwc_solicitud
left join [MAFLISTSQL01,64581].[GOGENERALMAF].[dbo].[pwc_cliente_datolaboral] g on d.ident_pwc_cliente = g.ident_pwc_cliente
left join (
    select * from (
        select ident_pwc_clidireccion, ident_pwc_cliente, ubigeo,
               ROW_NUMBER() over (partition by ident_pwc_cliente order by ident_pwc_clidireccion asc) Orden
        from [MAFLISTSQL01,64581].[GOGENERALMAF].[dbo].[pwc_cliente_direccion]
    ) a where a.Orden = 1
) h on d.ident_pwc_cliente = h.ident_pwc_cliente
left join [MAFLISTSQL01,64581].[GOGENERALMAF].[dbo].[PWC_PRECALIF_Ci] i on a.ident_pwc_solicitud = i.ident_pwc_solicitud
where a.i1201_servicio = 26201
  and left(d.I815_CATEGORIA_LABORAL_DESC, 1) in ('1', '4', '5')
  and a.fech_creacion >= ? and a.fech_creacion < ?
order by a.fech_creacion desc
"""

# -------- SNOWFLAKE (conexion SF_*) --------
# Parametros (%s): inicio de la semana (lunes) y dia siguiente al fin (domingo + 1)
QUERY_SNOWFLAKE_VAL = """
SELECT S.INSTANCIA,
       S.FECHA_SOLICITUD,
       S.FECHA_CARGA,
       S.NUMERO_DOCUMENTO,
       TRIM(COALESCE(P.NOMBRE, '') || ' ' || COALESCE(P.APELLIDO_PATERNO, '') || ' ' ||
            COALESCE(P.APELLIDO_MATERNO, '')) AS NOMBRE_COMPLETO,
       S.MONTO_SOLES,
       S.MONTO_DOLARES,
       S.SCORE,
       S.PUNTAJE
  FROM DB_DEV.SC_SLV_RIESGOS.AGT_SAGI_BT_SOLICITUD S
  LEFT JOIN DB_DEV.SC_SLV_RIESGOS.AGT_SAGI_BT_PERSONA P
         ON P.NUMERO_DOCUMENTO = S.NUMERO_DOCUMENTO
 WHERE S.FECHA_CARGA >= %s AND S.FECHA_CARGA < %s
 ORDER BY S.FECHA_CARGA DESC
"""

# -------- SERVIDOR ANALITICA (conexion NEG_DB_*) --------
# Parametros: cod_mes (YYYYMM) de la semana; {cod_meses} se reemplaza por un ? por cada mes
QUERY_NEGOCIO_VAL = """
select num_sol as 'solicitud' from [Negocio].[dbo].[SOL_TPO_GES]
where cod_mes in ({cod_meses})
  and Est_Ing = 'Credimaf'
"""
