# Catalogador de fotografías para Cambiador

Aplicación de escritorio para Windows que permite importar varias fotografías y catalogarlas una por una en carpetas por categoría.

## Descargar y ejecutar

No necesitas instalar Python.

1. Abre la sección **Releases** de este repositorio: https://github.com/victoriiillo2014-rgb/Repositorio-para-cambiador/releases
2. Descarga `Catalogador-Windows.zip`.
3. Descomprime el ZIP completo en una carpeta.
4. Abre la carpeta `Catalogador` y ejecuta `Catalogador.exe`.

El ZIP contiene el ejecutable y sus archivos internos. No muevas el EXE fuera de esa carpeta.

## Funcionamiento

- Selección múltiple de fotografías.
- Cola de trabajo con contador y botón «Descartar foto».
- Detección de fotografías ya procesadas mediante huella SHA-256, incluso si se cambia el nombre del archivo.
- Panel de categorías desplazable para acceder a todas las opciones sin que los desplegables se solapen.
- Selección de categorías para cada fotografía.
- Dibujar recortes sobre la foto con zoom y desplazamiento; las coordenadas se calculan sobre la imagen original, no sobre el zoom.
- Cada recorte se asigna a una categoría o subcategoría y se guarda como archivo independiente, sin copiar la foto completa a esa carpeta.
- Los recortes incluyen un 25 % más de anchura y altura alrededor del área marcada, centrada; «Peinado», «Pose», «Fondo» y «Calzado» conservan el recuadro exacto. Los bordes de la foto limitan el recorte.
- Botón «Deshacer último recorte» para retirar recortes uno a uno hasta volver a la foto sin recortes.
- Si detecta fotos ya procesadas, pregunta si quieres volver a catalogarlas.
- Copia (nunca mueve ni elimina los originales) las categorías generales marcadas.
- Registro interno de huellas de fotos catalogadas o descartadas para no volver a mostrarlas.
- Subcategorías desplegables para maquillaje y accesorios (estas últimas solo aparecen al marcar «Accesorios»).
- Clasificación de tatuajes por zona corporal y ubicación concreta.
- Aviso al terminar la cola y vuelta al menú principal.

## Estructura de salida

En la primera apertura se crea automáticamente, junto al ejecutable, la carpeta `Repositorio de fotos` con las categorías de catalogación, incluidas las subcarpetas de maquillaje, accesorios y tatuajes. La categoría «Foto base» no se incluye. No tienes que prepararlas manualmente.

Desde el menú principal, el apartado «Carpeta de recortes» permite seleccionar la carpeta donde se guardan los recortes y las copias, o abrirla directamente en el Explorador de Windows. Al seleccionar una carpeta, la aplicación prepara allí la misma estructura.

La aplicación no modifica las fotografías originales. Si ya existe un archivo con el mismo nombre, genera un nombre alternativo para no sobrescribirlo.

## Compilación

GitHub Actions compila la aplicación en Windows y publica el ZIP automáticamente al actualizar la rama `main`. El código fuente y las dependencias de compilación se quedan en GitHub; en el ordenador solo hace falta descomprimir y ejecutar.
