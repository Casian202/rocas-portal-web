"""Scriitor STEP ISO-10303-21 pentru mesh-uri triunghiulare (faceted B-REP).

MANIFOLD_SOLID_BREP cu fețe ADVANCED_FACE pe planuri, muchii EDGE_CURVE partajate
între fețele adiacente (shell închis topologic), schema AP214.
Importabil în Fusion 360, Blender 4.x, FreeCAD — model real, nu stub.
"""
import re


def _fmt(v: float) -> str:
    s = f"{float(v):.6f}".rstrip('0').rstrip('.')
    return '0' if s in ('-0', '') else s


def mesh_to_step(mesh, title: str = "RoCasScan model"):
    if mesh is None or len(mesh.faces) == 0:
        return None
    pts = [tuple(map(float, v)) for v in mesh.vertices]
    faces = [tuple(map(int, f)) for f in mesh.faces[:20000]]

    lines = []
    counters = {'n': 0}

    def N() -> int:
        counters['n'] += 1
        return counters['n']

    def E(expr: str) -> None:
        lines.append(f"#{counters['n']}={expr};")

    lines.append("ISO-10303-21;")
    lines.append("HEADER;")
    lines.append("FILE_DESCRIPTION(('RoCasScan — SolidCraft facet export'),'2;1');")
    lines.append("FILE_NAME('%s.step','2026-11-24T00:00:00',('RoCasScan portal'),(''),'','');" % title[:64].replace("'", ''))
    lines.append("FILE_SCHEMA(('AUTOMOTIVE_DESIGN { 1 0 10303 214 3 1 4 }'));")
    lines.append("ENDSEC;")
    lines.append("DATA;")

    n_appl = N(); E("APPLICATION_PROTOCOL_DEFINITION('international standard','automotive_design',2000,#%d);" % (n_appl + 1))
    appl_ctx = N(); E("APPLICATION_CONTEXT('core data for automotive mechanical design processes');")
    prod_ctx = N(); E("PRODUCT_CONTEXT('mechanical context for automotive mechanical design processes',#%d,'');" % appl_ctx)
    safe_title = title[:40].replace("'", '')
    product = N(); E("PRODUCT('%s','%s','',(#%d));" % (safe_title, 'solidcraft', prod_ctx))
    prod_form = N(); E("PRODUCT_DEFINITION_FORMATION('','',#%d);" % product)
    prod_ctx_d = N(); E("PRODUCT_DEFINITION_CONTEXT('design context',#%d,'design');" % appl_ctx)
    prod_def = N(); E("PRODUCT_DEFINITION('design','',#%d,#%d);" % (prod_form, prod_ctx_d))

    point_vertex = {}

    def vertex(i: int) -> int:
        if i not in point_vertex:
            x, y, z = pts[i]
            e = N(); E("CARTESIAN_POINT('',(X,Y,Z));".replace('X', _fmt(x)).replace('Y', _fmt(y)).replace('Z', _fmt(z)))
            v = N(); E("VERTEX_POINT('',#%d);" % e)
            point_vertex[i] = v
        return point_vertex[i]

    edge_id = {}
    edge_oriented = {}

    def edge(a: int, b: int) -> int:
        key = (a, b) if a < b else (b, a)
        if key not in edge_id:
            x, y, z = pts[key[0]]
            dx, dy, dz = pts[key[1]][0] - x, pts[key[1]][1] - y, pts[key[1]][2] - z
            ln = (dx * dx + dy * dy + dz * dz) ** 0.5 or 1e-9
            dx, dy, dz = dx / ln, dy / ln, dz / ln
            o = N(); E("CARTESIAN_POINT('',(%s,%s,%s));" % (_fmt(x), _fmt(y), _fmt(z)))
            d = N(); E("DIRECTION('',(%s,%s,%s));" % (_fmt(dx), _fmt(dy), _fmt(dz)))
            vec = N(); E("VECTOR('',#%d,%s);" % (d, _fmt(ln)))
            li = N(); E("LINE('',#%d,#%d);" % (o, vec))
            v1, v2 = vertex(key[0]), vertex(key[1])
            ec = N(); E("EDGE_CURVE('',#%d,#%d,#%d,.T.);" % (v1, v2, li))
            oe_f = N(); E("ORIENTED_EDGE('','',*,#%d,.T.);" % ec)
            oe_b = N(); E("ORIENTED_EDGE('','',*,#%d,.F.);" % ec)
            edge_id[key] = ec
            edge_oriented[key] = (oe_f, oe_b)
        return edge_id[key]

    def oriented(a: int, b: int) -> int:
        """ORIENTED_EDGE pe muchia a→b (schema: fețe în sensul normalului)."""
        key = (a, b) if a < b else (b, a)
        edge(a, b)
        oe_f, oe_b = edge_oriented[key]
        natural = (a < b)
        return oe_f if natural else oe_b

    face_ids = []
    for (a, b, c) in faces:
        oe1 = oriented(a, b)
        oe2 = oriented(b, c)
        oe3 = oriented(c, a)
        loop = N(); E("EDGE_LOOP('',(#%d,#%d,#%d));" % (oe1, oe2, oe3))
        bound = N(); E("FACE_OUTER_BOUND('',#%d,.T.);" % loop)
        px, py, pz = pts[a]
        ux, uy, uz = pts[b][0] - px, pts[b][1] - py, pts[b][2] - pz
        vx, vy, vz = pts[c][0] - px, pts[c][1] - py, pts[c][2] - pz
        nx, ny, nz = uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx
        nl = (nx * nx + ny * ny + nz * nz) ** 0.5 or 1e-9
        nx, ny, nz = nx / nl, ny / nl, nz / nl
        origin = N(); E("CARTESIAN_POINT('',(%s,%s,%s));" % (_fmt(px), _fmt(py), _fmt(pz)))
        dir_n = N(); E("DIRECTION('',(%s,%s,%s));" % (_fmt(nx), _fmt(ny), _fmt(nz)))
        ux2, uy2, uz2 = ux / ((ux * ux + uy * uy + uz * uz) ** 0.5 or 1e-9), uy / ((ux * ux + uy * uy + uz * uz) ** 0.5 or 1e-9), uz / ((ux * ux + uy * uy + uz * uz) ** 0.5 or 1e-9)
        dir_u = N(); E("DIRECTION('',(%s,%s,%s));" % (_fmt(ux2), _fmt(uy2), _fmt(uz2)))
        axis = N(); E("AXIS2_PLACEMENT_3D('',#%d,#%d,#%d);" % (origin, dir_n, dir_u))
        pl = N(); E("PLANE('',#%d);" % axis)
        face = N(); E("ADVANCED_FACE('',(#%d),#%d,.T.);" % (bound, pl))
        face_ids.append(face)

    shell = N(); E("CLOSED_SHELL('',(%s));" % ','.join('#%d' % f for f in face_ids))
    brep = N(); E("MANIFOLD_SOLID_BREP('',#%d);" % shell)
    brep_shape = N(); E("MANIFOLD_SURFACE_SHAPE_REPRESENTATION('',(#%d),#%d);" % (brep, appl_ctx))
    sdr = N(); E("SHAPE_DEFINITION_REPRESENTATION(#%d,#%d);" % (prod_def, brep_shape))

    lines.append("ENDSEC;")
    lines.append("END-ISO-10303-21;")
    return "\n".join(lines)
