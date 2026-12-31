# -*- coding: utf-8 -*-
"""Gera a barreira já invertida para impressão (aba na mesa, calha no topo).

Z=0 é a face inteira da aba horizontal (10 mm + espessura da parede), que
apoia diretamente na mesa sem auto-orientação. No topo fica a calha em U
aberta para cima, sustentada por um triângulo sólido cuja aresta inferior
sai da parede a exatamente 45° e termina na perna externa do U, mantendo
pelo menos uma espessura de parede de material abaixo de todo o semicírculo.

A união das três peças é feita no mesmo plano (Y=0..WallThickness), sem
lingueta nem degrau. GlueGap fica apenas na direção do comprimento (X).
"""
import FreeCAD as App
import MeshPart
import Part
import math
import os
import re
import sys

ONLY_CENTRAL = ("--only-central" in sys.argv) or (
    os.environ.get("BARREIRA_APENAS_CENTRAL") == "1"
)

OUT = os.environ.get(
    "BARREIRA_SAIDA",
    os.path.join(os.path.dirname(os.path.abspath(__file__)), "impressao"),
)
os.makedirs(OUT, exist_ok=True)
V = App.Vector

doc = App.newDocument("BarreiraXixiImpressao")
params = doc.addObject("Spreadsheet::Sheet", "Params")
params.Label = "Parâmetros (editar células B)"

# (label, fórmula ou valor usando aliases, alias)
raw_rows = [
    (
        "Altura da parede reta até a rampa a 45°",
        "=TotalHeight - ChannelDepth - ChannelWidth / 2 - sqrt(2) * (ChannelWidth / 2 + WallThickness)",
        "WallHeight",
    ),
    ("Espessura da parede", "0.50 mm", "WallThickness"),
    ("Comprimento de cada lateral", "160 mm", "PieceLength"),
    ("Sobreposição nominal original", "20 mm", "Overlap"),
    ("Raio do percurso", "85 mm", "CornerRadius"),
    ("Arco de cada retorno", "80 mm", "ReturnArc"),
    ("Projeção horizontal da aba", "=TopLeg", "TopWidth"),
    ("Largura nominal da borda da caixa", "20 mm", "RimWidth"),
    ("Folga adicional por lado", "0 mm", "RimClearance"),
    ("Profundidade das pernas da calha", "12 mm", "ChannelDepth"),
    ("Folga de cola no comprimento", "0.2 mm", "GlueGap"),
    ("Largura da aba horizontal na mesa", "10 mm", "TopLeg"),
    ("Comprimento montado", "=2 * PieceLength + CentralWidth - 2 * Overlap", "TotalLength"),
    ("Trecho reto total", "=TotalLength - 2 * ReturnArc", "StraightLength"),
    ("Trecho reto de uma lateral", "=PieceLength - ReturnArc", "SideStraight"),
    ("Início da central", "=SideStraight - Overlap", "CenterStart"),
    ("Fim da central", "=CenterStart + CentralWidth", "CenterEnd"),
    ("Início do trecho reto direito", "=StraightLength - SideStraight", "RightStart"),
    ("Abertura interna da calha", "=RimWidth + 2 * RimClearance", "ChannelWidth"),
    ("Ângulo de retorno (graus)", "=ReturnArc / CornerRadius * 180 / pi", "TurnDegrees"),
    ("Largura total da central", "115 mm", "CentralWidth"),
    ("Volume da impressora (A1 Mini)", "180 mm", "PrintSize"),
    ("Altura total do sólido", "=PrintSize - PrintMargin", "TotalHeight"),
    ("Folga de altura na impressão", "5 mm", "PrintMargin"),
    ("Altura da rampa a 45°", "=ChannelWidth + WallThickness", "RampHeight"),
    ("Cateto do chanfro na aba (45°)", "5 mm", "ChamferSize"),
    ("Lingueta de colagem por lado da central", "22 mm", "CentralTabLen"),
    ("Altura da lingueta da central", "130 mm", "CentralTabHeight"),
    ("Comprimento total da central", "=CentralWidth + 2 * CentralTabLen", "CentralTotalWidth"),
]

cell_of = {alias: f"B{i}" for i, (_, _, alias) in enumerate(raw_rows, 2)}
alias_pattern = re.compile(
    r"\b(" + "|".join(sorted(cell_of.keys(), key=len, reverse=True)) + r")\b"
)

params.set("A1", "Parâmetro")
params.set("B1", "Valor")
for i, (label, value, alias) in enumerate(raw_rows, 2):
    if value.startswith("="):
        value = "=" + alias_pattern.sub(lambda m: cell_of[m.group(1)], value[1:])
    params.set(f"A{i}", label)
    params.set(f"B{i}", value)
    params.setAlias(f"B{i}", alias)
params.setColumnWidth("A", 340)
params.setColumnWidth("B", 130)
doc.recompute()


def expr(s):
    return alias_pattern.sub(lambda m: f"Params.{m.group(1)}", s)


def setexpr(obj, prop, formula):
    obj.setExpression(prop, expr(formula))


def make(typ, name, label):
    o = doc.addObject(typ, name)
    o.Label = label
    return o


profile_group = doc.addObject("App::DocumentObjectGroup", "ProfileGroup")
profile_group.Label = "Seção transversal e percurso"
ops = doc.addObject("App::DocumentObjectGroup", "Operations")
ops.Label = "Operações paramétricas"
final_group = doc.addObject("App::DocumentObjectGroup", "Pieces")
final_group.Label = "Peças para impressão"

T = "WallThickness"
W = "ChannelWidth"
D = "ChannelDepth"
H = "TotalHeight"
HW = "WallHeight"
RH = "RampHeight"
L = "TopLeg"
C = "ChamferSize"

ramp_top = f"({HW} + {RH})"
channel_center_y = f"({T} + {W} / 2)"
channel_center_z = f"({H} - {D})"
inner_r = f"({W} / 2)"
outer_y = f"({W} + 2 * {T})"
inner_right_y = f"({W} + {T})"

# Seção da lateral já invertida para impressão:
# - Z=0: aba horizontal (-TopLeg .. WallThickness) apoiada na mesa.
# - Y=0: face lisa contínua (lado da fita e união com a central), com chanfro
#   contínuo de ChamferSize a 45° na dobra de 90° com a aba.
# - Y=WallThickness..WallThickness*2+ChannelWidth: calha em U aberta no topo
#   sobre triângulo sólido cuja base externa sobe a 45°.
lines = [
    (f"-{L}", "0 mm", T, "0 mm"),
    (T, "0 mm", T, HW),
    (T, HW, outer_y, ramp_top),
    (outer_y, ramp_top, outer_y, H),
    (outer_y, H, inner_right_y, H),
    (inner_right_y, H, inner_right_y, channel_center_z),
    (T, channel_center_z, T, H),
    (T, H, "0 mm", H),
    ("0 mm", H, "0 mm", f"({T} + {C})"),
    ("0 mm", f"({T} + {C})", f"-{C}", T),
    (f"-{C}", T, f"-{L}", T),
    (f"-{L}", T, f"-{L}", "0 mm"),
]
arcs = [
    # Semicírculo interno côncavo (fundo do U), aberto para cima (+Z).
    (channel_center_y, channel_center_z, inner_r, 180, 360),
]

rot = App.Rotation(V(0, 1, 0), V(0, 0, 1), V(1, 0, 0), "ZXY")


def profile(xexpr, suffix):
    edges = []
    for n, (y1, z1, y2, z2) in enumerate(lines):
        o = make("Part::Line", f"Line{suffix}{n}", f"Segmento da seção {suffix} {n + 1}")
        for prop, val in [("X1", xexpr), ("X2", xexpr), ("Y1", y1), ("Y2", y2), ("Z1", z1), ("Z2", z2)]:
            setexpr(o, prop, val)
        profile_group.addObject(o)
        edges.append(o)
    for n, (cy, cz, r, ang1, ang2) in enumerate(arcs):
        o = make("Part::Circle", f"Arc{suffix}{n}", f"Arco da seção {suffix} {n + 1}")
        o.Placement = App.Placement(V(0, 0, 0), rot)
        for prop, val in [("Placement.Base.x", xexpr), ("Placement.Base.y", cy), ("Placement.Base.z", cz), ("Radius", r)]:
            setexpr(o, prop, val)
        o.Angle1 = ang1
        o.Angle2 = ang2
        profile_group.addObject(o)
        edges.append(o)
    f = make("Part::Face", f"Section{suffix}", f"Seção fechada {suffix}")
    f.Sources = edges
    profile_group.addObject(f)
    doc.recompute()
    if f.Shape.isNull() or not f.Shape.isValid():
        raise RuntimeError("Falha na seção " + suffix)
    return f


p0 = profile("0 mm", "Esquerda")
p1 = profile("StraightLength", "Direita")


def extrusion(base, length, name, label):
    o = make("Part::Extrusion", name, label)
    o.Base = base
    o.Dir = V(1, 0, 0)
    o.DirMode = "Custom"
    o.Solid = True
    setexpr(o, "LengthFwd", length)
    ops.addObject(o)
    return o


straight = extrusion(p0, "StraightLength", "StraightSweep", "Varredura reta da seção")


def revolution(base, xexpr, axis, name, label):
    o = make("Part::Revolution", name, label)
    o.Source = base
    o.Axis = V(0, 0, axis)
    o.Base = V(0, 0, 0)
    setexpr(o, "Base.x", xexpr)
    setexpr(o, "Base.y", "-CornerRadius")
    setexpr(o, "Angle", "TurnDegrees")
    o.Solid = True
    ops.addObject(o)
    return o


al = revolution(p0, "0 mm", 1, "LeftArc", "Varredura circular esquerda")
ar = revolution(p1, "StraightLength", -1, "RightArc", "Varredura circular direita")


def box(name, x, l, y, w, z, h):
    o = make("Part::Box", name, name)
    for prop, val in [
        ("Placement.Base.x", x),
        ("Placement.Base.y", y),
        ("Placement.Base.z", z),
        ("Length", l),
        ("Width", w),
        ("Height", h),
    ]:
        setexpr(o, prop, val)
    ops.addObject(o)
    return o


big = "(TotalHeight + StraightLength + CornerRadius + 50 mm)"
z0 = f"-{big}"
span = f"2 * {big}"


def common(a, b, name, label):
    o = make("Part::Common", name, label)
    o.Base = a
    o.Tool = b
    ops.addObject(o)
    return o


def fuse(a, b, name, label):
    o = make("Part::Fuse", name, label)
    o.Base = a
    o.Tool = b
    o.Refine = True
    ops.addObject(o)
    return o


def cut(a, b, name, label):
    o = make("Part::Cut", name, label)
    o.Base = a
    o.Tool = b
    o.Refine = True
    ops.addObject(o)
    return o


# Cada lateral termina onde a central começa, com GlueGap apenas em X.
bl = box("StockLeft", "0 mm", "SideStraight", f"-{big}", span, z0, span)
br = box("StockRight", "RightStart", "SideStraight", f"-{big}", span, z0, span)
sl = common(straight, bl, "StraightLeft", "Reta esquerda")
sr = common(straight, br, "StraightRight", "Reta direita")
left_raw = fuse(sl, al, "RawLeft", "Lateral esquerda antes do corte")
right_raw = fuse(sr, ar, "RawRight", "Lateral direita antes do corte")

trim_len = "(Overlap + GlueGap + 1 mm)"
remove_l = box("TrimLeft", "CenterStart - GlueGap", trim_len, f"-{big}", span, z0, span)
remove_r = box("TrimRight", "RightStart - 1 mm", trim_len, f"-{big}", span, z0, span)
left_final = cut(left_raw, remove_l, "Esquerda", "Esquerda")
right_final = cut(right_raw, remove_r, "Direita", "Direita")

# Central sem calha, com a mesma aba horizontal, mesmo chanfro a 45°, mesma altura e topo reto.
central_points = [
    (f"-{L}", "0 mm"),
    (T, "0 mm"),
    (T, H),
    ("0 mm", H),
    ("0 mm", f"({T} + {C})"),
    (f"-{C}", T),
    (f"-{L}", T),
]
central_edges = []
for i, (a, b) in enumerate(zip(central_points, central_points[1:] + central_points[:1])):
    e = make("Part::Line", f"PerfilCentral{i + 1}", f"Perfil central {i + 1}")
    for prop, val in [
        ("X1", "CenterStart"),
        ("X2", "CenterStart"),
        ("Y1", a[0]),
        ("Z1", a[1]),
        ("Y2", b[0]),
        ("Z2", b[1]),
    ]:
        setexpr(e, prop, val)
    profile_group.addObject(e)
    central_edges.append(e)
central_face = make("Part::Face", "SecaoCentral", "Seção da central")
central_face.Sources = central_edges
profile_group.addObject(central_face)
if ONLY_CENTRAL:
    center_core = extrusion(central_face, "CentralWidth", "CentralMiolo", "Miolo da central")
    tab_c_l = box("CentralTabLeft", "CenterStart - CentralTabLen", "CentralTabLen", "0 mm", T, "0 mm", "CentralTabHeight")
    tab_c_r = box("CentralTabRight", "CenterEnd", "CentralTabLen", "0 mm", T, "0 mm", "CentralTabHeight")
    center_with_l = fuse(center_core, tab_c_l, "CentralComAbaEsq", "Central com lingueta esquerda")
    center_final = fuse(center_with_l, tab_c_r, "Central", "Central")
else:
    center_final = extrusion(central_face, "CentralWidth", "Central", "Central")

finals = [left_final, center_final, right_final]
for o in finals:
    ops.removeObject(o)
    final_group.addObject(o)
doc.recompute()

for o in doc.Objects:
    if hasattr(o, "Visibility"):
        o.Visibility = False
for o in finals:
    o.Visibility = True
params.Visibility = False
doc.recompute()

print("=== Parâmetros calculados ===", flush=True)
for alias in (
    "TotalHeight",
    "WallHeight",
    "RampHeight",
    "ChannelDepth",
    "ChannelWidth",
    "WallThickness",
    "TopLeg",
    "ChamferSize",
    "GlueGap",
    "CentralTabLen",
    "CentralTabHeight",
    "CentralTotalWidth",
):
    print(f"{alias} = {float(getattr(params, alias)):.4f} mm", flush=True)

c_val = float(params.ChamferSize)
if c_val <= 0 or c_val > float(params.TopLeg):
    raise RuntimeError(f"ChamferSize fora do intervalo (0, TopLeg]: {c_val:.4f} mm")

if float(params.CentralTabHeight) > float(params.WallHeight):
    raise RuntimeError("CentralTabHeight ultrapassa WallHeight (invadiria a rampa da calha)")

t_val = float(params.WallThickness)

# Checagem global de overhangs em todas as peças (faces voltadas para baixo fora de Z=0).
def check_overhangs(shape, label, max_deg=45.0):
    worst = 0.0
    for fi, face in enumerate(shape.Faces):
        bb = face.BoundBox
        if bb.ZMax < 1e-4:
            # Face apoiada diretamente na mesa (Z=0).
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
                    horiz = math.hypot(n.x, n.y)
                    deg = math.degrees(math.atan2(-n.z, horiz))
                    if deg > worst:
                        worst = deg
                    if deg > max_deg + 0.01:
                        raise RuntimeError(
                            f"Overhang acima de {max_deg}° em {label} face {fi}: {deg:.2f}° (z~{bb.ZMin:.2f})"
                        )
    print(f"{label}: pior overhang fora da mesa = {worst:.4f}°", flush=True)


max_z_allowed = float(params.TotalHeight)
bed = float(params.PrintSize)

if ONLY_CENTRAL:
    sh = center_final.Shape
    print(center_final.Label, "valid", sh.isValid(), "solids", len(sh.Solids), "volume", f"{sh.Volume:.2f}", flush=True)
    if sh.isNull() or not sh.isValid() or len(sh.Solids) != 1 or sh.Volume <= 0:
        raise RuntimeError("Sólido inválido: " + center_final.Label)
    expected_len = float(params.CentralTotalWidth)
    actual_len = sh.BoundBox.XLength
    print(f"Comprimento total da central: {actual_len:.4f} mm (esperado {expected_len:.4f} mm)", flush=True)
    if abs(actual_len - expected_len) > 0.01:
        raise RuntimeError("Comprimento da central diferente de CentralTotalWidth")
    folga_calha = float(params.WallHeight) - float(params.CentralTabHeight)
    print(f"Folga vertical até início da rampa da calha: {folga_calha:.4f} mm", flush=True)
    bed_faces = [f for f in sh.Faces if f.BoundBox.ZMax < 1e-4 and abs(f.BoundBox.ZMin) < 1e-4]
    bed_area = sum(f.Area for f in bed_faces)
    print(f"Área apoiada na mesa (Z=0) Central: {bed_area:.2f} mm²", flush=True)
    if bed_area <= 0:
        raise RuntimeError("Sem face apoiada em Z=0 em Central")
    zmin = min(v.Point.z for v in sh.Vertexes)
    zmax = max(v.Point.z for v in sh.Vertexes)
    print("Central Z min/max", f"{zmin:.4f}/{zmax:.4f}", "bbox original", sh.BoundBox, flush=True)
    if abs(zmin) > 1e-4:
        raise RuntimeError(f"Base fora de Z=0 em Central: {zmin}")
    if zmax > max_z_allowed + 1e-4:
        raise RuntimeError(f"Altura excede {max_z_allowed} mm em Central: {zmax}")
    check_overhangs(sh, "Central", 45.0)
    candidates = []
    for angle in range(-45, 46, 3):
        rotated = sh.copy()
        rotated.rotate(V(0, 0, 0), V(0, 0, 1), angle)
        bounds = rotated.BoundBox
        candidates.append((max(bounds.XLength, bounds.YLength), abs(angle), angle))
    angle = min(candidates)[2]
    sh_rot = sh.copy()
    sh_rot.rotate(V(0, 0, 0), V(0, 0, 1), angle)
    bb = sh_rot.BoundBox
    print("Central rotacao STL", angle, "bbox", f"{bb.XLength:.2f} x {bb.YLength:.2f} x {bb.ZLength:.2f}", flush=True)
    if bb.XLength + 10 > bed + 0.001 or bb.YLength + 10 > bed + 0.001 or bb.ZLength > bed + 0.001:
        raise RuntimeError("Peça excede a mesa com brim: Central")
    mesh = MeshPart.meshFromShape(Shape=sh_rot, LinearDeflection=0.06, AngularDeflection=0.12, Relative=False)
    if not mesh.isSolid():
        raise RuntimeError("Malha aberta: Central")
    mesh.translate(-bb.XMin, -bb.YMin, -bb.ZMin)
    out_stl = os.path.join(OUT, "Placa_Central.stl")
    mesh.write(out_stl)
    print("Placa_Central.stl atualizada (laterais e FCStd preservados):", out_stl, flush=True)
    sys.exit(0)

# Checagem da seção: folga mínima entre semicírculo interno do U e rampa a 45°.
ramp_edge = doc.getObject("LineEsquerda2").Shape.Edges[0]
arc_edge = doc.getObject("ArcEsquerda0").Shape.Edges[0]
clearance = arc_edge.distToShape(ramp_edge)[0]
print(f"Folga mínima U interno <-> rampa 45°: {clearance:.4f} mm (mínimo {t_val:.4f} mm)", flush=True)
if clearance < t_val - 1e-4:
    raise RuntimeError(f"Folga entre semicírculo interno e rampa insuficiente: {clearance:.4f} mm")

# Checagem de ângulo da rampa da seção.
rp0 = ramp_edge.Vertexes[0].Point
rp1 = ramp_edge.Vertexes[1].Point
ramp_angle = math.degrees(math.atan2(abs(rp1.y - rp0.y), abs(rp1.z - rp0.z)))
print(
    f"Rampa: ({rp0.y:.2f}, {rp0.z:.2f}) -> ({rp1.y:.2f}, {rp1.z:.2f}) | ângulo c/ vertical: {ramp_angle:.4f}°",
    flush=True,
)
if ramp_angle > 45.001 or abs(ramp_angle - 45.0) > 0.01:
    raise RuntimeError(f"Aresta externa da calha deve ser <= 45° (obtido {ramp_angle:.4f}°)")

# Checagem de sólidos válidos e sem interferência.
for o in finals:
    sh = o.Shape
    print(o.Label, "valid", sh.isValid(), "solids", len(sh.Solids), "volume", f"{sh.Volume:.2f}", flush=True)
    if sh.isNull() or not sh.isValid() or len(sh.Solids) != 1 or sh.Volume <= 0:
        raise RuntimeError("Sólido inválido: " + o.Label)

for a, b in [(left_final, center_final), (center_final, right_final), (left_final, right_final)]:
    v = a.Shape.common(b.Shape).Volume
    print("Interseção", a.Label, b.Label, v, flush=True)
    if v > 1e-5:
        raise RuntimeError(f"Interferência entre peças: {a.Label} e {b.Label}")

# Checagem de folga no comprimento (GlueGap) e ausência de degrau em Y.
gap_left = center_final.Shape.BoundBox.XMin - left_final.Shape.BoundBox.XMax
gap_right = right_final.Shape.BoundBox.XMin - center_final.Shape.BoundBox.XMax
print(f"Folga X esquerda-central: {gap_left:.4f} mm | central-direita: {gap_right:.4f} mm", flush=True)
if abs(gap_left - float(params.GlueGap)) > 0.01 or abs(gap_right - float(params.GlueGap)) > 0.01:
    raise RuntimeError("Folga longitudinal diferente de GlueGap")

# Checagem explícita da área de apoio em Z=0 e alinhamento no plano Y=0 na união.
for o, name in zip(finals, ["Esquerda", "Central", "Direita"]):
    bed_faces = [f for f in o.Shape.Faces if f.BoundBox.ZMax < 1e-4 and abs(f.BoundBox.ZMin) < 1e-4]
    bed_area = sum(f.Area for f in bed_faces)
    print(f"Área apoiada na mesa (Z=0) {name}: {bed_area:.2f} mm²", flush=True)
    if bed_area <= 0:
        raise RuntimeError(f"Sem face apoiada em Z=0 em {name}")
y_plane_left = [v.Point.y for v in left_final.Shape.Vertexes if abs(v.Point.x - left_final.Shape.BoundBox.XMax) < 1e-3 and v.Point.z > t_val + c_val + 1e-3]
y_plane_center = [v.Point.y for v in center_final.Shape.Vertexes if v.Point.z > t_val + c_val + 1e-3]
y_plane_right = [v.Point.y for v in right_final.Shape.Vertexes if abs(v.Point.x - right_final.Shape.BoundBox.XMin) < 1e-3 and v.Point.z > t_val + c_val + 1e-3]
if abs(min(y_plane_left) - min(y_plane_center)) > 1e-4 or abs(min(y_plane_right) - min(y_plane_center)) > 1e-4:
    raise RuntimeError("Degrau encontrado no plano da parede (Y=0) na união")
print(f"Plano da parede na união Y_min: esq={min(y_plane_left):.4f}, ctr={min(y_plane_center):.4f}, dir={min(y_plane_right):.4f} mm", flush=True)

for o, name in zip(finals, ["Esquerda", "Central", "Direita"]):
    original = o.Shape
    zmin = min(v.Point.z for v in original.Vertexes)
    zmax = max(v.Point.z for v in original.Vertexes)
    print(name, "Z min/max", f"{zmin:.4f}/{zmax:.4f}", "bbox original", original.BoundBox, flush=True)
    if abs(zmin) > 1e-4:
        raise RuntimeError(f"Base fora de Z=0 em {name}: {zmin}")
    if zmax > max_z_allowed + 1e-4:
        raise RuntimeError(f"Altura excede {max_z_allowed} mm em {name}: {zmax}")
    check_overhangs(original, name, 45.0)

    candidates = []
    for angle in range(-45, 46, 3):
        rotated = original.copy()
        rotated.rotate(V(0, 0, 0), V(0, 0, 1), angle)
        bounds = rotated.BoundBox
        candidates.append((max(bounds.XLength, bounds.YLength), abs(angle), angle))
    angle = min(candidates)[2]
    sh = original.copy()
    sh.rotate(V(0, 0, 0), V(0, 0, 1), angle)
    bb = sh.BoundBox
    print(name, "rotacao STL", angle, "bbox", f"{bb.XLength:.2f} x {bb.YLength:.2f} x {bb.ZLength:.2f}", flush=True)
    if bb.XLength + 10 > bed + 0.001 or bb.YLength + 10 > bed + 0.001 or bb.ZLength > bed + 0.001:
        raise RuntimeError("Peça excede a mesa com brim: " + name)

    mesh = MeshPart.meshFromShape(Shape=sh, LinearDeflection=0.06, AngularDeflection=0.12, Relative=False)
    if not mesh.isSolid():
        raise RuntimeError("Malha aberta: " + name)
    mesh.translate(-bb.XMin, -bb.YMin, -bb.ZMin)
    mesh.write(os.path.join(OUT, "Placa_Central.stl" if name == "Central" else f"Protecao_{name}.stl"))

doc.recompute()
if getattr(App, "GuiUp", False):
    import FreeCADGui as Gui
    for o, color in [
        (left_final, (0.24, 0.65, 0.65)),
        (center_final, (0.25, 0.56, 0.73)),
        (right_final, (0.24, 0.65, 0.65)),
    ]:
        o.ViewObject.ShapeColor = color
        o.ViewObject.LineColor = (0.13, 0.23, 0.28)
        o.ViewObject.Visibility = True
    view = Gui.activeDocument().activeView()
    view.viewIsometric()
    view.fitAll()
    Gui.updateGui()
    view.saveImage(os.path.join(OUT, "preview.png"), 1400, 900, "White")

doc.recompute()
doc.saveAs(os.path.join(OUT, "barreira-xixi-impressao.FCStd"))
print("Conjunto invertido concluído em", OUT, flush=True)
