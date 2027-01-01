#!/usr/bin/env python3
"""
Suporte de mangueiras da lava-loucas - Opcao G
Ø15 (entrada, pesado, sempre cheio) em cima, perto do parafuso.
Ø21 (saida, leve) embaixo. Apenas 1 furo, no topo. Encaixe frontal (snap).

Requer: pip install trimesh manifold3d shapely numpy
Uso:    python3 gerar_suporte.py
Gera STLs para as distancias centro-a-centro em ESPACAMENTOS_MM.
Para a medida exata, ponha o valor medido em ESPACAMENTOS_MM e rode de novo.

Orientacao de impressao ja aplicada no STL: a face lateral plana
(placa e clipes alinhados desse lado) vai para baixo, sem suportes.
Essa assimetria lateral e intencional: o perfil dos clipes fica no
plano das camadas, o snap flexiona sem delaminar.
"""
import math, os, sys
sys.path.insert(0, os.path.expanduser("~/workspace/.pylibs"))
import numpy as np
import trimesh
from shapely.geometry import Polygon, box

# ---------------- parametros (mm) ----------------
ESPACAMENTOS_MM   = [30, 28]  # centro Ø15 -> centro Ø21; tubos entram pela lateral, sem folga de colocacao por cima
PARAFUSO_ACIMA_MM = 24.0          # centro do parafuso -> centro do Ø15 (estimativa da foto: ~24)
TUBO_SUPERIOR_MM  = 15.0          # entrada, pesado
TUBO_INFERIOR_MM  = 21.0          # saida, leve
FOLGA_DIAMETRO_MM = 1.0           # diametro interno do clipe = tubo + isto
ABERTURA_SUP_MM   = 13.5          # abertura do snap (menor que o tubo = trava)
ABERTURA_INF_MM   = 18.5
PAREDE_CLIPE_MM   = 2.8
LARGURA_CLIPE_SUP = 20.0          # clipe do pesado mais largo
LARGURA_CLIPE_INF = 18.0
PLACA_LARGURA_MM  = 26.0
PLACA_ESPESSURA   = 4.0
FURO_PARAFUSO_MM  = 4.5
ESCARIADO_MM      = 8.4           # diametro do escariado p/ cabeca do parafuso
ABERTURA_DESLOC_GRAUS = 20.0      # abertura deslocada p/ cima: labio inferior abraca mais e sustenta o peso
MAO_FRANCESA_LARGURA = 10.0       # apoio triangular embaixo de cada clipe
MAO_FRANCESA_QUEDA   = 9.0        # quanto o triangulo desce pela placa
# --------------------------------------------------

def setor_anular(centro_y, centro_z, r_int, r_ext, abertura):
    """Perfil (y,z) de um clipe em C com abertura para +z (frente)."""
    alfa = math.asin(min(0.99, (abertura / 2) / r_int))  # meio-angulo da abertura
    desloc = math.radians(ABERTURA_DESLOC_GRAUS)
    thetas = np.linspace(alfa + desloc, 2 * math.pi - alfa + desloc, 72)
    # theta medido a partir de +z, em direcao a +y
    ext = [(centro_y + r_ext * math.sin(t), centro_z + r_ext * math.cos(t)) for t in thetas]
    int_ = [(centro_y + r_int * math.sin(t), centro_z + r_int * math.cos(t)) for t in thetas[::-1]]
    return Polygon(ext + int_), (alfa, desloc)

def extruir_yz(poligono_yz, x_inicio, largura):
    """Extrude perfil (y,z) ao longo de x instalado."""
    m = trimesh.creation.extrude_polygon(poligono_yz, height=largura)
    # local (a,b,c) -> instalado (x=c+x_inicio, y=a, z=b)
    T = np.array([[0, 0, 1, x_inicio],
                  [1, 0, 0, 0],
                  [0, 1, 0, 0],
                  [0, 0, 0, 1]], dtype=float)
    m.apply_transform(T)
    return m

def cilindro_x(raio, x_inicio, largura, centro_y, centro_z):
    m = trimesh.creation.cylinder(radius=raio, height=largura, sections=32)
    m.apply_transform(trimesh.transformations.rotation_matrix(math.pi / 2, [0, 1, 0]))
    m.apply_translation([x_inicio + largura / 2, centro_y, centro_z])
    return m

def gerar(espacamento):
    x0 = -PLACA_LARGURA_MM / 2  # face plana alinhada (vai para a mesa)
    y_sup, y_inf = 0.0, -espacamento
    y_parafuso = PARAFUSO_ACIMA_MM
    y_topo = y_parafuso + 9
    y_base = y_inf - 23  # espaco p/ mao-francesa do clipe inferior

    partes = []
    # placa com cantos arredondados, perfil (x,y) extrudado em z
    placa = box(x0 + 6, y_base + 6, -x0 - 6, y_topo - 6).buffer(6, join_style=1)
    partes.append(trimesh.creation.extrude_polygon(placa, height=PLACA_ESPESSURA))

    clipes = [
        (y_sup, TUBO_SUPERIOR_MM, ABERTURA_SUP_MM, LARGURA_CLIPE_SUP),
        (y_inf, TUBO_INFERIOR_MM, ABERTURA_INF_MM, LARGURA_CLIPE_INF),
    ]
    for cy, tubo, abertura, largura in clipes:
        r_int = (tubo + FOLGA_DIAMETRO_MM) / 2
        r_ext = r_int + PAREDE_CLIPE_MM
        cz = PLACA_ESPESSURA + tubo / 2  # tubo encostado na frente da placa
        perfil, (alfa, desloc) = setor_anular(cy, cz, r_int, r_ext, abertura)
        partes.append(extruir_yz(perfil, x0, largura))
        # labios arredondados nas pontas do snap (abertura deslocada p/ cima)
        for theta in (alfa + desloc, -alfa + desloc):
            ly = cy + (r_int + PAREDE_CLIPE_MM / 2) * math.sin(theta)
            lz = cz + (r_int + PAREDE_CLIPE_MM / 2) * math.cos(theta)
            partes.append(cilindro_x(PAREDE_CLIPE_MM / 2, x0, largura, ly, lz))
        # mao-francesa embaixo do clipe: triangulo da placa ate sob o clipe,
        # sem invadir o vao interno nem travar o labio inferior
        y_braco = cy - r_ext + 2
        triangulo = Polygon([(y_braco, 2), (y_braco, cz + 2),
                             (y_braco - MAO_FRANCESA_QUEDA, 2)])
        partes.append(extruir_yz(triangulo, x0, MAO_FRANCESA_LARGURA))

    # nervura entre os clipes (face plana alinhada, 8 mm de largura)
    r_ext_sup = (TUBO_SUPERIOR_MM + FOLGA_DIAMETRO_MM) / 2 + PAREDE_CLIPE_MM
    r_ext_inf = (TUBO_INFERIOR_MM + FOLGA_DIAMETRO_MM) / 2 + PAREDE_CLIPE_MM
    ny0, ny1 = y_inf + r_ext_inf - 2, y_sup - r_ext_sup + 2
    if ny1 - ny0 > 3:
        nervura = trimesh.creation.box(extents=[8, ny1 - ny0, 3.5])
        nervura.apply_translation([x0 + 4, (ny0 + ny1) / 2, PLACA_ESPESSURA + 1.75])
        partes.append(nervura)

    corpo = trimesh.boolean.union(partes, engine="manifold")

    # furo unico + escariado
    furo = trimesh.creation.cylinder(radius=FURO_PARAFUSO_MM / 2, height=PLACA_ESPESSURA + 4, sections=48)
    furo.apply_translation([0, y_parafuso, PLACA_ESPESSURA / 2])
    cone = trimesh.creation.cone(radius=ESCARIADO_MM / 2, height=ESCARIADO_MM / 2, sections=48)
    cone.apply_transform(trimesh.transformations.rotation_matrix(math.pi, [1, 0, 0]))
    cone.apply_translation([0, y_parafuso, PLACA_ESPESSURA - ESCARIADO_MM / 4])
    corpo = trimesh.boolean.difference([corpo, furo, cone], engine="manifold")

    # orientacao de impressao: face plana (x=x0) para baixo
    # impressora: X = z instalado, Y = y instalado - y_base, Z = x instalado - x0
    T = np.array([[0, 0, 1, 0],
                  [0, 1, 0, -y_base],
                  [1, 0, 0, -x0],
                  [0, 0, 0, 1]], dtype=float)
    corpo.apply_transform(T)
    return corpo

if __name__ == "__main__":
    pasta = os.path.dirname(os.path.abspath(__file__))
    for esp in ESPACAMENTOS_MM:
        m = gerar(esp)
        nome = os.path.join(pasta, f"suporte-lava-loucas-G-v2-centros-{esp}mm.stl")
        m.export(nome)
        bb = m.bounds[1] - m.bounds[0]
        print(f"{os.path.basename(nome)}: watertight={m.is_watertight} "
              f"bbox={bb[0]:.1f}x{bb[1]:.1f}x{bb[2]:.1f} mm "
              f"volume_solido={m.volume/1000:.1f} cm3")
