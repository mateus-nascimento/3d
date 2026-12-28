# -*- coding: utf-8 -*-
"""Placa central V12, compatível com o perfil superior da V11."""
import os
import FreeCAD as App
import Part, MeshPart

out=os.path.dirname(os.path.abspath(__file__))
V=App.Vector
doc=App.newDocument("PlacaCentralV12")
p=doc.addObject("Spreadsheet::Sheet","Params")
p.Label="Parâmetros da central"
rows=[
 ("Largura total","115 mm","Width"),
 ("Altura acima do rebordo","100 mm","Height"),
 ("Espessura","0.85 mm","Thickness"),
 ("Extensão abaixo do rebordo","12 mm","Drop"),
 ("Comprimento inclinado da aba a 45 graus","10 mm","LipLength"),
]
p.set("A1","Parâmetro");p.set("B1","Valor")
for i,(label,value,alias) in enumerate(rows,2):
 p.set("A"+str(i),label);p.set("B"+str(i),value);p.setAlias("B"+str(i),alias)
p.setColumnWidth("A",310);p.setColumnWidth("B",120)
doc.recompute()
# Same coordinates and upper lip as the V11 section.
t="Params.Thickness";h="Params.Height";l="Params.LipLength";d="Params.Drop"
base=h+" - "+l+" / sqrt(2)"
baseInner=base+" - "+t+" * (sqrt(2) - 1)"
tipY=t+" - "+l+" / sqrt(2)"
tipInnerY=tipY+" - "+t+" / sqrt(2)"
tipInnerZ=h+" - "+t+" / sqrt(2)"
pairs=[
 ("0 mm","-"+d,"0 mm",baseInner),
 ("0 mm",baseInner,tipInnerY,tipInnerZ),
 (tipInnerY,tipInnerZ,tipY,h),
 (tipY,h,t,base),
 (t,base,t,"-"+d),
 (t,"-"+d,"0 mm","-"+d),
]
edges=[]
for i,(y,z,yy,zz) in enumerate(pairs):
 e=doc.addObject("Part::Line","Perfil"+str(i+1))
 e.Label="Segmento do perfil "+str(i+1)
 for prop,formula in [("X1","0 mm"),("X2","0 mm"),("Y1",y),("Z1",z),("Y2",yy),("Z2",zz)]:
  e.setExpression(prop,formula)
 edges.append(e)
face=doc.addObject("Part::Face","Secao")
face.Label="Seção da central";face.Sources=edges
plate=doc.addObject("Part::Extrusion","Central")
plate.Label="Central 115 mm"
plate.Base=face;plate.DirMode="Custom";plate.Dir=V(1,0,0);plate.Solid=True
plate.setExpression("LengthFwd","Params.Width")
doc.recompute()
for e in edges+[face,p]:e.Visibility=False
plate.Visibility=True
sh=plate.Shape
assert not sh.isNull() and sh.isValid() and len(sh.Solids)==1
bb=sh.BoundBox
assert abs(bb.XLength-115)<1e-5 and abs(bb.ZLength-112)<1e-5
mesh=MeshPart.meshFromShape(Shape=sh,LinearDeflection=0.04,AngularDeflection=0.10,Relative=False)
assert mesh.isSolid()
mesh.translate(-bb.XMin,-bb.YMin,-bb.ZMin)
mesh.write(os.path.join(out,"Placa_Central_115mm_V12.stl"))
doc.recompute()
doc.saveAs(os.path.join(out,"Placa_Central_115mm_V12.FCStd"))
print("Central válida",bb,flush=True)
