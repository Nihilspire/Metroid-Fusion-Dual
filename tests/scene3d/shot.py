# Renders SceneDump outputs in headless Chromium with Renderer3D's own shaders.
# python3 shot.py out_prefix file.s3d [cam,cam,...]     cams: tilt diorama low far hero flat (add ! for no HUD). SIZE=WxH sets the size.
# The pictures hold game art: they go in the project's Renders folder, never in chat or a published page.
import base64, os, re, sys
from playwright.sync_api import sync_playwright
here = os.path.dirname(os.path.abspath(__file__))
java = open(here + '/../../app/src/com/jack/fusiondual/Renderer3D.java').read()
def glsl(name):
    s = re.search(r'static final String ' + name + r' =\s*(.*?);\n', java, re.S).group(1)
    return ''.join(re.findall(r'"((?:[^"\\]|\\.)*)"', s)).encode().decode('unicode_escape')
out, src = sys.argv[1], sys.argv[2]
cams = (sys.argv[3] if len(sys.argv) > 3 else 'tilt,diorama,low,far,hero').split(',')
vw, vh = (int(v) for v in os.environ.get('SIZE', '800x533').split('x'))
with sync_playwright() as p:
    b = p.chromium.launch(args=['--use-gl=angle', '--use-angle=swiftshader', '--enable-webgl', '--ignore-gpu-blocklist', '--enable-unsafe-swiftshader'])
    pg = b.new_page(viewport={'width': vw, 'height': vh}); errs = []
    pg.on('pageerror', lambda e: errs.append(str(e))); pg.on('console', lambda m: errs.append(m.text))
    pg.goto('file://' + here + '/view.html')
    pg.evaluate('(a) => { window.VS = a[0]; window.FS = a[1]; }', [glsl('VS'), glsl('FS')])
    print(pg.evaluate('(a) => load(a)', base64.b64encode(open(src, 'rb').read()).decode()))
    for c in cams:
        e = pg.evaluate('(c) => draw(c.split("!")[0], c.indexOf("!") < 0)', c)
        pg.screenshot(path=f'{out}_{c.replace("!", "")}.png')
        if e: errs.append(f'gl error {e}')
    print([e for e in errs if 'GPU stall' not in e][:6])
    b.close()
