# Suporte mangueiras lava-louças — Opção G v2

Ø15 mm (entrada, pesado, sempre cheio) em cima, perto do parafuso.
Ø21 mm (saída, leve) embaixo, aproximado do superior.
Apenas 1 furo, no topo, escareado. Encaixe frontal (snap).

## O que mudou na v2
- Centros a 30 mm (variante extra de 28 mm): como os tubos entram
  pela lateral, não precisa da folga vertical de colocação por cima
  do suporte da foto. Sobram 12 mm entre as superfícies dos tubos
  (10 mm na variante de 28 mm).
- Mão-francesa triangular embaixo de cada clipe, ligando a parte de
  baixo do encaixe à placa, sem invadir o vão do tubo.
- Abertura do snap deslocada 20° para cima: o lábio inferior abraça
  mais o tubo por baixo e sustenta o peso; a entrada fica por cima.

## Arquivos
- `suporte-lava-loucas-G-v2-centros-30mm.stl` (principal)
- `suporte-lava-loucas-G-v2-centros-28mm.stl` (mais compacto)
- `gerar_suporte.py` — paramétrico; ajuste `ESPACAMENTOS_MM` e
  `PARAFUSO_ACIMA_MM` (24 mm, estimativa da foto) para a medida exata.

## Medidas do modelo
- Clipe Ø15: interno 16 mm, abertura 13,5 mm, largura 20 mm, parede 2,8 mm
- Clipe Ø21: interno 22 mm, abertura 18,5 mm, largura 18 mm, parede 2,8 mm
- Mãos-francesas: 10 mm de largura, descem 9 mm pela placa
- Placa: 26 mm de largura × 4 mm, nervura entre os clipes
- Furo único: 4,5 mm, escariado de 8,4 mm, 24 mm acima do centro do Ø15
- Tamanho (30 mm): 25,8 × 86 × 26 mm na orientação de impressão

A placa sobra de um lado dos clipes de propósito: essa face lateral
plana vai para a mesa, o perfil dos clipes fica no plano das camadas
e o snap flexiona sem delaminar.

## Impressão (Bambu Lab A1 mini)
- Orientação como no STL, face plana para baixo. Sem suportes.
- PETG preferido; PLA funciona, snap mais quebradiço.
- Camada 0,20 mm, 4 paredes, preenchimento 25% giroide, ~13 g.

## Instalação
1. Ø15 em cima, Ø21 embaixo, sem forçar curva; confira o laço de
   drenagem da lava-louças ao baixar o Ø21.
2. Parafuso no topo reaproveitando o furo, sem esmagar o escariado.
3. Encaixe pela frente empurrando de cima para baixo no snap;
   para tirar, abra o lábio superior e puxe para a frente/cima.
   Não torça o Ø15 pressurizado.

## Ajuste de encaixe
- Snap apertado: aumente a abertura em 0,5 mm no script.
- Tubo folgado: reduza `FOLGA_DIAMETRO_MM` de 1,0 para 0,6.
