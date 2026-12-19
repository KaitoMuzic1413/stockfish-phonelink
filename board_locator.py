"""Find a flat, alternating 8 by 8 chessboard in a screen image."""
from itertools import groupby
from statistics import median
from array import array
from heapq import heappush, heapreplace
from PIL import Image, ImageOps, ImageFilter


def _runs(values):
    result = []
    pos = 0
    for color, group in groupby(values):
        length = sum(1 for _ in group)
        result.append((pos, length, color))
        pos += length
    return result


def _stripes(runs):
    for i in range(len(runs) - 5):
        group = runs[i:i + 6]
        lengths = [r[1] for r in group]
        cell = median(lengths)
        if cell < 9 or cell > 150:
            continue
        a, b = group[0][2], group[1][2]
        if sum(abs(a[k] - b[k]) for k in range(3)) < 35:
            continue
        if any(r[2] != (a if j % 2 == 0 else b) for j, r in enumerate(group)):
            continue
        if max(abs(n - cell) for n in lengths) > max(2, cell * .16):
            continue
        yield group[0][0], cell, a, b


def _locate_flat_board(image):
    """Return a square bounding box in original image pixels, or None."""
    original_w, original_h = image.size
    factor = min(1, 1100 / max(image.size))
    small = image.resize((round(original_w * factor), round(original_h * factor)), Image.Resampling.NEAREST)
    small = ImageOps.posterize(small.convert('RGB'), 4)
    w, h = small.size
    px = small.load()
    horizontal = set()
    for y in range(1, h, 3):
        for x, cell, _, _ in _stripes(_runs(px[i, y] for i in range(w))):
            for offset in range(3):
                left = round(x - offset * cell)
                key = (left, round(cell, 1))
                if left >= 0 and left + 8 * cell <= w + 2:
                    horizontal.add(key)
    best = None
    best_score = 0
    for left, cell in horizontal:
        x = min(w - 1, round(left + cell * .09))
        for y, vcell, a, b in _stripes(_runs(px[x, j] for j in range(h))):
            if abs(vcell - cell) > max(2, cell * .16):
                continue
            for offset in range(3):
                top = round(y - offset * cell)
                span = 8 * cell
                if top < 0 or top + span > h + 2:
                    continue
                matches = reverse = 0
                for r in range(8):
                    for c in range(8):
                        xx = min(w - 1, round(left + (c + .09) * cell))
                        yy = min(h - 1, round(top + (r + .09) * cell))
                        if px[xx, yy] == (a if (r + c) % 2 == 0 else b):
                            matches += 1
                        if px[xx, yy] == (b if (r + c) % 2 == 0 else a):
                            reverse += 1
                # The stripe can begin on either color.
                matches = max(matches, reverse)
                score = matches / 64
                if score >= .87 and (score, span) > (best_score, best[2] if best else 0):
                    best_score = score
                    best = (left, top, span)
    if not best:
        return None
    left, top, span = best
    sx, sy = original_w / w, original_h / h
    # Board is square in the source image.
    x, y = round(left * sx), round(top * sy)
    size = round(span * min(sx, sy))
    return (x, y, x + size, y + size)


def _locate_textured_board(image):
    # Compare average colors inside squares. Texture is averaged away.
    ow, oh = image.size
    scale = min(1, 1000 / max(ow, oh))
    gray = ImageOps.grayscale(image.resize((round(ow*scale), round(oh*scale))))
    w, h = gray.size
    data = gray.tobytes(); stride = w + 1
    integral = array('I', [0]) * ((h+1)*stride)
    for y in range(h):
        total = 0; row = (y+1)*stride; above = y*stride; src = y*w
        for x in range(w):
            total += data[src+x]; integral[row+x+1] = integral[above+x+1] + total
    def patch(x, y, size):
        x=max(0,min(w-1,int(x))); y=max(0,min(h-1,int(y)))
        x2=min(w,x+max(1,size)); y2=min(h,y+max(1,size))
        return (integral[y2*stride+x2]-integral[y*stride+x2]-integral[y2*stride+x]+integral[y*stride+x])/((x2-x)*(y2-y))
    def quality(x,y,s,indices):
        if x<0 or y<0 or x+8*s>w or y+8*s>h:return 0
        groups=[[],[]]; p=max(1,int(s*.16))
        for r in indices:
            for c in indices:
                # Top corners avoid most pieces and square highlights.
                v=(patch(x+(c+.12)*s,y+(r+.12)*s,p)+patch(x+(c+.72)*s,y+(r+.12)*s,p))/2
                groups[(r+c)&1].append(v)
        means=[sum(g)/len(g) for g in groups]; contrast=abs(means[0]-means[1])
        if contrast<7:return 0
        deviation=sum(abs(v-means[k]) for k,g in enumerate(groups) for v in g)/(len(groups[0])+len(groups[1]))
        return contrast/(deviation+4)
    blurred=gray.filter(ImageFilter.GaussianBlur(1.5)).tobytes()
    ex=[0.0]*w; ey=[0.0]*h
    for y in range(2,h-2):
        row=y*w
        for x in range(2,w-2):
            ex[x]+=abs(blurred[row+x+2]-blurred[row+x-2])
            ey[y]+=abs(blurred[row+2*w+x]-blurred[row-2*w+x])
    def axis_candidates(edges,s,extent):
        found=[]
        for pos in range(0,int(extent-8*s)+1,2):
            edge=sum(edges[min(extent-1,round(pos+k*s))] for k in range(1,8))
            inner=sum(edges[min(extent-1,round(pos+(k+.5)*s))] for k in range(8))
            found.append((edge/7-inner/8,pos))
        found.sort(reverse=True)
        return [p for _,p in found[:8]]
    def bordered_quality(x,y,s):
        q=quality(x,y,s,range(8))
        if q<1:return 0
        p=max(1,int(s*.16))
        vals=[[],[]]
        for r in range(8):
            for c in range(8):vals[(r+c)&1].append(patch(x+(c+.12)*s,y+(r+.12)*s,p))
        means=[sum(v)/len(v) for v in vals]; same=total=0
        for r,c in [(r,c) for r in (-1,8) for c in range(8)]+[(r,c) for c in (-1,8) for r in range(8)]:
            xx=x+(c+.2)*s; yy=y+(r+.2)*s
            if not (0<=xx<w-p and 0<=yy<h-p):continue
            v=patch(xx,yy,p); k=(r+c)&1
            same+=abs(v-means[k])<abs(v-means[1-k]); total+=1
        return q*(1-.45*same/max(1,total))
    candidates=[]
    for half in range(20,int(min(w,h)/4)+1):
        s=half/2
        xs=axis_candidates(ex,s,w)
        for y in range(0,int(h-8*s)+1,2):
            for x in xs:
                if quality(x,y,s,(0,1,6,7))<1.4:continue
                q=bordered_quality(x,y,s)
                if len(candidates)<35:heappush(candidates,(q,x,y,s))
                elif q>candidates[0][0]:heapreplace(candidates,(q,x,y,s))
    best=None
    for _,x,y,s in sorted(candidates,reverse=True):
        for ds in (-.25,0,.25):
            for dy in (-2,-1,0,1,2):
                for dx in (-2,-1,0,1,2):
                    q=bordered_quality(x+dx,y+dy,s+ds)
                    if best is None or q>best[0]:best=(q,x+dx,y+dy,s+ds)
    if not best or best[0]<1.15:return None
    _,x,y,s=best
    def edge_fit(x,y,s):
        if x<2 or y<2 or x+8*s>w-2 or y+8*s>h-2:return -1
        total=count=0; stride_sample=max(2,int(s/6))
        for k in range(1,8):
            vx=round(x+k*s); hy=round(y+k*s)
            for t in range(2,int(8*s)-2,stride_sample):
                yy=round(y+t); xx=round(x+t)
                total+=abs(blurred[yy*w+vx+2]-blurred[yy*w+vx-2])
                total+=abs(blurred[(hy+2)*w+xx]-blurred[(hy-2)*w+xx]); count+=2
        return total/max(1,count)
    fit=(edge_fit(x,y,s),x,y,s)
    for ds in (-.04*s,-.02*s,0,.02*s,.04*s):
        for dy in range(-int(s*.4),int(s*.4)+1,2):
            for dx in range(-int(s*.4),int(s*.4)+1,2):
                candidate=(edge_fit(x+dx,y+dy,s+ds),x+dx,y+dy,s+ds)
                if candidate[0]>fit[0]:fit=candidate
    _,x,y,s=fit; sx=ow/w; sy=oh/h
    left,top=round(x*sx),round(y*sy); size=round(8*s*min(sx,sy))
    return (left,top,left+size,top+size)


def refine_green_board(image, box):
    """Align the crop to the grid edges of a green textured board."""
    import numpy as np
    import cv2
    x,y,x2,y2=box; size=x2-x
    rgb=np.asarray(image.convert('RGB'))
    tile=rgb[y:y2,x:x2].astype(float)
    if not tile.size or not ((tile[:,:,1]>tile[:,:,0]*1.10) &
                            (tile[:,:,1]>tile[:,:,2]*1.15)).mean()>.45:return box
    pad=round(size*.10)
    left=max(0,x-pad); top=max(0,y-pad)
    right=min(image.width,x2+pad); bottom=min(image.height,y2+pad)
    crop=rgb[top:bottom,left:right,1]
    blurred=cv2.GaussianBlur(crop,(0,0),1.6)
    gx=np.abs(cv2.Sobel(blurred,cv2.CV_32F,1,0,ksize=3))
    gy=np.abs(cv2.Sobel(blurred,cv2.CV_32F,0,1,ksize=3))
    # Project grid edges over most of the board to suppress individual pieces.
    vx=gx[max(0,y-top+round(size*.10)):min(gx.shape[0],y-top+round(size*.90))].mean(axis=0)
    vy=gy[:,max(0,x-left+round(size*.10)):min(gy.shape[1],x-left+round(size*.90))].mean(axis=1)
    def axis(projection,origin,span):
        best=(-1,None)
        for start in range(max(0,origin-span),min(len(projection),origin+span+1)):
            points=np.rint(start+np.arange(1,8)*candidate_size/8).astype(int)
            if points[-1]>=len(projection):continue
            score=float(projection[points].mean())
            if score>best[0]:best=(score,start)
        return best
    best=(-1,None)
    for candidate_size in range(round(size*.97),round(size*1.06)+1):
        sx,px=axis(vx,x-left,round(size*.04))
        sy,py=axis(vy,y-top,round(size*.04))
        if px is None or py is None:continue
        if px+candidate_size>right-left or py+candidate_size>bottom-top:continue
        if sx+sy>best[0]:best=(sx+sy,(left+px,top+py,candidate_size))
    if best[1] is None:return box
    nx,ny,ns=best[1]
    return nx,ny,nx+ns,ny+ns


def _locate_green_board(image):
    """Find the full green board from its connected background."""
    import numpy as np
    import cv2
    rgb=np.asarray(image.convert('RGB'))
    r,g,b=rgb.transpose(2,0,1).astype(np.float32)
    mask=((g>r*1.10)&(g>b*1.15)).astype(np.uint8)*255
    closed=cv2.morphologyEx(mask,cv2.MORPH_CLOSE,cv2.getStructuringElement(cv2.MORPH_RECT,(15,15)))
    count,labels,stats,_=cv2.connectedComponentsWithStats(closed,8)
    best=None
    for x,y,w,h,area in stats[1:]:
        if min(w,h)<90 or abs(w-h)>max(5,min(w,h)*.07):continue
        if area/(w*h)<.48:continue
        size=round((int(w)+int(h))/2)
        # Check alternating square brightness to reject unrelated green regions.
        values=[[],[]]
        for row in range(8):
            for col in range(8):
                x0=round(x+(col+.12)*w/8); x1=round(x+(col+.38)*w/8)
                y0=round(y+(row+.12)*h/8); y1=round(y+(row+.38)*h/8)
                patch=g[y0:y1,x0:x1]; valid=mask[y0:y1,x0:x1]>0
                if valid.sum()>3:values[(row+col)%2].append(float(np.median(patch[valid])))
        if min(map(len,values))<24:continue
        contrast=abs(np.median(values[0])-np.median(values[1]))
        if contrast<8:continue
        score=contrast*area/(w*h)
        if best is None or score>best[0]:best=(score,(int(x),int(y),int(x+w),int(y+h)))
    return best[1] if best else None


def locate_board(image):
    green_box=_locate_green_board(image)
    if green_box:
        # The background component includes the entire board, including the
        # first and last ranks. Avoid an edge fit drifting by one rank.
        return green_box
    box=_locate_textured_board(image) or _locate_flat_board(image)
    return refine_green_board(image,box) if box else None


def inspect_start(image):
    """Estimate whether the board is at the start and the bottom piece color.

    The player's side is assumed to be at the bottom of the phone board.
    Return (is_start, bottom_is_white_or_None).
    """
    cell = image.width / 8
    from PIL import ImageStat
    mean=ImageStat.Stat(image.resize((32,32)).convert('RGB')).mean
    green=mean[1]>mean[0]*1.08 and mean[1]>mean[2]*1.12
    occupied = []
    for r in range(8):
        row = []
        for c in range(8):
            tile = image.crop((round(c * cell), round(r * cell), round((c + 1) * cell), round((r + 1) * cell)))
            tile = tile.convert('RGB').resize((24, 24))
            pix = tile.load()
            corners = [pix[x, y] for x, y in ((1, 1), (22, 1), (1, 22), (22, 22))]
            bg = tuple(sorted(p[k] for p in corners)[1] for k in range(3))
            ink = []
            for y in range(5, 19):
                for x in range(5, 19):
                    p = pix[x, y]
                    if green:
                        brightness=sum(p)/3
                        if not (p[1]>p[0]*1.12 and p[1]>p[2]*1.12) and (brightness<105 or brightness>165):ink.append(brightness)
                    elif sum(abs(p[k] - bg[k]) for k in range(3)) > 105:
                        ink.append(sum(p) / 3)
            row.append(ink if len(ink) > 18 else [])
        occupied.append(row)
    outer = sum(bool(occupied[r][c]) for r in (0, 1, 6, 7) for c in range(8))
    middle = sum(bool(occupied[r][c]) for r in (2, 3, 4, 5) for c in range(8))
    if outer < 31 or middle > 0:
        return False, None
    top = [v for r in (0, 1) for tile in occupied[r] for v in tile]
    bottom = [v for r in (6, 7) for tile in occupied[r] for v in tile]
    if not top or not bottom:
        return True, None
    delta = median(bottom) - median(top)
    return True, (delta > 0 if abs(delta) >= 18 else None)
