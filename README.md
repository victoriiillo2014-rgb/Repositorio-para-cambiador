# Catalogador de fotografías para Cambiador

Aplicación de escritorio para Windows que permite importar varias fotografías y catalogarlas una por una en carpetas por categoría.

## Primer prototipo

- Selección múltiple de fotografías.
- Cola de trabajo con contador.
- Selección de categorías para cada fotografía.
- Copia (nunca mueve ni elimina los originales) a todas las carpetas marcadas.
- Subcategorías independientes para maquillaje.
- Clasificación de tatuajes por zona corporal y ubicación concreta.
- Aviso al terminar la cola y vuelta al menú principal.

## Ejecutar en Windows

1. Instala Python 3.10 o posterior desde https://www.python.org/downloads/ y activa la opción **Add Python to PATH**.
2. Ejecuta `INSTALAR_Y_ABRIR.bat`.
3. Pulsa **Elegir fotografías** y selecciona las imágenes.
4. Clasifica cada imagen y pulsa **Catalogar y siguiente**.

La carpeta de salida predeterminada será `Fotos_Cambiador`, junto a la aplicación. También se puede elegir otra carpeta desde el menú principal.

## Estructura de salida

Se crean las carpetas de las categorías solo cuando hacen falta. En maquillaje y tatuajes se crean además las subcarpetas correspondientes.

La aplicación no modifica las fotografías originales. Si ya existe un archivo con el mismo nombre, genera un nombre alternativo para no sobrescribirlo.

## Dependencias

- Python 3.10+
- Pillow (se instala automáticamente con el archivo BAT)
