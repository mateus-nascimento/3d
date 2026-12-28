# -*- coding: utf-8 -*-
"""Gera a proteção V11 com operações paramétricas nativas do FreeCAD."""
import os, math, itertools
import FreeCAD as App
import Part, MeshPart, Mesh

OUT = os.path.dirname(os.path.abspath(__file__))
V = App.Vector
doc = App.newDocument("ProtecaoCaixaV11")
params = doc.addObject("Spreadsheet::Sheet", "Params")
params.Label = "Parâmetros (editar células B)"
rows = [
    ("Altura acima do apoio", "100 mm", "WallHeight"),
    ("Espessura da parede", "0.85 mm", "WallThickness"),
    ("Comprimento de cada peça", "160 mm", "PieceLength"),
    ("Sobreposição", "20 mm", "Overlap"),
    ("Raio do percurso", "85 mm", "CornerRadius"),
    ("Arco de cada retorno", "80 mm", "ReturnArc"),
    ("Projeção horizontal da aba a 45 graus", "=B13 / sqrt(2)", "TopWidth"),
    ("Largura nominal da borda da caixa", "20 mm", "RimWidth"),
    ("Folga adicional por lado", "0 mm", "RimClearance"),
    ("Profundidade das pernas abaixo do apoio", "12 mm", "ChannelDepth"),
    ("Folga de cola na união", "0.2 mm", "GlueGap"),
    ("Comprimento inclinado da aba superior", "10 mm", "TopLeg"),
    ("Comprimento montado", "=3 * B4 - 2 * B5", "TotalLength"),
    ("Trecho reto total", "=B14 - 2 * B7", "StraightLength"),
    ("Trecho reto de uma lateral", "=B4 - B7", "SideStraight"),
    ("Início da central", "=B16 - B5", "CenterStart"),
    ("Fim da central", "=B17 + B4", "CenterEnd"),
    ("Início do trecho reto direito", "=B15 - B16", "RightStart"),
    ("Abertura interna da calha", "=B9 + 2 * B10", "ChannelWidth"),
    ("Ângulo de retorno (graus)", "=B7 / B6 * 180 / pi", "TurnDegrees"),
    ("Lado do furo quadrado", "4 mm", "HoleSize"),
    ("Distância do centro do furo ao topo", "15 mm", "HoleDrop"),
]
params.set("A1","Parâmetro"); params.set("B1","Valor")
for i,(label,value,alias) in enumerate(rows,2):
    params.set("A"+str(i),label); params.set("B"+str(i),value)
    params.setAlias("B"+str(i),alias)
params.setColumnWidth("A", 340); params.setColumnWidth("B", 130)
doc.recompute()

def expr(s):
    # All named quantities refer to the spreadsheet.
    import re
    s=s.replace("(0)", "(0 mm)")
    return re.sub(r'\b(WallHeight|WallThickness|PieceLength|Overlap|CornerRadius|ReturnArc|TopWidth|RimWidth|RimClearance|ChannelDepth|GlueGap|TopLeg|TotalLength|StraightLength|SideStraight|CenterStart|CenterEnd|RightStart|ChannelWidth|TurnDegrees|HoleSize|HoleDrop)\b', r'Params.\1', s)
def setexpr(obj, prop, formula):
    obj.setExpression(prop, expr(formula))
def make(typ,name,label):
    o=doc.addObject(typ,name); o.Label=label; return o
profile_group=doc.addObject("App::DocumentObjectGroup","ProfileGroup")
profile_group.Label="Seção transversal e percurso"
ops=doc.addObject("App::DocumentObjectGroup","Operations")
ops.Label="Operações paramétricas"
final_group=doc.addObject("App::DocumentObjectGroup","Pieces")
final_group.Label="Peças para impressão"
# V3: reflected section about the wall midplane; u maps to +Y.
T="WallThickness"; W="ChannelWidth"; H="WallHeight"; K="TopWidth"; D="ChannelDepth"
# A aba superior é reta, inclinada a 45 graus, com espessura normal à aba.
# A flat seat fits the rectangular 10 mm rim. The outer right corner is round.
# Miter the sloping lip into the vertical wall. Its outer edge reaches H.
base=H+" - TopLeg / sqrt(2)"
baseInner=base+" - ("+T+" * (sqrt(2) - 1))"
tipU="-TopLeg / sqrt(2)"
tipInnerU=tipU+" - "+T+" / sqrt(2)"
tipInnerZ=H+" - "+T+" / sqrt(2)"
# Calha inferior arredondada. O arco interno é um semicírculo
# acima do plano do rebordo, com pernas verticais de 12 mm.
innerR=W+" / 2"
outerR=innerR+" + "+T
# Reforço horizontal no nível do ponto mais alto do arco externo.
# A linha encontra o arco no seu ponto superior, com tangência horizontal.
tangentU=innerR
tangentZ=outerR
gussetZ=outerR
lines=[
 ("0",base,"0",gussetZ),
 ("0",gussetZ,tangentU,tangentZ),
 (W+" + "+T,"0",W+" + "+T,"-"+D),
 (W+" + "+T,"-"+D,W,"-"+D),
 (W,"-"+D,W,"0"),
 ("0","0","0","-"+D),
 ("0","-"+D,"-"+T,"-"+D),
 ("-"+T,"-"+D,"-"+T,baseInner),
 ("-"+T,baseInner,tipInnerU,tipInnerZ),
 (tipInnerU,tipInnerZ,tipU,H),
 (tipU,H,"0",base),
]
rot=App.Rotation(V(0,1,0),V(0,0,1),V(1,0,0),"ZXY")
def profile(xexpr,suffix):
    edges=[]
    for n,(u,z,v,zz) in enumerate(lines):
        o=make("Part::Line","Line"+suffix+str(n),"Segmento da seção "+suffix+" "+str(n+1))
        for prop,val in [("X1",xexpr),("X2",xexpr),("Y1","WallThickness + ("+u+")"),("Y2","WallThickness + ("+v+")"),("Z1",z),("Z2",zz)]:
            setexpr(o,prop,val)
        profile_group.addObject(o); edges.append(o)
    arcs=[
      (W+" / 2","0",innerR,0,180),
      (W+" / 2","0",outerR,0,90)
    ]
    for n,(u,z,r,ang1,ang2) in enumerate(arcs):
        o=make("Part::Circle","Arc"+suffix+str(n),"Arco da seção "+suffix+" "+str(n+1))
        o.Placement=App.Placement(V(0,0,0),rot)
        for prop,val in [("Placement.Base.x",xexpr),("Placement.Base.y","WallThickness + ("+u+")"),("Placement.Base.z",z),("Radius",r)]:
            setexpr(o,prop,val)
        o.Angle1=ang1
        if isinstance(ang2,str): setexpr(o,"Angle2",ang2)
        else: o.Angle2=ang2
        profile_group.addObject(o); edges.append(o)
    f=make("Part::Face","Section"+suffix,"Seção fechada "+suffix)
    f.Sources=edges
    profile_group.addObject(f)
    doc.recompute()
    if f.Shape.isNull() or not f.Shape.isValid():
        raise RuntimeError("Falha na seção "+suffix)
    return f
p0=profile("0","Esquerda")
p1=profile("StraightLength","Direita")
def extrusion(base,length,name,label):
    o=make("Part::Extrusion",name,label); o.Base=base
    o.Dir=V(1,0,0); o.Solid=True
    setexpr(o,"LengthFwd",length)
    o.DirMode="Custom"
    ops.addObject(o); return o
straight=extrusion(p0,"StraightLength","StraightSweep","Varredura reta da seção")
def revolution(base,xexpr,axis,name,label):
    o=make("Part::Revolution",name,label); o.Source=base
    o.Axis=V(0,0,axis); o.Base=V(0,0,0)
    setexpr(o,"Base.x",xexpr); setexpr(o,"Base.y","-CornerRadius")
    setexpr(o,"Angle","TurnDegrees")
    o.Solid=True; ops.addObject(o); return o
al=revolution(p0,"0",1,"LeftArc","Varredura circular esquerda")
ar=revolution(p1,"StraightLength",-1,"RightArc","Varredura circular direita")
def box(name,x,l,y,w,z,h):
    o=make("Part::Box",name,name)
    for prop,val in [("Placement.Base.x",x),("Placement.Base.y",y),("Placement.Base.z",z),("Length",l),("Width",w),("Height",h)]:
        setexpr(o,prop,val)
    ops.addObject(o); return o
# Cutting stock is deliberately larger than the cross section.
big="(WallHeight + StraightLength + CornerRadius + 50 mm)"
z0="-"+big; span="2 * "+big
def common(a,b,name,label):
    o=make("Part::Common",name,label);o.Base=a;o.Tool=b;ops.addObject(o);return o
def fuse(a,b,name,label):
    o=make("Part::Fuse",name,label);o.Base=a;o.Tool=b;o.Refine=True;ops.addObject(o);return o
def cut(a,b,name,label):
    o=make("Part::Cut",name,label);o.Base=a;o.Tool=b;o.Refine=True;ops.addObject(o);return o
bl=box("StockLeft","0","SideStraight","-"+big,span,z0,span)
bc=box("StockCenter","CenterStart","PieceLength","-"+big,span,z0,span)
br=box("StockRight","RightStart","SideStraight","-"+big,span,z0,span)
sl=common(straight,bl,"StraightLeft","Reta esquerda")
sc=common(straight,bc,"Central","Central")
sr=common(straight,br,"StraightRight","Reta direita")
left=fuse(sl,al,"RawLeft","Lateral esquerda antes da união")
right=fuse(sr,ar,"RawRight","Lateral direita antes da união")
# Full-thickness lap tabs preserve the 20 mm overlap at a printable thickness.
# The bridge connects the thin tab to the side plate. Tabs stop above the
# lower gabled channel and below the inclined upper lip to avoid collisions.
lapZ="ChannelWidth / 2 + WallThickness + GlueGap"
lapH="WallHeight - TopLeg / sqrt(2) - ("+lapZ+")"
tabY="WallThickness + GlueGap"
bridgeW="2 * WallThickness + GlueGap"
removeL=box("TrimLeft", "CenterStart", "Overlap", "-"+big,span,z0,span)
removeR=box("TrimRight", "RightStart", "Overlap", "-"+big,span,z0,span)
shortL=cut(left,removeL,"ShortLeft","Lateral esquerda sem a ponta")
shortR=cut(right,removeR,"ShortRight","Lateral direita sem a ponta")
bridgeL=box("BridgeLeft","CenterStart - 1 mm","1 mm","0",bridgeW,lapZ,lapH)
bridgeR=box("BridgeRight","RightStart + Overlap","1 mm","0",bridgeW,lapZ,lapH)
tabL=box("TabLeft","CenterStart","Overlap",tabY,"WallThickness",lapZ,lapH)
tabR=box("TabRight","RightStart","Overlap",tabY,"WallThickness",lapZ,lapH)
leftBridge=fuse(shortL,bridgeL,"LeftBridge","Ponte esquerda")
rightBridge=fuse(shortR,bridgeR,"RightBridge","Ponte direita")
leftTab=fuse(leftBridge,tabL,"LeftWithTab","Esquerda com lingueta")
rightTab=fuse(rightBridge,tabR,"RightWithTab","Direita com lingueta")
holeXLeft="SideStraight / 2 - HoleSize / 2"
holeXRight="StraightLength - SideStraight / 2 - HoleSize / 2"
holeZ="WallHeight - HoleDrop - HoleSize / 2"
holeL=box("HoleLeft",holeXLeft,"HoleSize","-"+big,span,holeZ,"HoleSize")
holeR=box("HoleRight",holeXRight,"HoleSize","-"+big,span,holeZ,"HoleSize")
leftFinal=cut(leftTab,holeL,"Esquerda","Esquerda")
rightFinal=cut(rightTab,holeR,"Direita","Direita")
centerFinal=sc
sampleStock=box("StockSample","StraightLength / 2 - 10 mm","20 mm","-"+big,span,"-"+D,D+" + ChannelWidth / 2 + WallThickness + 5 mm")
sample=common(sc,sampleStock,"AmostraCalha","Amostra curta da calha")
finals=[leftFinal,centerFinal,rightFinal]
for o in finals:
    # Group membership does not affect the dependency graph.
    ops.removeObject(o);final_group.addObject(o)
doc.recompute()
for o in doc.Objects:
    if hasattr(o,"Visibility"): o.Visibility=False
for o in finals: o.Visibility=True
params.Visibility=False
doc.recompute()
for o in finals:
    sh=o.Shape
    print(o.Label,"valid",sh.isValid(),"solids",len(sh.Solids),"volume",sh.Volume,flush=True)
    if sh.isNull() or not sh.isValid() or len(sh.Solids)!=1 or sh.Volume<=0:
        raise RuntimeError("Sólido inválido: "+o.Label)
for a,b in [(leftFinal,centerFinal),(centerFinal,rightFinal),(leftFinal,rightFinal)]:
    v=a.Shape.common(b.Shape).Volume
    print("Interseção",a.Label,b.Label,v,flush=True)
    if v>1e-5: raise RuntimeError("Interferência entre peças")
for o,name in zip(finals,["Esquerda","Central","Direita"]):
    original=o.Shape
    print(name,"bbox original",original.BoundBox,"vertices Z",min(v.Point.z for v in original.Vertexes),max(v.Point.z for v in original.Vertexes),flush=True)
    candidates=[]
    for angle in range(-45,46,3):
        rotated=original.copy()
        rotated.rotate(V(0,0,0),V(0,0,1),angle)
        bounds=rotated.BoundBox
        candidates.append((max(bounds.XLength,bounds.YLength),abs(angle),angle))
    angle=min(candidates)[2]
    sh=original.copy()
    sh.rotate(V(0,0,0),V(0,0,1),angle)
    bb=sh.BoundBox
    print(name,"rotacao STL",angle,"bbox",bb.XLength,bb.YLength,bb.ZLength,flush=True)
    if bb.XLength+10>180.001 or bb.YLength+10>180.001 or bb.ZLength>180.001:
        raise RuntimeError("Peça excede a mesa com brim: "+name)
    mesh=MeshPart.meshFromShape(Shape=sh,LinearDeflection=0.06,AngularDeflection=0.12,Relative=False)
    if not mesh.isSolid(): raise RuntimeError("Malha aberta: "+name)
    mesh.translate(-bb.XMin,-bb.YMin,-bb.ZMin)
    mesh.write(os.path.join(OUT,"Protecao_"+name+"_V11.stl"))
doc.recompute()
sampleMesh=MeshPart.meshFromShape(Shape=sample.Shape,LinearDeflection=0.04,AngularDeflection=0.10,Relative=False)
assert sample.Shape.isValid() and len(sample.Shape.Solids)==1 and sampleMesh.isSolid()
bb=sample.Shape.BoundBox
sampleMesh.translate(-bb.XMin,-bb.YMin,-bb.ZMin)
sampleMesh.write(os.path.join(OUT,"Amostra_Calha_V11.stl"))
doc.saveAs(os.path.join(OUT,"Protecao_Caixa_Areia_V11.FCStd"))
print("Concluído",flush=True)











