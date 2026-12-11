from pathlib import Path
from xml.sax.saxutils import escape
from zipfile import ZIP_DEFLATED, ZipFile

import cairo
import gi

gi.require_version('Pango', '1.0')
gi.require_version('PangoCairo', '1.0')
from gi.repository import Pango, PangoCairo


OUT = Path(__file__).parent
FILENAME = 'DGBOT-V2-estado-e-validacao'
WIDTH, HEIGHT = 1600, 900
INK, DARK = '162821', '102922'
PAPER, WHITE = 'F4F6F0', 'FFFFFF'
MUTED, SOFT = '475D53', 'C0D3C8'
GREEN, LIME = '1F694F', 'D0F57A'
LINE, TINT, DEEP = 'D7E1D9', 'E6EFE8', '1B3A30'
AMBER, AMBER_BG = '765518', 'F5EBCF'


class Slide:
    def __init__(self, bg=PAPER):
        self.items = []
        self.rect(0, 0, WIDTH, HEIGHT, bg)

    def rect(self, x, y, w, h, color):
        self.items.append(('rect', x, y, w, h, color))

    def text(self, x, y, w, h, value, size=30, color=INK, bold=False, align='left'):
        self.items.append(('text', x, y, w, h, value, size, color, bold, align))

    def heading(self, category, title, note):
        self.text(78, 60, 1450, 25, category, 19, GREEN, True)
        self.text(78, 102, 1450, 72, title, 58, INK, True)
        self.text(80, 185, 1438, 66, note, 27, MUTED)

    def footer(self, number, note, dark=False):
        color = SOFT if dark else MUTED
        self.rect(80, 824, 1440, 1, '426459' if dark else LINE)
        self.text(80, 841, 1325, 42, note, 17, color)
        self.text(1410, 841, 110, 24, f'{number:02d} / 06', 17, color, align='right')


def table(slide, columns, heads, rows, top, row_height, sizes):
    left = 80
    widths = columns
    slide.rect(left, top, sum(widths), 54, DARK)
    x = left
    for width, title in zip(widths, heads):
        slide.text(x + 20, top + 14, width - 40, 24, title, 20, WHITE, True)
        x += width
    y = top + 54
    for index, row in enumerate(rows):
        slide.rect(left, y, sum(widths), row_height, WHITE if index % 2 == 0 else TINT)
        x = left
        for j, (width, value) in enumerate(zip(widths, row)):
            slide.text(x + 20, y + 14, width - 40, row_height - 24,
                       value, sizes[j], GREEN if j == 0 else INK, bold=j == 0)
            x += width
        y += row_height


slides = []
s = Slide(DARK)
slides.append(s)
s.rect(80, 78, 92, 7, LIME)
s.text(80, 119, 1420, 28, 'AMR MECANUM  /  ROS 2 JAZZY  /  NUC', 23, SOFT, True)
s.text(72, 181, 1450, 138, 'DGBOT-V2', 112, WHITE, True)
s.text(80, 321, 1440, 72, 'Da simulação à bancada', 58, LIME, True)
s.text(82, 423, 1290, 85,
       'Software integrado em mock e Gazebo.\nO aceite do AMR físico ainda está em preparação.',
       34, WHITE)
for x, value, label in ((80, '620', 'testes estáticos'), (568, '91 + 5', 'mock e bringup'),
                        (1056, '19', 'casos integrados no Gazebo')):
    s.rect(x, 593, 464, 156, DEEP)
    s.text(x + 25, 607, 418, 81, value, 65, LIME, True)
    s.text(x + 26, 696, 420, 31, label, 25, WHITE)
s.footer(1, 'Estado em 01 de dezembro de 2026  •  Evidências locais no Intel NUC11TNHi7', dark=True)

s = Slide()
slides.append(s)
s.heading('ESTADO DO WORKSPACE', 'O que já está integrado',
          'O bringup reúne os perfis de execução. A cadeia de comando é compartilhada entre mock e simulação.')
s.text(80, 277, 1420, 30, 'CADEIA DE COMANDO', 20, GREEN, True)
for i, (heading, sub) in enumerate((
        ('Intenção', 'Teste, teleop ou Nav2'), ('Safety', 'Valida e publica cmd_vel/safe'),
        ('Mecanum', 'Calcula as quatro referências'), ('Backend', 'Mock ou Gazebo'))):
    x = 80 + 370 * i
    s.rect(x, 320, 330, 130, DARK if i == 1 else WHITE)
    s.text(x + 16, 337, 298, 46, heading, 34, LIME if i == 1 else GREEN, True)
    s.text(x + 16, 392, 298, 49, sub, 23, WHITE if i == 1 else INK)
    if i < 3:
        s.text(x + 331, 360, 38, 52, '→', 32, GREEN, True, align='center')
for x, title, body in (
        (80, 'Percepção e autonomia no Gazebo',
         'LiDAR, IMU e RGB-D simulados. EKF para odometria. Perfis de mapeamento com SLAM e navegação com AMCL e Nav2.'),
        (816, 'Preparação offline do hardware',
         'Monitor Modbus somente leitura, backend de tração com CLP sintético e parser C++ do LiDAR OLEI com datagramas sintéticos.')):
    s.rect(x, 504, 704, 201, TINT)
    s.text(x + 24, 526, 650, 43, title, 29, GREEN, True)
    s.text(x + 25, 584, 650, 110, body, 28, INK)
s.text(80, 749, 1385, 44, 'Aceite físico de tração, sensores e navegação ainda pendente.', 25, AMBER, True)
s.footer(2, 'Fontes  •  README.md  ·  docs/contracts.md  ·  docs/validation/sensors.md')

s = Slide()
slides.append(s)
s.heading('EVIDÊNCIA NO NUC  /  OFFLINE E MOCK', 'O que os testes de software comprovam',
          'Build, estático e mock passaram na mesma revisão ensaiada em 27/11. O parser teve validação própria em 01/12.')
table(s, [310, 292, 838], ['Ensaio', 'Resultado', 'O que exercita e comprova'], [
    ('ci-build', '7 pacotes compilados',
     'Compila e instala os pacotes juntos no overlay de CI. Confirma a montagem do ambiente de teste.'),
    ('ci-static', '620 casos aprovados',
     'Verifica código C++, contratos, XACRO, TF, parâmetros e ferramentas. Confirma que os perfis atendem às regras cobertas pelos testes.'),
    ('ci-mock', '91 casos + 5 de bringup',
     'Integra safety, rodas mock, CLP TCP sintético e autonomia offline. Exercita recusas de partida, falhas e encerramento.'),
    ('Parser OLEI', '100 em sensores\n9 do parser incluídos',
     'Decodifica datagramas sintéticos e rejeita formatos inválidos. Preserva o tempo bruto e os blocos ausentes.'),
], 262, 112, [26, 25, 25])
s.text(80, 782, 1425, 30, 'Evidência de software e fixtures. A comunicação com os dispositivos instalados será validada em bancada.', 21, MUTED)
s.footer(3, 'Fontes  •  docs/validation/autonomy.md  ·  docs/validation/sensors.md')

s = Slide()
slides.append(s)
s.heading('EVIDÊNCIA NO NUC  /  GAZEBO', 'Movimento e autonomia em simulação',
          'Os ensaios verificam o comportamento do modelo e a integração dos nós nos cenários descritos.')
for x, label, amount, unit, explanation, outcome in (
        (80, '26/11  •  CI-MOTION-SIM', '22/22', 'medições aprovadas',
         'Avanço, ré, lateral, rotação, diagonais e comandos combinados. Compara odometria com a posição do Gazebo e verifica a parada.',
         'Movimento e parada ficaram dentro dos critérios do ensaio no modelo simulado.'),
        (816, '27/11  •  CI-SIMULATION', '19/19', 'casos aprovados',
         'Localização, dois circuitos SLAM com exportação e recarga, Nav2 e bringup. Missões A → B → A com 0 e 20 kg simulados.',
         'Os perfis completaram os cenários e passaram as verificações de falha e encerramento previstas.'),
):
    s.rect(x, 264, 704, 465, WHITE)
    s.rect(x, 264, 704, 6, GREEN)
    s.text(x + 26, 293, 650, 29, label, 20, GREEN, True)
    s.text(x + 23, 333, 235, 94, amount, 78, INK, True)
    s.text(x + 273, 382, 390, 31, unit, 24, MUTED)
    s.text(x + 26, 439, 650, 126, explanation, 28, INK)
    s.rect(x + 26, 581, 652, 1, LINE)
    s.text(x + 26, 599, 650, 49, 'EVIDÊNCIA', 19, GREEN, True)
    s.text(x + 26, 635, 650, 81, outcome, 24, MUTED)
s.text(80, 760, 1430, 49,
       'As rodadas Gazebo usaram builds anteriores aos últimos ajustes das fixtures e do parser. Carga e parada físicas seguem pendentes.',
       22, AMBER)
s.footer(4, 'Fontes  •  motion-sim.di06927t/combined-motion.log  ·  docs/validation/autonomy.md')

s = Slide()
slides.append(s)
s.heading('PENDÊNCIAS E DECISÕES', 'O que falta para validar no AMR',
          'As fotos e fichas identificam o CLP Delta AS228P e o LiDAR OLEI LR-1BS5H. A configuração em uso precisa de confirmação.')
table(s, [245, 610, 585], ['Frente', 'Evidência que falta', 'Decisão que precisa ser tomada'], [
    ('CLP', 'Projeto exportado e mapa de registradores da mesma versão em uso.',
     'Quatro referências por roda ou comando do robô. Definir o que o ACK confirma.'),
    ('Rodas', 'Confirmar os quatro conjuntos e EDS. Manual indica 20:1 e 101,6 mm. Legado/CAD usam 25:1 e 95 mm.',
     'Fixar redução, raio efetivo, unidades e sentido do feedback de cada eixo.'),
    ('LiDAR', 'Firmware, protocolo da variante H e varredura validada com alvos conhecidos.',
     'Escolher o driver e definir montagem de scan, timestamps, perdas e frame.'),
    ('Proteção física', 'Diagrama elétrico e evidência de parada e permissivos na bancada.',
     'Aprovar isolamento de torque, critérios de aborto e procedimento de rearme.'),
    ('Autonomia real', 'Tração e sensores reais validados. IMU, montagem, mapa e perfis físicos pendentes.',
     'Escolher a fonte de IMU, as tolerâncias e os cenários de navegação real.'),
], 258, 98, [25, 24, 24])
s.footer(5, 'Fontes  •  docs/hardware.md  ·  docs/validation/industrial.md  ·  docs/sprints.md')

s = Slide(DARK)
slides.append(s)
s.rect(80, 68, 88, 6, LIME)
s.text(80, 108, 1440, 92, 'Próximos passos', 72, WHITE, True)
s.text(82, 214, 1410, 46,
       'Confirmar a interface do CLP e preparar a leitura do LiDAR em paralelo.', 34, SOFT)
for x, number, title, body in (
        (80, '01', 'Documentação do CLP e dos eixos',
         'Pedir o projeto já exportado com versão e mapa. Confirmar conjunto, EDS e escala de feedback dos quatro eixos.'),
        (816, '02', 'Montagem do scan OLEI offline',
         'Agrupar datagramas por varredura e testar perdas e timestamp do primeiro raio. Conferir o protocolo com a unidade instalada.'),
):
    s.rect(x, 303, 704, 261, DEEP)
    s.text(x + 24, 327, 610, 49, number, 40, LIME, True)
    s.text(x + 25, 389, 652, 42, title, 30, WHITE, True)
    s.text(x + 25, 447, 652, 100, body, 26, SOFT)
s.rect(80, 617, 1440, 142, LIME)
s.text(106, 635, 1300, 43, '03  Bancada autorizada', 34, DARK, True)
s.text(106, 685, 1380, 70,
       'Com mapa aprovado e torque fisicamente bloqueado, validar leitura do CLP. Em paralelo, validar o LiDAR estacionário em bancada.',
       27, DARK)
s.footer(6, 'A aprovação do gate G0 antecede os ensaios de escrita e de tração.', dark=True)


def rgb(hex_color):
    return tuple(int(hex_color[i:i + 2], 16) / 255 for i in (0, 2, 4))


def pdf(path):
    overflow = []
    surface = cairo.PDFSurface(str(path), 960, 540)
    surface.set_metadata(cairo.PDF_METADATA_TITLE, 'DGBOT-V2 — estado e validação')
    cr = cairo.Context(surface)
    for slide_number, slide in enumerate(slides, 1):
        cr.save()
        cr.scale(0.6, 0.6)
        for kind, x, y, w, h, *args in slide.items:
            assert 0 <= x < WIDTH and x + w <= WIDTH and 0 <= y < HEIGHT and y + h <= HEIGHT
            if kind == 'rect':
                cr.set_source_rgb(*rgb(args[0]))
                cr.rectangle(x, y, w, h)
                cr.fill()
                continue
            value, size, color, bold, align = args
            font = Pango.FontDescription('Lato')
            font.set_weight(Pango.Weight.BOLD if bold else Pango.Weight.NORMAL)
            font.set_absolute_size(size * Pango.SCALE)
            layout = PangoCairo.create_layout(cr)
            layout.set_font_description(font)
            layout.set_width(w * Pango.SCALE)
            layout.set_wrap(Pango.WrapMode.WORD_CHAR)
            layout.set_alignment(getattr(Pango.Alignment, align.upper()))
            layout.set_text(value, -1)
            _, actual = layout.get_pixel_size()
            if actual > h:
                overflow.append(f'Slide {slide_number}: {actual}px de texto em {h}px: {value}')
            cr.set_source_rgb(*rgb(color))
            cr.move_to(x, y)
            PangoCairo.show_layout(cr, layout)
        cr.restore()
        cr.show_page()
    surface.finish()
    if overflow:
        raise ValueError('\n'.join(overflow))


A = 'http://schemas.openxmlformats.org/drawingml/2006/main'
P = 'http://schemas.openxmlformats.org/presentationml/2006/main'
R = 'http://schemas.openxmlformats.org/officeDocument/2006/relationships'
PR = 'http://schemas.openxmlformats.org/package/2006/relationships'
CT = 'http://schemas.openxmlformats.org/package/2006/content-types'
NS = f'xmlns:a="{A}" xmlns:p="{P}" xmlns:r="{R}"'
HEADER = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
GROUP = ('<p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr>'
         '<p:grpSpPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="0" cy="0"/>'
         '<a:chOff x="0" y="0"/><a:chExt cx="0" cy="0"/></a:xfrm></p:grpSpPr>')
CLR = ('<p:clrMap bg1="lt1" tx1="dk1" bg2="lt2" tx2="dk2" accent1="accent1"'
       ' accent2="accent2" accent3="accent3" accent4="accent4" accent5="accent5"'
       ' accent6="accent6" hlink="hlink" folHlink="folHlink"/>')
OVR = '<p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr>'
EMU = 7620


def fill(color):
    return f'<a:solidFill><a:srgbClr val="{color}"/></a:solidFill>'


def shape(number, item):
    kind, x, y, w, h, *args = item
    fill_xml = fill(args[0]) if kind == 'rect' else '<a:noFill/>'
    text_box = ' txBox="1"' if kind == 'text' else ''
    description = 'Texto' if kind == 'text' else 'Forma'
    xml = (f'<p:sp><p:nvSpPr><p:cNvPr id="{number}" name="{description} {number}"/>'
           f'<p:cNvSpPr{text_box}/><p:nvPr/></p:nvSpPr><p:spPr><a:xfrm>'
           f'<a:off x="{x * EMU}" y="{y * EMU}"/><a:ext cx="{w * EMU}" cy="{h * EMU}"/>'
           '</a:xfrm><a:prstGeom prst="rect"><a:avLst/></a:prstGeom>'
           f'{fill_xml}<a:ln><a:noFill/></a:ln></p:spPr>')
    if kind == 'text':
        value, size, color, bold, align = args
        alignment = {'left': 'l', 'right': 'r', 'center': 'ctr'}[align]
        props = (f'lang="pt-BR" sz="{int(size * 60)}" b="{int(bold)}"')
        xml += ('<p:txBody><a:bodyPr wrap="square" lIns="0" tIns="0" rIns="0" bIns="0" anchor="t">'
                '<a:noAutofit/></a:bodyPr><a:lstStyle/>')
        for paragraph in value.split('\n'):
            xml += (f'<a:p><a:pPr algn="{alignment}"/><a:r><a:rPr {props}>'
                    f'{fill(color)}<a:latin typeface="Lato"/></a:rPr><a:t>{escape(paragraph)}</a:t>'
                    f'</a:r><a:endParaRPr {props}/></a:p>')
        xml += '</p:txBody>'
    return xml + '</p:sp>'


def rels(rows):
    inner = ''.join(f'<Relationship Id="rId{i}" Type="{R}/{kind}" Target="{target}"/>'
                    for i, (kind, target) in enumerate(rows, 1))
    return f'<Relationships xmlns="{PR}">{inner}</Relationships>'


def theme():
    palette = dict(dk1=INK, lt1=WHITE, dk2=DARK, lt2=PAPER, accent1=GREEN, accent2=LIME,
                   accent3=AMBER, accent4=SOFT, accent5=DEEP, accent6=TINT,
                   hlink=GREEN, folHlink=AMBER)
    colors = ''.join(f'<a:{key}><a:srgbClr val="{value}"/></a:{key}>'
                     for key, value in palette.items())
    fontset = '<a:latin typeface="Lato"/><a:ea typeface=""/><a:cs typeface=""/>'
    scheme_fill = '<a:solidFill><a:schemeClr val="phClr"/></a:solidFill>'
    lines = ''.join(f'<a:ln w="{w}">{scheme_fill}<a:prstDash val="solid"/></a:ln>'
                    for w in (6350, 12700, 19050))
    return (f'<a:theme xmlns:a="{A}" name="DGBOT"><a:themeElements>'
            f'<a:clrScheme name="DGBOT">{colors}</a:clrScheme><a:fontScheme name="Lato">'
            f'<a:majorFont>{fontset}</a:majorFont><a:minorFont>{fontset}</a:minorFont></a:fontScheme>'
            f'<a:fmtScheme name="DGBOT"><a:fillStyleLst>{scheme_fill * 3}</a:fillStyleLst>'
            f'<a:lnStyleLst>{lines}</a:lnStyleLst><a:effectStyleLst>'
            + '<a:effectStyle><a:effectLst/></a:effectStyle>' * 3
            + f'</a:effectStyleLst><a:bgFillStyleLst>{scheme_fill * 3}</a:bgFillStyleLst>'
            '</a:fmtScheme></a:themeElements></a:theme>')


def pptx(path):
    parts = {
        'ppt/presentation.xml': ('application/vnd.openxmlformats-officedocument.presentationml.presentation.main+xml',
            f'<p:presentation {NS}><p:sldMasterIdLst><p:sldMasterId id="2147483648" r:id="rId1"/>'
            '</p:sldMasterIdLst><p:sldIdLst>'
            + ''.join(f'<p:sldId id="{255 + n}" r:id="rId{n + 1}"/>' for n in range(1, len(slides)+1))
            + f'</p:sldIdLst><p:sldSz cx="{WIDTH * EMU}" cy="{HEIGHT * EMU}"/>'
            '<p:notesSz cx="6858000" cy="9144000"/></p:presentation>'),
        'ppt/slideMasters/slideMaster1.xml': ('application/vnd.openxmlformats-officedocument.presentationml.slideMaster+xml',
            f'<p:sldMaster {NS}><p:cSld><p:spTree>{GROUP}</p:spTree></p:cSld>{CLR}'
            '<p:sldLayoutIdLst><p:sldLayoutId id="2147483649" r:id="rId1"/></p:sldLayoutIdLst>'
            '<p:txStyles><p:titleStyle/><p:bodyStyle/><p:otherStyle/></p:txStyles></p:sldMaster>'),
        'ppt/slideLayouts/slideLayout1.xml': ('application/vnd.openxmlformats-officedocument.presentationml.slideLayout+xml',
            f'<p:sldLayout {NS} type="blank" preserve="1"><p:cSld name="Em branco"><p:spTree>'
            f'{GROUP}</p:spTree></p:cSld>{OVR}</p:sldLayout>'),
        'ppt/theme/theme1.xml': ('application/vnd.openxmlformats-officedocument.theme+xml', theme()),
    }
    relationships = {
        '_rels/.rels': rels([('officeDocument', 'ppt/presentation.xml')]),
        'ppt/_rels/presentation.xml.rels': rels([('slideMaster', 'slideMasters/slideMaster1.xml')]
            + [('slide', f'slides/slide{n}.xml') for n in range(1, len(slides)+1)]),
        'ppt/slideMasters/_rels/slideMaster1.xml.rels': rels([
            ('slideLayout', '../slideLayouts/slideLayout1.xml'), ('theme', '../theme/theme1.xml')]),
        'ppt/slideLayouts/_rels/slideLayout1.xml.rels': rels([('slideMaster', '../slideMasters/slideMaster1.xml')]),
    }
    for n, slide in enumerate(slides, 1):
        elements = ''.join(shape(i, item) for i, item in enumerate(slide.items, 2))
        parts[f'ppt/slides/slide{n}.xml'] = ('application/vnd.openxmlformats-officedocument.presentationml.slide+xml',
            f'<p:sld {NS}><p:cSld><p:spTree>{GROUP}{elements}</p:spTree></p:cSld>{OVR}</p:sld>')
        relationships[f'ppt/slides/_rels/slide{n}.xml.rels'] = rels([('slideLayout', '../slideLayouts/slideLayout1.xml')])
    types = (f'<Types xmlns="{CT}"><Default Extension="xml" ContentType="application/xml"/>'
             '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
             + ''.join(f'<Override PartName="/{name}" ContentType="{ctype}"/>' for name, (ctype, _) in parts.items())
             + '</Types>')
    with ZipFile(path, 'w', compression=ZIP_DEFLATED) as archive:
        archive.writestr('[Content_Types].xml', HEADER + types)
        for name, (_, body) in parts.items():
            archive.writestr(name, HEADER + body)
        for name, body in relationships.items():
            archive.writestr(name, HEADER + body)


if __name__ == '__main__':
    pdf(OUT / f'{FILENAME}.pdf')
    pptx(OUT / f'{FILENAME}.pptx')
