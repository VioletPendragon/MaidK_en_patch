"""Re-letter text baked into .pimg UI images.

ui_images.json:  { "<file>.pimg": { "<layer id or name>": spec, ... }, ... }
  spec = "TEXT"                 one text for the layer (button / plain text layer)
       = ["T1", null, "T3"]     several labels in one layer; boxes are auto-detected and
                                numbered (run `ui_img.py boxes <file>.pimg` to see the numbering)
       = {"text": ..., "size": px, "font": "SemiBold Condensed", "color": "#rrggbb", "mode": "plain|button|boxes"}
"""
import sys, os, json, re
import numpy as np
from PIL import Image, ImageDraw, ImageFont
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from psb import PSB, Res
import tlg
ROOT = os.path.dirname(HERE)
FONT = 'C:/Windows/Fonts/bahnschrift.ttf'

def font(size, var='SemiBold SemiCondensed'):
    f = ImageFont.truetype(FONT, max(6, int(size))); f.set_variation_by_name(var); return f

# ---------- analysis ----------
def is_plain(a):
    """mostly transparent layer = text drawn directly (no button art)"""
    return (a[..., 3] < 10).mean() > 0.55

def text_mask_vs_bg(a, bg):
    d = np.abs(a[..., :3].astype(int) - np.array(bg[:3])).sum(-1)
    d = np.where(a[..., 3] > 40, d, 0)
    thr = max(90, 0.45 * np.percentile(d, 99.5))   # adaptive: ignore faint background patterns
    return d > thr

def bbox(mask):
    ys, xs = np.nonzero(mask)
    if len(xs) == 0: return None
    return [int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1]

def dilate(m, rx, ry):
    o = m.copy()
    for dx in range(1, rx + 1): o[:, dx:] |= m[:, :-dx]; o[:, :-dx] |= m[:, dx:]
    m2 = o.copy()
    for dy in range(1, ry + 1): o[dy:, :] |= m2[:-dy, :]; o[:-dy, :] |= m2[dy:, :]
    return o

def components(mask):
    h, w = mask.shape; lab = np.zeros((h, w), np.int32); boxes = []; n = 0
    ys, xs = np.nonzero(mask)
    for y0, x0 in zip(ys, xs):
        if lab[y0, x0]: continue
        n += 1; st = [(y0, x0)]; lab[y0, x0] = n; bx = [x0, y0, x0, y0]
        while st:
            y, x = st.pop()
            bx[0] = min(bx[0], x); bx[1] = min(bx[1], y); bx[2] = max(bx[2], x); bx[3] = max(bx[3], y)
            for yy, xx in ((y-1, x), (y+1, x), (y, x-1), (y, x+1)):
                if 0 <= yy < h and 0 <= xx < w and mask[yy, xx] and not lab[yy, xx]:
                    lab[yy, xx] = n; st.append((yy, xx))
        boxes.append([bx[0], bx[1], bx[2] + 1, bx[3] + 1])
    return boxes

def detect_boxes(a):
    """white/bright text labels in a sheet layer -> boxes sorted in reading order"""
    lum = a[..., :3].astype(int).mean(-1)
    m = (lum > 170) & (a[..., 3] > 150)
    bxs = [b for b in components(dilate(m, 9, 3)) if (b[2]-b[0]) > 8 and (b[3]-b[1]) > 8]
    # shrink back by the dilation
    bxs = [[b[0]+9, b[1]+3, b[2]-9, b[3]-3] for b in bxs]
    bxs.sort(key=lambda b: (round(b[1] / 20), b[0]))
    return bxs

def detect_label_desc(a):
    """shortcut sheet: white key labels; description = bright text right of each label"""
    lum = a[..., :3].astype(int).mean(-1); op = a[..., 3] > 200
    white = (lum > 235) & op
    core = ~dilate(~white, 3, 3)          # erode: drops the thin connector lines
    labs = [[b[0]-3, b[1]-3, b[2]+3, b[3]+3] for b in components(core) if (b[3]-b[1]) >= 12 and (b[2]-b[0]) >= 30]
    labs.sort(key=lambda b: (round(b[1] / 12), b[0]))
    txt = (lum > 120) & (a[..., 3] > 60)
    out = []
    for b in labs:
        y0, y1 = b[1] - 2, b[3] + 2; x = b[2] + 3; last = x; gap = 0
        while x < a.shape[1] and gap < 28:
            col = txt[y0 + 3:y1 - 3, x]
            if col.any() and not white[y0+3:y1-3, x].mean() > 0.6: last = x; gap = 0
            else: gap += 1
            x += 1
        out.append((b, [b[2] + 3, y0, last + 1, y1]))
    return out

def inpaint_rows(a, mask):
    """replace masked pixels by horizontal interpolation of the nearest unmasked pixels"""
    out = a.astype(float)
    for y in np.nonzero(mask.any(1))[0]:
        row = mask[y]; xs = np.arange(len(row)); good = ~row
        if good.sum() == 0: out[y, row] = 0; continue
        for c in range(4):
            out[y, row, c] = np.interp(xs[row], xs[good], out[y, good, c])
    return out.round().clip(0, 255).astype(np.uint8)

def dominant_text_color(a, mask, bg):
    px = a[mask]
    if len(px) == 0: return (255, 255, 255)
    d = np.abs(px[:, :3].astype(int) - np.array(bg[:3])).sum(-1)
    strong = px[d >= np.percentile(d, 70)]
    return tuple(int(v) for v in np.median(strong[:, :3], 0))

# ---------- drawing ----------
def fit_font(text, max_w, size, var=None):
    vars_ = [var] if var else ['SemiBold SemiCondensed', 'SemiBold Condensed']
    s = size
    while s > 6:
        for v in vars_:
            f = font(s, v); w = max(f.getbbox(line)[2] for line in text.split('\n'))
            if w <= max_w: return f
        s -= 1
    return font(6, vars_[-1])

def draw_text(img, box, text, color, size, var=None, max_w=None):
    """draw centred text in box (x0,y0,x1,y1) on RGBA PIL image"""
    x0, y0, x1, y1 = box
    f = fit_font(text, max_w or (x1 - x0), size, var)
    layer = Image.new('RGBA', img.size, (0, 0, 0, 0)); d = ImageDraw.Draw(layer)
    lines = text.split('\n'); asc, desc = f.getmetrics(); lh = int((asc + desc) * 1.05)
    cap = f.getbbox('H'); cap_h = cap[3] - cap[1]
    total = lh * (len(lines) - 1) + cap_h
    top = (y0 + y1) / 2 - total / 2 - cap[1]
    for i, line in enumerate(lines):
        w = f.getbbox(line)[2]
        d.text(((x0 + x1) / 2 - w / 2, top + i * lh), line, font=f, fill=tuple(color) + (255,))
    img.alpha_composite(layer)

def jp_size(h):  # JP glyph box height -> Bahnschrift px size giving similar visual height
    return h * 1.0

# ---------- per-layer processing ----------
def process(im, spec):
    if isinstance(spec, (str, list)): spec = {'text': spec}
    text = spec.get('text'); a = np.array(im)
    mode = spec.get('mode') or ('boxes' if isinstance(text, list) else ('plain' if is_plain(a) else 'button'))
    var = spec.get('font'); col = spec.get('color')
    col = tuple(int(col[i:i+2], 16) for i in (1, 3, 5)) if col else None
    if mode == 'plain':
        m = a[..., 3] > 40; b = bbox(m) or [0, 0, im.width, im.height]
        color = col or tuple(int(v) for v in np.median(a[m][:, :3], 0)) if m.any() else (255, 255, 255)
        size = spec.get('size') or jp_size((b[3] - b[1]) / max(1, text.count('\n') + 1))
        f = fit_font(text, spec.get('max_width', 10**6), size, var)
        tw = max(f.getbbox(l)[2] for l in text.split('\n')) + 8
        W = max(im.width, int(tw)); H = im.height
        new = Image.new('RGBA', (W, H), (0, 0, 0, 0))
        if spec.get('align') == 'left':
            draw_text(new, [0, 0, int(tw), H], text, color, size, var, max_w=spec.get('max_width', W)); return new, 0
        draw_text(new, [0, 0, W, H], text, color, size, var, max_w=spec.get('max_width', W))
        return new, (W - im.width) // 2
    if mode == 'button':
        h, w = a.shape[:2]
        cx0, cx1, cy0, cy1 = int(w*.10), int(w*.90), int(h*.30), int(h*.70)
        bg = tuple(int(v) for v in np.median(a[cy0:cy1, cx0:cx1].reshape(-1, 4), 0))
        def rowbg(y):   # row belongs to the fill area if its typical colour matches the fill
            r = a[y, cx0:cx1]; return np.abs(np.median(r[:, :3], 0) - np.array(bg[:3])).sum() < 60 and np.median(r[:, 3]) > 200
        while cy0 > 0 and rowbg(cy0 - 1): cy0 -= 1
        while cy1 < h and rowbg(cy1): cy1 += 1
        def colbg(x):
            c = a[cy0:cy1, x]; return np.abs(np.median(c[:, :3], 0) - np.array(bg[:3])).sum() < 60 and np.median(c[:, 3]) > 200
        while cx0 > 0 and colbg(cx0 - 1): cx0 -= 1
        while cx1 < w and colbg(cx1): cx1 += 1
        crop = a[cy0:cy1, cx0:cx1]
        m = np.zeros(a.shape[:2], bool); m[cy0:cy1, cx0:cx1] = text_mask_vs_bg(crop, bg)
        b = bbox(m)
        if not b: return im, 0
        color = col or dominant_text_color(a, m, bg)
        a2 = inpaint_rows(a, dilate(m, 2, 2) & _box_mask(a, b, 3))
        out = Image.fromarray(a2, 'RGBA')
        size = spec.get('size') or jp_size(b[3] - b[1]) * 0.9
        draw_text(out, [cx0, b[1], cx1, b[3]], text, color, size, var)
        return out, 0
    if mode == 'boxes':
        boxes = detect_boxes(a); out = a.copy()
        jobs = []
        for i, t in enumerate(text):
            if t is None or i >= len(boxes): continue
            b = boxes[i]; pad = 2
            sub = a[max(0,b[1]-pad):b[3]+pad, max(0,b[0]-pad):b[2]+pad]
            # local background = median of a ring around the box
            ring = np.concatenate([a[max(0,b[1]-pad-2):max(0,b[1]-pad), b[0]:b[2]].reshape(-1,4), a[b[3]+pad:b[3]+pad+2, b[0]:b[2]].reshape(-1,4)]) if b[1]-pad-2 >= 0 else sub.reshape(-1,4)
            bg = tuple(int(v) for v in np.median(ring, 0)) if len(ring) else (0, 0, 0, 0)
            m = np.zeros(a.shape[:2], bool); bm = _box_mask(a, b, pad); m[bm] = True
            tm = (a[..., :3].astype(int).mean(-1) > 120) & (a[..., 3] > 60) & m
            color = col or dominant_text_color(a, tm, bg)
            out = inpaint_rows(out, dilate(tm, 2, 2) & _box_mask(a, b, pad + 2))
            jobs.append((b, t, color))
        img = Image.fromarray(out, 'RGBA')
        for b, t, color in jobs:
            size = (spec.get('size') or jp_size(b[3] - b[1]) * 0.95)
            # allow the label to grow sideways up to its bar
            draw_text(img, [b[0] - 30, b[1], b[2] + 30, b[3]], t, color, size, var)
        return img, 0
    if mode == 'region':   # erase text inside spec['box'] of a big image and draw centred text
        x0, y0, x1, y1 = spec['box']; sub = a[y0:y1, x0:x1]
        ring = np.concatenate([sub[0], sub[-1], sub[:, 0], sub[:, -1]])
        bg = tuple(int(v) for v in np.median(ring, 0))
        m = np.zeros(a.shape[:2], bool); m[y0:y1, x0:x1] = text_mask_vs_bg(sub, bg)
        color = col or dominant_text_color(a, m, bg)
        out = Image.fromarray(inpaint_rows(a, dilate(m, 3, 3) & _box_mask(a, [x0, y0, x1, y1], 0)), 'RGBA')
        draw_text(out, [x0, y0, x1, y1], text, color, spec.get('size') or (y1 - y0) * 0.6, var, max_w=spec.get('max_width', x1 - x0))
        return out, 0
    if mode == 'manual':   # explicit boxes [x0,y0,x1,y1,"text"], text left-aligned
        out = a.copy(); jobs = []
        lum = a[..., :3].astype(int).mean(-1)
        for x0, y0, x1, y1, t in spec['boxes']:
            b = [x0, y0, x1, y1]
            tm = (lum > 120) & (a[..., 3] > 60) & _box_mask(a, b, 0)
            color = col or dominant_text_color(a, tm, (0, 0, 0, 0))
            out = inpaint_rows(out, dilate(tm, 1, 1) & _box_mask(a, b, 1))
            jobs.append((b, t, color))
        img = Image.fromarray(out, 'RGBA'); d = ImageDraw.Draw(img)
        for b, t, color in jobs:
            size = spec.get('size') or 26
            f = fit_font(t, spec.get('max_width', 260), size, var or 'SemiBold Condensed')
            cap = f.getbbox('H'); y = (b[1] + b[3]) / 2 - (cap[3] - cap[1]) / 2 - cap[1]
            layer = Image.new('RGBA', img.size, (0, 0, 0, 0)); ImageDraw.Draw(layer).text((b[0] + 4, y), t, font=f, fill=tuple(color) + (255,))
            img.alpha_composite(layer)
        return img, 0
    if mode == 'labels':
        items = detect_label_desc(a); out = a.copy(); jobs = []
        for i, t in enumerate(text):
            if t is None or i >= len(items): continue
            lab, b = items[i]
            lum = a[..., :3].astype(int).mean(-1)
            tm = (lum > 120) & (a[..., 3] > 60) & _box_mask(a, b, 0)
            color = col or dominant_text_color(a, tm, (0, 0, 0, 0))
            out = inpaint_rows(out, dilate(tm, 1, 1) & _box_mask(a, b, 1))
            jobs.append((b, t, color))
        img = Image.fromarray(out, 'RGBA')
        for b, t, color in jobs:
            size = spec.get('size') or jp_size(b[3] - b[1] - 6) * 0.9
            w = font(size, 'SemiBold Condensed').getbbox(t)[2]
            draw_text(img, [b[0] + 6, b[1], b[0] + 6 + max(w, 10) + 2, b[3]], t, color, size, var, max_w=max(b[2]-b[0], spec.get('max_width', 0)) + 40)
        return img, 0
    raise ValueError(mode)

def _box_mask(a, b, pad):
    m = np.zeros(a.shape[:2], bool); m[max(0, b[1]-pad):b[3]+pad, max(0, b[0]-pad):b[2]+pad] = True; return m

# ---------- pimg level ----------
def layer_map(p):
    return {str(l['layer_id']): l for l in p.root['layers']} | {l['name']: l for l in p.root['layers']}

def build_pimg(src, specs):
    p = PSB(open(src, 'rb').read()); lm = layer_map(p); done = {}
    for key, spec in specs.items():
        if key.startswith('_'): continue
        l = lm.get(str(key))
        if not l: print('  !! no layer', key); continue
        res = p.root.get(f"{l['layer_id']}.tlg")
        if not isinstance(res, Res): print('  !! layer has no image', key); continue
        im = tlg.decode(p.chunks[res.idx])
        new, dx = process(im, spec)
        p.chunks[res.idx] = tlg.encode(new)
        for L in p.root['layers']:
            if p.root.get(f"{L['layer_id']}.tlg") is res or (isinstance(p.root.get(f"{L['layer_id']}.tlg"), Res) and p.root[f"{L['layer_id']}.tlg"].idx == res.idx):
                L['width'] = new.width; L['height'] = new.height; L['left'] = L['left'] - dx
        done[key] = new
    return p.build(), done

def main():
    sys.stdout.reconfigure(encoding='utf-8')
    cfg = json.load(open(os.path.join(ROOT, 'config.json'), encoding='utf-8'))
    patch = os.path.join(cfg['game_dir'], 'tl_patch'); os.makedirs(patch, exist_ok=True)
    spec = json.load(open(os.path.join(ROOT, 'ui_images.json'), encoding='utf-8'))
    prev = os.path.join(ROOT, 'preview'); os.makedirs(prev, exist_ok=True)
    cmd = sys.argv[1] if len(sys.argv) > 1 else 'build'
    if cmd == 'boxes':   # numbered box preview for a sheet layer: ui_img.py boxes option.pimg 8976
        p = PSB(open(os.path.join(ROOT, 'dump', sys.argv[2]), 'rb').read()); l = layer_map(p)[sys.argv[3]]
        im = tlg.decode(p.chunks[p.root[f"{l['layer_id']}.tlg"].idx]); bg = Image.new('RGBA', im.size, (60, 60, 80, 255)); bg.alpha_composite(im)
        d = ImageDraw.Draw(bg); f = ImageFont.truetype('C:/Windows/Fonts/arial.ttf', 14)
        if len(sys.argv) > 4 and sys.argv[4] == 'labels':
            for i, (lab, b) in enumerate(detect_label_desc(np.array(im))):
                d.rectangle(b, outline=(255, 255, 0)); d.text((lab[0], lab[1] - 15), str(i), fill=(0, 255, 0), font=f)
        else:
            for i, b in enumerate(detect_boxes(np.array(im))):
                d.rectangle(b, outline=(255, 255, 0)); d.text((b[0], b[1] - 15), str(i), fill=(0, 255, 0), font=f)
        out = os.path.join(prev, f'boxes_{sys.argv[2]}_{sys.argv[3]}.png'); bg.convert('RGB').save(out); print(out); return
    for name, specs in spec.items():
        if name.startswith('_'): continue
        data, done = build_pimg(os.path.join(ROOT, 'dump', name), specs)
        open(os.path.join(patch, name), 'wb').write(data)
        # preview sheet
        W = 1400; x = y = rh = 0; sheet = Image.new('RGBA', (W, 2400), (70, 70, 90, 255))
        for k, im in done.items():
            if x + im.width > W: x = 0; y += rh + 6; rh = 0
            if y + im.height > 2400: break
            sheet.alpha_composite(im, (x, y)); x += im.width + 6; rh = max(rh, im.height)
        sheet.crop((0, 0, W, min(2400, y + rh + 6))).convert('RGB').save(os.path.join(prev, name + '.png'))
        print(f'{name}: {len(done)} layers -> {patch}')

if __name__ == '__main__': main()
