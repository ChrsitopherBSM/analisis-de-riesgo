from fastapi import FastAPI, UploadFile, File, HTTPException
import os
import pandas as pd
import io
from starlette.responses import StreamingResponse
import numpy as np


# Crea una instancia de FastAPI
app = FastAPI()

# --- Endpoint para cargar y analizar archivos ---
@app.post("/hojas-archivo/")
async def obtener_hojas_archivo(archivo: UploadFile = File(...)):
    
    filename = archivo.filename
    root, extension = os.path.splitext(filename)
    
    if extension not in ['.xlsx', '.xls']:
        raise HTTPException(status_code=400, detail="Tipo de archivo no soportado. Solo se permiten .xlsx, .xls")
    
    # Leer el archivo Excel y analizar 
    if extension in ['.xlsx', '.xls']:
        df = pd.read_excel(archivo.file, sheet_name=None, dtype={'Cuenta': str})
        movements = None
        for origin_key, df_sheet in df.items():
            if origin_key.lower() == 'movimientos':
                movements = df_sheet
                break
        
        movements['FechaOperación_dt'] = pd.to_datetime(
            movements['FechaOperación'], 
            format='%m/%d/%Y', 
            errors='coerce' # Convierte valores no válidos (como NaN) a NaT
        )
        movements['FechaRegistro'] = movements['FechaRegistro'].dt.strftime('%m/%d/%Y')
        movements['FechaRegistro_dt'] = pd.to_datetime(
            movements['FechaRegistro'], 
            format='%m/%d/%Y', 
            errors='coerce' # Convierte valores no válidos (como NaN) a NaT
        )

        holiday_dict = {
            '01/01/2024': 'Año Nuevo',
            '02/05/2024': 'Día de la Constitución',
            '03/18/2024': 'Natalicio de Benito Juárez',
            '05/01/2024': 'Día del Trabajo',
            '09/16/2024': 'Día de la Independencia',
            '11/18/2024': 'Revolución Mexicana',
            '12/25/2024': 'Navidad'
        }
        holidays = {pd.to_datetime(k, format='%m/%d/%Y'): v for k, v in holiday_dict.items()}

        # --- Función unificada ---
        def get_day_or_holiday(date):
            if pd.isna(date):
                return None
            # Si es feriado, devuelve el nombre
            if date in holidays:
                return holidays[date]
            # Si es sábado o domingo, devuelve el nombre del día
            if date.weekday() == 5:
                return 'Sábado'
            elif date.weekday() == 6:
                return 'Domingo'
            return None
        
        # --- Agregar columna unificada ---
        movements['Motivo_Operacion'] = movements['FechaOperación_dt'].apply(get_day_or_holiday)
        movements['Motivo_Registro'] = movements['FechaRegistro_dt'].apply(get_day_or_holiday)

        # --- Filtrar movimientos que coincidan con feriados o fines de semana ---
        cond_op = movements['Motivo_Operacion'].notna()
        cond_re = movements['Motivo_Registro'].notna()

        weekend_or_holiday_movements_fe_op = movements[cond_op].copy()
        weekend_or_holiday_movements_fe_re = movements[cond_re].copy()

        # --- Eliminar columnas temporales ---
        weekend_or_holiday_movements_fe_op = weekend_or_holiday_movements_fe_op.drop(columns=['FechaOperación_dt', 'FechaRegistro_dt', 'Motivo_Registro'])
        weekend_or_holiday_movements_fe_re = weekend_or_holiday_movements_fe_re.drop(columns=['FechaOperación_dt', 'FechaRegistro_dt', 'Motivo_Operacion'])
        movements = movements.drop(columns=['FechaOperación_dt', 'FechaRegistro_dt', 'Motivo_Operacion', 'Motivo_Registro'])
        
        #4
        bloques_a_concatenar = []
        block = []
        after_linea = 0
        after_number = 0
        movimientos_invalidos = pd.DataFrame(columns=movements.columns)
        add = False
        for index, row in movements.iterrows():
            numero_diario = row['NúmerodeDiario']
            linea_diario = row['LineadIARIO}']
            
            if after_number == numero_diario:
                # Verificar la secuencia de línea
                if linea_diario != after_linea + 1:
                    # Si la secuencia no es correcta (ej: 1, 3 en lugar de 1, 2), marcamos el bloque como inválido
                    add = True
                
                # Agregamos la fila actual al bloque
                block.append(row.to_dict())
                
                # Actualizamos la última línea y el número de diario visto
                after_linea = linea_diario
                after_number = numero_diario
            
            # 2. Si el número de diario es diferente, significa que el bloque anterior terminó
            else:
                # **A. Evaluar el bloque anterior (si existe)**
                # Si 'add' es True, el bloque anterior tuvo una secuencia incorrecta.
                if add and len(block) > 0:
                    # Convertir la lista de diccionarios 'block' a un DataFrame y concatenarlo
                    df_bloque_invalido = pd.DataFrame(block)
                    bloques_a_concatenar.append(df_bloque_invalido)

                # **B. Iniciar el nuevo bloque**
                
                # Reiniciar las variables para el nuevo número de diario
                block = []
                add = False # Reiniciar la bandera
                
                # Establecer los valores iniciales del nuevo bloque
                after_number = numero_diario
                after_linea = linea_diario
                block.append(row.to_dict())
                
                # Además, si la primera línea del nuevo bloque no es 1, el bloque ya es inválido
                if linea_diario != 1:
                    add = True

        if add and len(block) > 0:
            df_bloque_invalido = pd.DataFrame(block)
            bloques_a_concatenar.append(df_bloque_invalido)

        if bloques_a_concatenar:
            # Concatenamos todos los DataFrames de la lista de una sola vez
            movimientos_invalidos = pd.concat(bloques_a_concatenar, ignore_index=True)
        else:
            # Si la lista está vacía, creamos un DataFrame vacío con las columnas correctas
            movimientos_invalidos = pd.DataFrame(columns=movements.columns)   

        #13
        UMBRAL = 10_000_000

        # 1. Crear una máscara booleana: True donde 'Haber' o 'Debe' es mayor al umbral.
        condicion_debe = movements['Debe'] > UMBRAL
        condicion_haber = movements['Haber'] > UMBRAL

        mascara_umbral = condicion_debe | condicion_haber
        movimientos_umbral = movements[mascara_umbral]

        #14
        columnas_clave = [
            'FechaRegistro',  # Fecha de la transacción
            'Cuenta',         # La cuenta contable afectada
            'Debe',           # El importe cargado al Debe
            'Haber',          # El importe cargado al Haber
        ]

        movements['Es_Duplicado_Simple'] = movements.duplicated(subset=columnas_clave, keep=False)

        # 3. Filtrar para ver solo los registros duplicados.
        movements_registros_duplicados = movements[movements['Es_Duplicado_Simple'] == True].sort_values(by=columnas_clave)
        movements = movements.drop(columns=['Es_Duplicado_Simple'])

        #15
        columnas_clave_exactas = [
            'ConceptoMovimiento',  # Descripción o código del movimiento contable
            'ConceptoDiario',      # Descripción o código del concepto del diario (ej. egreso, ingreso, etc.)
            'UUIDXML'             # El identificador único del Comprobante Fiscal Digital (CFDI)
        ]

        movements['Es_Duplicado_Exacto'] = movements.duplicated(subset=columnas_clave_exactas, keep=False)

        movements_registros_duplicados_exactos = movements[movements['Es_Duplicado_Exacto'] == True].sort_values(by=columnas_clave_exactas)

        movements = movements.drop(columns=['Es_Duplicado_Exacto'])
        #34
        search_terms = 'urgente|ajuste|manual'
        condition_mov = movements['ConceptoMovimiento'].str.contains(
            search_terms, 
            case=False, 
            regex=True, 
            na=False # Tratar los valores NaN como False (no contienen la palabra)
        ) 

        condition_dia = movements['ConceptoDiario'].str.contains(
            search_terms, 
            case=False, 
            regex=True, 
            na=False # Tratar los valores NaN como False (no contienen la palabra)
        )

        combined_condition = condition_mov | condition_dia

        # Filtrar filas que cumplan y eliminar duplicados
        filtered_movements = movements[combined_condition].copy().drop_duplicates()

        # (opcional) reiniciar índice si lo quieres limpio
        filtered_movements.reset_index(drop=True, inplace=True)

        output = io.BytesIO()
        try:
            # 3. Usar ExcelWriter para escribir múltiples DataFrames en un solo archivo
            # Asegúrate de tener instalado 'openpyxl' (o 'xlsxwriter' si lo usas como engine)
            with pd.ExcelWriter(output, engine='openpyxl') as writer:
                
                # Hoja 1: Fecha de Operación (fe_op)
                weekend_or_holiday_movements_fe_op.to_excel(
                    writer, 
                    sheet_name='3-Fecha Operacion', # Nombre de la hoja: Fecha de Operacion
                    index=False
                )
                
                # Hoja 2: Fecha de Registro (fe_re)
                weekend_or_holiday_movements_fe_re.to_excel(
                    writer, 
                    sheet_name='3-Fecha Registro', # Nombre de la hoja: Fecha de Registro
                    index=False
                )
                
                # Hoja 3: Movimientos inválidos por NúmeroDeDiario
                movimientos_invalidos.to_excel(
                    writer, 
                    sheet_name='4-Movimientos Inválidos', # Nombre de la hoja: Movimientos Inválidos
                    index=False
                )

                # Hoja 4: Factor de tamaño relativo (RSF)
                movimientos_umbral.to_excel(
                    writer, 
                    sheet_name='13-RSF', # Nombre de la hoja: Movimientos Inválidos
                    index=False
                )
                # Hoja 5: Registros Duplicados
                movements_registros_duplicados.to_excel(    
                    writer, 
                    sheet_name='14-Duplicaciones - Simples', # Nombre de la hoja: Movimientos Inválidos
                    index=False
                )

                # Hoja 6: Registros Duplicados Exactos
                movements_registros_duplicados_exactos.to_excel(
                    writer, 
                    sheet_name='15-Duplicaciones - Exactas', # Nombre de la hoja: Movimientos Inválidos
                    index=False
                )

                # Hoja 7: Conceptos Urgentes/Ajustes/Manuales
                filtered_movements.to_excel(
                    writer, 
                    sheet_name='34-Análisis de palabras', # Nombre de la hoja: Análisis de palabras
                    index=False
                )

            
            # 4. Preparar el buffer para la respuesta
            output.seek(0)
            
            # 5. Retornar el archivo Excel como una StreamingResponse
            # Esto indica al navegador que descargue el archivo.
            headers = {
                'Content-Disposition': 'attachment; filename="analisis.xlsx"',
                'Access-Control-Expose-Headers': 'Content-Disposition'
            }
            
            return StreamingResponse(
                output, 
                headers=headers, 
                media_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
            )

        except Exception as e:
            print(f"Error al generar el archivo Excel: {e}")
            raise HTTPException(status_code=500, detail=f"Error al generar el archivo Excel: {e}")


