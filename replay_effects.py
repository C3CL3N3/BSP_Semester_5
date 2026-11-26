"""Procedural replay graphics. No simulation state or random generators are changed. As it is not an important part of the simulation, it was heavily codeveloped with the help of Codex. The code is not very clean, but it works well enough for the purpose of visualising the replay."""

import math


def formula_car(renderer, state):
    pg, surface = renderer.pg, renderer.surface
    length, width = renderer.vehicle.body_length_m, renderer.vehicle.body_width_m
    cosine, sine = math.cos(state.heading), math.sin(state.heading)

    def point(x, y):
        return renderer.point(state.x+x*cosine-y*sine, state.y+x*sine+y*cosine)

    def shape(points, colour):
        pg.draw.polygon(surface, colour, [point(x*length,y*width) for x,y in points])

    body = [(.42,.065),(.18,.12),(.08,.23),(-.22,.30),(-.35,.22),(-.44,.07),
            (-.44,-.07),(-.35,-.22),(-.22,-.30),(.08,-.23),(.18,-.12),(.42,-.065)]
    shadow = [(x+3,y+4) for x,y in [point(x*length,y*width) for x,y in body]]
    pg.draw.polygon(surface,(11,18,23),shadow)
    # Dark floor and visible suspension between the narrow body and open wheels.
    shape([(.25,.23),(-.38,.35),(-.38,-.35),(.25,-.23)],(22,28,33))
    for front, x in ((True,renderer.vehicle.lf_m),(False,-renderer.vehicle.lr_m)):
        for side in (-1,1):
            y = side*(width/2-.20)
            for offset in (-.17,.17):
                pg.draw.line(surface,(134,145,150),point(x+offset,side*width*.12),point(x,y),max(1,round(renderer.scale*.06)))
            angle = state.steering_angle if front else 0.
            def wheel_point(dx,dy):
                return point(x+dx*math.cos(angle)-dy*math.sin(angle), y+dx*math.sin(angle)+dy*math.cos(angle))
            pg.draw.polygon(surface,(8,12,16),[wheel_point(dx,dy) for dx,dy in ((.43,.18),(-.43,.18),(-.43,-.18),(.43,-.18))])
            pg.draw.line(surface,(182,151,62),wheel_point(-.31,side*.13),wheel_point(.31,side*.13),1)
    # Generic Formula-style wings, sidepods, narrow nose and engine cover.
    shape([(.49,.46),(.37,.46),(.37,-.46),(.49,-.46)],(16,23,30))
    shape([(.47,.44),(.43,.44),(.43,-.44),(.47,-.44)],(234,57,58))
    shape([(-.39,.43),(-.49,.43),(-.49,-.43),(-.39,-.43)],(18,25,31))
    shape([(-.43,.41),(-.47,.41),(-.47,-.41),(-.43,-.41)],(232,62,59))
    shape(body,(222,46,54))
    shape([(.43,.055),(.14,.075),(-.31,.035),(-.31,-.035),(.14,-.075),(.43,-.055)],(237,238,228))
    shape([(-.11,.12),(-.29,.07),(-.37,0),(-.29,-.07),(-.11,-.12)],(139,27,37))
    shape([(.08,.10),(-.08,.13),(-.18,.08),(-.18,-.08),(-.08,-.13),(.08,-.10)],(19,31,40))
    pg.draw.circle(surface,(255,204,68),point(-length*.07,0),max(1,round(renderer.scale*.14)))
    halo=[point(length*x,width*y) for x,y in ((-.12,.12),(.08,.12),(.14,0),(.08,-.12),(-.12,-.12))]
    pg.draw.lines(surface,(198,211,215),False,halo,max(1,round(renderer.scale*.045)))


def marker_blur_offset(row, scale, *, enabled=True):
    """A bounded 55 ms visual exposure, trailing opposite apparent ground motion."""
    speed = row['speed']
    if not enabled or speed <= 5:
        return (0.,0.)
    length = min(36.,speed*scale*.055)*min(1.,(speed-5.)/15.)
    lateral = max(-speed,min(speed,row.get('lateral_speed',0.)))
    forward = math.sqrt(max(0.,speed*speed-lateral*lateral))
    heading = row['heading']
    vx = forward*math.cos(heading)-lateral*math.sin(heading)
    vy = forward*math.sin(heading)+lateral*math.cos(heading)
    return length*vx/speed, -length*vy/speed


def build_kerbs(track):
    """Cache a closed strip of alternating kerb slabs in world coordinates."""
    count=max(8,2*math.ceil(track.length/5.6))
    step=track.length/count
    cells=[]
    for i in range(count):
        # Shared endpoints keep adjacent slabs joined, including at start/finish.
        samples=[track.path_pose((i+j/4)*step) for j in range(5)]
        for side in (-1,1):
            def edge(extra):
                return [(x-side*(track.width/2+extra)*math.sin(h),
                         y+side*(track.width/2+extra)*math.cos(h)) for x,y,h in samples]
            inner,outer=edge(.04),edge(.88)
            polygon=inner+outer[::-1]
            bevel=edge(.04)+edge(.18)[::-1]
            colour=(192,43,52) if i%2 else (211,219,216)
            xs,ys=zip(*polygon)
            cells.append(((min(xs),min(ys),max(xs),max(ys)),polygon,bevel,outer,colour))
    return cells


def roadside_markers(renderer, row, *, blur=True):
    """Continuous kerbs with a bevel, slab joints and optional marker-only blur."""
    pg,surface=renderer.pg,renderer.surface
    width,height=surface.get_size()
    ox,oy=renderer.origin
    left=renderer.cx-(ox+45)/renderer.scale
    right=renderer.cx+(width-ox+45)/renderer.scale
    bottom=renderer.cy-(height-oy+45)/renderer.scale
    top=renderer.cy+(oy+45)/renderer.scale
    markers,details=[],[]
    for (x0,y0,x1,y1),polygon,bevel,outer,colour in renderer.kerb_cells:
        if x1<left or x0>right or y1<bottom or y0>top:
            continue
        corners=[renderer.point(x,y) for x,y in polygon]
        markers.append((corners,colour))
        details.append(([renderer.point(x,y) for x,y in bevel],
                        [renderer.point(x,y) for x,y in outer],colour))
    dx,dy=marker_blur_offset(row,renderer.scale,enabled=blur)
    if math.hypot(dx,dy)>=1.:
        layer=getattr(renderer,'marker_blur_layer',None)
        if layer is None or layer.get_size()!=surface.get_size():
            layer=pg.Surface(surface.get_size(),pg.SRCALPHA)
            renderer.marker_blur_layer=layer
        layer.set_clip(surface.get_clip());layer.fill((0,0,0,0))
        for sample in range(7,0,-1):
            fraction=sample/7.;alpha=round(8+42*(1-fraction))
            for corners,colour in markers:
                pg.draw.polygon(layer,(*colour,alpha),[(round(x+dx*fraction),round(y+dy*fraction)) for x,y in corners])
        surface.blit(layer,(0,0))
    for (corners,colour),(bevel,outer,_) in zip(markers,details):
        pg.draw.lines(surface,(17,29,30),False,outer,max(2,round(renderer.scale*.16)))
        pg.draw.polygon(surface,colour,corners)
        pg.draw.polygon(surface,tuple(min(255,c+22) for c in colour),bevel)
        # A small seam between slabs adds texture without painting over the asphalt.
        pg.draw.line(surface,(109,109,106),corners[0],corners[-1],1)


def road_texture(renderer):
    """Subtle world-anchored asphalt grain makes ground movement visible."""
    surface = renderer.surface
    width,height = surface.get_size()
    ox,oy = renderer.origin
    step=3.5
    left=renderer.cx-ox/renderer.scale
    right=renderer.cx+(width-ox)/renderer.scale
    bottom=renderer.cy-(height-90-oy)/renderer.scale
    top=renderer.cy-(160-oy)/renderer.scale
    for ix in range(math.floor(left/step),math.ceil(right/step)):
        for iy in range(math.floor(bottom/step),math.ceil(top/step)):
            key=((ix*73856093) ^ (iy*19349663)) & 0xffff
            x=(ix+(key%97)/97)*step
            y=(iy+((key//97)%89)/89)*step
            px,py=renderer.point(x,y)
            if not (0<=px<width and 160<=py<height-90):
                continue
            # Texture only the rasterised road; never paint the surrounding grass.
            if surface.get_at((px,py))[:3] == (65,75,83):
                shade=-7 if key%2 else 6
                renderer.pg.draw.circle(surface,(65+shade,75+shade,83+shade),(px,py),max(1,round(renderer.scale*.08)))


def speed_display(renderer, row):
    pg, surface=renderer.pg,renderer.surface
    x,y=surface.get_width()-248,surface.get_height()-153
    pg.draw.rect(surface,(19,30,38),(x,y,224,58),border_radius=8)
    pg.draw.rect(surface,(68,87,100),(x,y,224,58),1,border_radius=8)
    text=renderer.speed_font.render(f"{row['speed']*3.6:03.0f}",True,(240,246,247))
    surface.blit(text,(x+12,y+2))
    surface.blit(renderer.small_font.render('KM/H',True,(149,175,189)),(x+94,y+17))
    ratio=min(1.,row['speed']/renderer.vehicle.max_speed_m_s)
    for i in range(12):
        colour=(74,208,188) if (i+.5)/12<=ratio else (43,59,68)
        pg.draw.rect(surface,colour,(x+12+i*17,y+44,13,4),border_radius=1)
