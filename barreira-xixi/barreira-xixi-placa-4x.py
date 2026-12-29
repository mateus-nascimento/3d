# -*- coding: utf-8 -*-
"""Gera um único STL com 2 laterais Esquerdas e 2 Direitas em placa <= 180x180 mm,
ligadas por 3 aletas verticais apoiadas na mesa (Z=0) com braços a 45° e
pescoços finos destacáveis (estilo Slant 3D) em 6 alturas.

As peças Esquerda e Direita são lidas de impressao/barreira-xixi-impressao.FCStd,
mantendo barreira-xixi.py e barreira-xixi-impressao.py intactos.
"""
import FreeCAD as App
import MeshPart
import Part
import math
import os

ROOT = os.path.dirname(os.path.abspath(__file__))
OUT = os.environ.get("BARREIRA_SAIDA", os.path.join(ROOT, "impressao"))
os.makedirs(OUT, exist_ok=True)
SRC_FCSTD = os.path.join(OUT, "barreira-xixi-impressao.FCStd")
V = App.Vector

# ======================== Parâmetros principais ========================
BED_SIZE = 180.0
MAX_HEIGHT = 175.0

LEFT_ANGLE = -105.0
RIGHT_ANGLE = 105.0
PAIR_SPACING_X = 34.5   # distância X entre E1–E2 e entre D1–D2
MID_OFFSET_X = 86.5     # deslocamento X de D1 em relação a E1 (E1 em 0)

SUPPORT_Y = 85.0        # plano Y central (ponto mais estável entre as 4 placas)
TAB_HEIGHTS = [30.0, 56.0, 82.0, 108.0, 134.0, 165.0]  # 6 pontos de quebra

FIN_X = 1.4             # largura X da aleta vertical
FIN_Y = 2.0             # espessura Y da aleta vertical
FIN_TOP_MARGIN = 2.0    # sobra acima do ponto mais alto

FOOT_Z = 0.8            # altura da base de aderência na mesa (Z=0)
FOOT_Y_SIDE = 12.0      # comprimento Y do pé das aletas laterais (E1-E2, D1-D2)
FOOT_Y_MID = 20.0       # comprimento Y do pé da aleta central (E2-D1)
FOOT_X_SIDE = 2.6       # largura X do pé lateral (cabe com folga entre calha e aba)
FOOT_X_MID = 6.0        # largura X do pé central

ARM_Y = 1.0             # espessura Y da barra diagonal principal do braço
ARM_H = 3.0             # altura vertical Z da barra diagonal a 45° (muito mais leve que triângulo cheio)
NECK_Y = 0.50           # largura Y do pescoço destacável (1 linha)
NECK_H = 2.0            # altura Z do pescoço destacável
NECK_LEN = 1.2          # comprimento X do pescoço antes de entrar na parede
TAB_OVERLAP = 0.15      # penetração mínima na parede para Fuse estanque
# =======================================================================


def place_piece(shape, angle, dx):
    s = shape.copy()
    s.rotate(V(0, 0, 0), V(0, 0, 1), angle)
    bb = s.BoundBox
    s.translate(V(-bb.XMin + dx, -bb.YMin, -bb.ZMin))
    return s


def x_span_at(shape, y, z):
    """Retorna (x_min, x_max) da interseção do sólido com a linha horizontal em (y, z)."""
    probe = Part.makeBox(300.0, 0.02, 0.02, V(-50.0, y - 0.01, z - 0.01))
    inter = shape.common(probe)
    if not inter.Vertexes:
        return None
    xs = [v.Point.x for v in inter.Vertexes]
    return (min(xs), max(xs))


def make_arm(x_fin_face, x_target, z_hit, y_center, side):
    """Cria uma barra diagonal saindo da face da aleta (x_fin_face) até a peça
    (x_target), com arestas inferior e superior a exatamente 45° (zero overhang)
    e pescoço fino destacável no contato.

    side = -1 para braço indo em -X; side = +1 para braço indo em +X.
    """
    dist = abs(x_target - x_fin_face)
    if dist < 0.2:
        raise RuntimeError(f"Vão muito pequeno para braço em Z={z_hit}: {dist:.3f} mm")

    z_neck_top = z_hit + NECK_H / 2.0
    z_neck_bot = z_hit - NECK_H / 2.0
    z_root_bot = z_neck_bot - dist
    if z_root_bot < FOOT_Z - 1e-4:
        raise RuntimeError(
            f"Braço em Z={z_hit} (dist={dist:.2f}) desce abaixo da base da aleta: z_root_bot={z_root_bot:.2f}"
        )

    def xz_extrude(x_a, z_a_bot, z_a_top, x_b, z_b_bot, z_b_top, thickness_y):
        pts = [
            V(x_a, y_center - thickness_y / 2.0, z_a_bot),
            V(x_b, y_center - thickness_y / 2.0, z_b_bot),
            V(x_b, y_center - thickness_y / 2.0, z_b_top),
            V(x_a, y_center - thickness_y / 2.0, z_a_top),
            V(x_a, y_center - thickness_y / 2.0, z_a_bot),
        ]
        wire = Part.makePolygon(pts)
        face = Part.Face(wire)
        return face.extrude(V(0, thickness_y, 0))

    x_end = x_target + side * TAB_OVERLAP
    z_end_bot = z_neck_bot + TAB_OVERLAP   # mantém exatamente 45° até dentro da parede
    z_end_top = z_neck_top + TAB_OVERLAP
    if dist <= NECK_LEN + 0.3:
        # Vão curto (ex.: topo próximo à calha): todo o braço já tem largura de pescoço.
        return xz_extrude(
            x_fin_face, z_root_bot, z_root_bot + NECK_H,
            x_end, z_end_bot, z_end_top, NECK_Y,
        )

    x_neck_start = x_target - side * NECK_LEN
    z_neck_start_bot = z_neck_bot - NECK_LEN
    z_neck_start_top = z_neck_top - NECK_LEN
    body = xz_extrude(
        x_fin_face, z_root_bot, z_root_bot + ARM_H,
        x_neck_start, z_neck_start_bot, z_neck_start_bot + ARM_H, ARM_Y,
    )
    neck = xz_extrude(
        x_neck_start, z_neck_start_bot, z_neck_start_top,
        x_end, z_end_bot, z_end_top, NECK_Y,
    )
    return body.fuse(neck)


def check_overhangs(shape, label, max_deg=45.0):
    worst = 0.0
    worst_info = None
    for fi, face in enumerate(shape.Faces):
        bb = face.BoundBox
        if bb.ZMax < 1e-4:
            continue
        umin, umax, vmin, vmax = face.ParameterRange
        us = [umin + (umax - umin) * k / 4.0 for k in range(5)]
        vs = [vmin + (vmax - vmin) * k / 4.0 for k in range(5)]
        for u in us:
            for v in vs:
                try:
                    n = face.normalAt(u, v)
                except Exception:
                    continue
                if n.z < -1e-6:
                    deg = math.degrees(math.atan2(-n.z, math.hypot(n.x, n.y)))
                    if deg > worst:
                        worst = deg
                        worst_info = (fi, bb.XMin, bb.YMin, bb.ZMin, bb.ZMax)
                    if deg > max_deg + 0.05:
                        raise RuntimeError(
                            f"Overhang acima de {max_deg}° em {label} face {fi}: {deg:.2f}° "
                            f"(x~{bb.XMin:.1f}, y~{bb.YMin:.1f}, z={bb.ZMin:.2f}..{bb.ZMax:.2f})"
                        )
    print(f"{label}: pior overhang fora da mesa = {worst:.4f}° ({worst_info})", flush=True)


# 1. Carregar peças originais de barreira-xixi-impressao.FCStd
if not os.path.exists(SRC_FCSTD):
    raise RuntimeError(f"Arquivo base não encontrado: {SRC_FCSTD}")

src_doc = App.openDocument(SRC_FCSTD)
esq_raw = src_doc.getObject("Esquerda").Shape.copy()
dir_raw = src_doc.getObject("Direita").Shape.copy()
App.closeDocument(src_doc.Name)

# 2. Posicionar as 4 peças em layout simétrico <= 180 x 180 mm
e1 = place_piece(esq_raw, LEFT_ANGLE, 0.0)
e2 = place_piece(esq_raw, LEFT_ANGLE, PAIR_SPACING_X)
d1 = place_piece(dir_raw, RIGHT_ANGLE, MID_OFFSET_X)
d2 = place_piece(dir_raw, RIGHT_ANGLE, MID_OFFSET_X + PAIR_SPACING_X)

pieces = [("E1", e1), ("E2", e2), ("D1", d1), ("D2", d2)]
pieces_vol = sum(sh.Volume for _, sh in pieces)

# Verificar zero colisão entre os 6 pares de placas originais
print("=== Verificando colisões entre as 4 placas ===", flush=True)
for i in range(len(pieces)):
    for j in range(i + 1, len(pieces)):
        n1, s1 = pieces[i]
        n2, s2 = pieces[j]
        v = s1.common(s2).Volume
        if v > 1e-5:
            raise RuntimeError(f"Colisão entre {n1} e {n2}: {v:.6f} mm³")
print("OK: 0 colisões entre os 6 pares de placas.", flush=True)

# 3. Calcular posição X livre de cada uma das 3 aletas em Y = SUPPORT_Y
gaps = [
    ("E1_E2", e1, e2, FOOT_X_SIDE, FOOT_Y_SIDE),
    ("E2_D1", e2, d1, FOOT_X_MID, FOOT_Y_MID),
    ("D1_D2", d1, d2, FOOT_X_SIDE, FOOT_Y_SIDE),
]

support_shapes = []
print("=== Construindo aletas e braços destacáveis ===", flush=True)
fin_top = max(TAB_HEIGHTS) + FIN_TOP_MARGIN
if fin_top > MAX_HEIGHT:
    raise RuntimeError(f"Aleta excede altura máxima: {fin_top:.2f} mm")

for gname, left_sh, right_sh, foot_x, foot_y in gaps:
    # Em Z=0..175, achar o maior X da peça da esquerda e o menor X da peça da direita em Y=SUPPORT_Y
    left_max_x = -1e9
    right_min_x = 1e9
    for z_probe in [0.2, 3.0, 6.0] + TAB_HEIGHTS:
        ls = x_span_at(left_sh, SUPPORT_Y, z_probe)
        rs = x_span_at(right_sh, SUPPORT_Y, z_probe)
        if ls is None or rs is None:
            raise RuntimeError(f"Sem interseção em {gname} para Y={SUPPORT_Y}, Z={z_probe}")
        left_max_x = max(left_max_x, ls[1])
        right_min_x = min(right_min_x, rs[0])

    clear_gap = right_min_x - left_max_x
    x_fin = (left_max_x + right_min_x) / 2.0
    print(
        f"Aleta {gname}: X_fin={x_fin:.3f} mm | vão mínimo livre={clear_gap:.3f} mm "
        f"(esquerda <= {left_max_x:.3f}, direita >= {right_min_x:.3f})",
        flush=True,
    )
    if clear_gap < FIN_X + 0.8:
        raise RuntimeError(f"Vão insuficiente para aleta {gname}: {clear_gap:.3f} mm")

    # Ajustar foot_x se necessário para não tocar aba/calha em Z=0
    eff_foot_x = min(foot_x, clear_gap - 0.8)
    fin_body = Part.makeBox(
        FIN_X,
        FIN_Y,
        fin_top,
        V(x_fin - FIN_X / 2.0, SUPPORT_Y - FIN_Y / 2.0, 0.0),
    )
    foot = Part.makeBox(
        eff_foot_x,
        foot_y,
        FOOT_Z,
        V(x_fin - eff_foot_x / 2.0, SUPPORT_Y - foot_y / 2.0, 0.0),
    )
    # Chanfro sutil na base do pé não é necessário (0.8 mm é parede vertical na mesa)
    for pname, psh in [(f"{gname}_esq", left_sh), (f"{gname}_dir", right_sh)]:
        c_vol = foot.common(psh).Volume
        if c_vol > 1e-5:
            raise RuntimeError(f"Pé da aleta {gname} colide com {pname}: {c_vol:.4f} mm³")
        c_fin = fin_body.common(psh).Volume
        if c_fin > 1e-5:
            raise RuntimeError(f"Aleta {gname} colide com {pname}: {c_fin:.4f} mm³")

    support_parts = [fin_body, foot]
    for z_hit in TAB_HEIGHTS:
        ls = x_span_at(left_sh, SUPPORT_Y, z_hit)
        rs = x_span_at(right_sh, SUPPORT_Y, z_hit)
        arm_l = make_arm(x_fin - FIN_X / 2.0, ls[1], z_hit, SUPPORT_Y, -1)
        arm_r = make_arm(x_fin + FIN_X / 2.0, rs[0], z_hit, SUPPORT_Y, +1)
        support_parts.extend([arm_l, arm_r])
        print(
            f"  Z={z_hit:5.1f}: braço esq {x_fin - FIN_X/2:.2f}->{ls[1]:.2f} "
            f"(d={x_fin - FIN_X/2 - ls[1]:.2f}) | braço dir {x_fin + FIN_X/2:.2f}->{rs[0]:.2f} "
            f"(d={rs[0] - (x_fin + FIN_X/2):.2f})",
            flush=True,
        )

    fin_solid = support_parts[0]
    for sp in support_parts[1:]:
        fin_solid = fin_solid.fuse(sp)
    support_shapes.append((gname, fin_solid))

# 4. Fundir as 4 placas + 3 aletas em um único sólido válido
print("=== Fundindo conjunto final em sólido único ===", flush=True)
combined = pieces[0][1]
for _, sh in pieces[1:]:
    combined = combined.fuse(sh)
for _, sh in support_shapes:
    combined = combined.fuse(sh)
combined = combined.removeSplitter()

# Normalizar ZMin=0, XMin=0, YMin=0
bb = combined.BoundBox
combined.translate(V(-bb.XMin, -bb.YMin, -bb.ZMin))
bb = combined.BoundBox

print(
    f"Sólido final: valid={combined.isValid()} solids={len(combined.Solids)} "
    f"volume={combined.Volume:.2f} mm³",
    flush=True,
)
support_vol = combined.Volume - pieces_vol
print(
    f"Volume das 4 placas: {pieces_vol:.2f} mm³ | Volume dos suportes: {support_vol:.2f} mm³ "
    f"(+{support_vol / pieces_vol * 100:.2f}%, ~{support_vol * 0.00124:.2f} g PLA)",
    flush=True,
)
if combined.isNull() or not combined.isValid() or len(combined.Solids) != 1:
    raise RuntimeError(f"Sólido final inválido ou fragmentado (solids={len(combined.Solids)})")

print(
    f"Bounding box final: {bb.XLength:.2f} x {bb.YLength:.2f} x {bb.ZLength:.2f} mm "
    f"(folga X: {(BED_SIZE - bb.XLength)/2:.2f} mm/lado | folga Y: {(BED_SIZE - bb.YLength)/2:.2f} mm/lado)",
    flush=True,
)
if bb.XLength > BED_SIZE or bb.YLength > BED_SIZE or bb.ZLength > MAX_HEIGHT + 1e-4:
    raise RuntimeError("Conjunto excede os limites da impressora (180x180x175 mm)")

check_overhangs(combined, "Placa_4x", 45.0)

# Checar área apoiada em Z=0
bed_faces = [f for f in combined.Faces if f.BoundBox.ZMax < 1e-4 and abs(f.BoundBox.ZMin) < 1e-4]
print(f"Área total apoiada na mesa (Z=0): {sum(f.Area for f in bed_faces):.2f} mm²", flush=True)

# 5. Exportar FCStd e STL
doc = App.newDocument("BarreiraXixiPlaca4x")
sheet = doc.addObject("Spreadsheet::Sheet", "Params")
sheet.Label = "Parâmetros da placa 4x"
param_rows = [
    ("Ângulo das Esquerdas (°)", str(LEFT_ANGLE)),
    ("Ângulo das Direitas (°)", str(RIGHT_ANGLE)),
    ("Espaçamento do par X (mm)", str(PAIR_SPACING_X)),
    ("Deslocamento central D1 X (mm)", str(MID_OFFSET_X)),
    ("Plano Y das aletas (mm)", str(SUPPORT_Y)),
    ("Alturas dos pontos Z (mm)", ", ".join(str(z) for z in TAB_HEIGHTS)),
    ("Espessura X da aleta (mm)", str(FIN_X)),
    ("Espessura Y da aleta (mm)", str(FIN_Y)),
    ("Altura da base do pé (mm)", str(FOOT_Z)),
    ("Largura do pescoço Y (mm)", str(NECK_Y)),
    ("Altura do pescoço Z (mm)", str(NECK_H)),
    ("Comprimento do pescoço X (mm)", str(NECK_LEN)),
    ("Penetração Fuse (mm)", str(TAB_OVERLAP)),
]
sheet.set("A1", "Parâmetro")
sheet.set("B1", "Valor")
for idx, (k, v) in enumerate(param_rows, 2):
    sheet.set(f"A{idx}", k)
    sheet.set(f"B{idx}", v)
sheet.setColumnWidth("A", 280)
sheet.setColumnWidth("B", 220)

obj = doc.addObject("Part::Feature", "Placa4xLateraisSuporte")
obj.Label = "Placa 4x laterais com suportes destacáveis"
obj.Shape = combined
doc.recompute()

fcstd_path = os.path.join(OUT, "barreira-xixi-placa-4x.FCStd")
doc.saveAs(fcstd_path)

stl_path = os.path.join(OUT, "Placa_4x_Laterais_Suporte.stl")
mesh = MeshPart.meshFromShape(
    Shape=combined, LinearDeflection=0.06, AngularDeflection=0.12, Relative=False
)
if not mesh.isSolid():
    raise RuntimeError("Malha STL aberta!")
mesh.write(stl_path)

print(f"Exportado com sucesso:\n  {fcstd_path}\n  {stl_path}", flush=True)
