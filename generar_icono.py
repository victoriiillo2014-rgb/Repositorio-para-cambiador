"""Genera el icono de Catalogador, inspirado en la identidad visual de Cambiador."""
from math import sin, cos, pi
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter

def crear_icono(destino="icono.ico"):
    s, n = 4, 256
    W = H = n * s
    im = Image.new("RGB", (W, H))
    px = im.load()

    # Fondo azul noche con el mismo brillo ambiental que Cambiador.
    for y in range(H):
        t = y / (H - 1)
        for x in range(W):
            u = x / (W - 1)
            glow = max(0.0, 1 - (((u - .78) ** 2 + (t - .2) ** 2) ** .5) * 1.4)
            px[x, y] = (
                int(7 + 10*t + 12*glow),
                int(15 + 13*t + 18*glow),
                int(48 + 28*t + 38*glow),
            )

    d = ImageDraw.Draw(im, "RGBA")
    p = lambda pts: [(int(x*s), int(y*s)) for x, y in pts]

    # Marco luminoso compartido con la familia Cambiador.
    d.rounded_rectangle((7*s, 7*s, 249*s, 249*s), radius=48*s,
                        outline=(42, 215, 255, 190), width=3*s)

    # Sombra suave bajo el álbum para darle volumen.
    shadow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sd = ImageDraw.Draw(shadow)
    sd.ellipse((35*s, 202*s, 222*s, 239*s), fill=(0, 0, 0, 125))
    shadow = shadow.filter(ImageFilter.GaussianBlur(8*s))
    im = Image.alpha_composite(im.convert("RGBA"), shadow)

    d = ImageDraw.Draw(im, "RGBA")

    # Cubierta exterior del álbum, abierta.
    d.polygon(p([(28, 91), (119, 111), (128, 222), (38, 202)]),
              fill=(5, 65, 103, 255), outline=(46, 220, 255, 255))
    d.polygon(p([(128, 111), (220, 91), (218, 202), (128, 222)]),
              fill=(5, 65, 103, 255), outline=(46, 220, 255, 255))

    # Páginas claras, ligeramente curvadas hacia el lomo.
    d.polygon(p([(39, 101), (119, 119), (122, 207), (43, 190)]),
              fill=(218, 246, 250, 255), outline=(126, 234, 248, 255))
    d.polygon(p([(137, 119), (209, 101), (205, 190), (134, 207)]),
              fill=(232, 249, 250, 255), outline=(126, 234, 248, 255))

    # Lomo central y pequeñas líneas de página.
    d.line(p([(128, 112), (128, 220)]), fill=(37, 196, 231, 255), width=5*s)
    d.line(p([(47, 183), (113, 197)]), fill=(112, 193, 207, 170), width=2*s)
    d.line(p([(143, 197), (201, 183)]), fill=(112, 193, 207, 170), width=2*s)

    # Fotografías recortadas y superpuestas sobre las páginas.
    # Foto izquierda: paisaje abstracto.
    d.rounded_rectangle((48*s, 116*s, 105*s, 170*s), radius=5*s,
                        fill=(255, 255, 255, 255), outline=(34, 180, 218, 255), width=2*s)
    d.rectangle((54*s, 122*s, 99*s, 164*s), fill=(115, 218, 229, 255))
    d.ellipse((83*s, 127*s, 94*s, 138*s), fill=(255, 197, 126, 255))
    d.polygon(p([(54, 158), (68, 140), (78, 151), (87, 143), (99, 158)]),
              fill=(26, 151, 165, 255))

    # Foto derecha: tarjeta con figura/imagen sencilla.
    d.rounded_rectangle((151*s, 113*s, 199*s, 167*s), radius=5*s,
                        fill=(255, 255, 255, 255), outline=(34, 180, 218, 255), width=2*s)
    d.rectangle((157*s, 119*s, 193*s, 161*s), fill=(255, 207, 190, 255))
    d.ellipse((168*s, 124*s, 182*s, 138*s), fill=(255, 239, 213, 255))
    d.polygon(p([(157, 157), (169, 141), (178, 151), (186, 139), (193, 157)]),
              fill=(39, 168, 181, 255))

    # Una tercera ficha asoma por detrás, reforzando la idea de álbum de recortes.
    d.rounded_rectangle((104*s, 83*s, 161*s, 139*s), radius=5*s,
                        fill=(255, 255, 255, 255), outline=(45, 215, 245, 255), width=2*s)
    d.rectangle((110*s, 89*s, 155*s, 133*s), fill=(91, 194, 220, 255))
    d.ellipse((133*s, 94*s, 148*s, 109*s), fill=(255, 194, 142, 255))
    d.polygon(p([(110, 128), (122, 111), (133, 122), (143, 112), (155, 128)]),
              fill=(24, 127, 158, 255))

    # Esquinas de encuadre en una ficha: referencia sutil al recorte.
    corner = (255, 255, 255, 255)
    for x, y, dx, dy in [(110, 89, 1, 1), (155, 89, -1, 1),
                         (110, 133, 1, -1), (155, 133, -1, -1)]:
        d.line(p([(x, y + 8*dy), (x, y), (x + 8*dx, y)]),
               fill=corner, width=2*s, joint="curve")

    # Destello coral de Cambiador, conservado como firma visual.
    cx, cy = 199*s, 65*s
    star = []
    for i in range(8):
        a = -pi/2 + i*pi/4
        r = (24 if i % 2 == 0 else 6) * s
        star.append((cx + cos(a)*r, cy + sin(a)*r))
    d.polygon(star, fill=(255, 177, 150, 255))

    im = im.convert("RGB").resize((256, 256), Image.Resampling.LANCZOS)
    Path(destino).parent.mkdir(parents=True, exist_ok=True)
    im.save(destino, format="ICO",
            sizes=[(256,256), (128,128), (64,64), (48,48), (32,32), (16,16)])

if __name__ == "__main__":
    crear_icono()
