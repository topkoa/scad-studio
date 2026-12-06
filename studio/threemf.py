"""Write and read 3MF files: meshes in place, grouped into objects, each mesh with a named, coloured material.

Only the core 3MF specification is used (objects, components, base materials, build items), so the files are
not tied to any slicer. What a slicer does with the materials varies: all show the parts in place and grouped,
most show the colours, and some need each part given its filament by hand, as with the STL files.

    write(path, title, materials, pieces)
        materials   {key: {"name": "Blue PLA", "color": "#6ea8d8"}}, in the order they should be numbered
        pieces      [{"name": "Lid", "parts": [{"name": "lid", "material": key or None, "mesh": trimesh}]}]
    read(path) -> {"title", "materials": [{"name", "color"}], "pieces": [{"name", "parts": [{"name", "material",
                   "vertices": n, "triangles": n, "bounds": [[x, y, z], [x, y, z]]}]}]}
"""
import re
import zipfile
from xml.etree import ElementTree
from xml.sax.saxutils import quoteattr

CORE = "http://schemas.microsoft.com/3dmanufacturing/core/2015/02"
TYPES = ('<?xml version="1.0" encoding="UTF-8"?>\n<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
         '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
         '<Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/></Types>\n')
RELS = ('<?xml version="1.0" encoding="UTF-8"?>\n<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Target="/3D/3dmodel.model" Id="rel0" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/>'
        '</Relationships>\n')


def _color(c):
    c = (c or "#b8bcc4").strip()
    if re.fullmatch(r"#[0-9a-fA-F]{3}", c):
        c = "#" + "".join(ch * 2 for ch in c[1:])
    if not re.fullmatch(r"#[0-9a-fA-F]{6}([0-9a-fA-F]{2})?", c):
        c = "#b8bcc4"
    return (c + "FF" if len(c) == 7 else c).upper()


def _num(v):
    s = f"{v:.4f}".rstrip("0").rstrip(".")
    return "0" if s in ("-0", "") else s


def _mesh_xml(mesh):
    m = mesh.copy()
    m.merge_vertices()                                       # 3MF wants shared vertices, an STL has three per triangle
    out = ["<mesh><vertices>"]
    out += [f'<vertex x="{_num(x)}" y="{_num(y)}" z="{_num(z)}"/>' for x, y, z in m.vertices.tolist()]
    out.append("</vertices><triangles>")
    out += [f'<triangle v1="{a}" v2="{b}" v3="{c}"/>' for a, b, c in m.faces.tolist() if a != b and b != c and a != c]
    out.append("</triangles></mesh>")
    return "".join(out)


def write(path, title, materials, pieces):
    keys = list(materials)
    x = ['<?xml version="1.0" encoding="UTF-8"?>\n',
         f'<model unit="millimeter" xml:lang="en-US" xmlns="{CORE}">\n',
         f' <metadata name="Title">{ElementTree.tostring(_text(title), encoding="unicode")[3:-4]}</metadata>\n',
         ' <metadata name="Application">scad-studio</metadata>\n <resources>\n']
    if keys:
        x.append('  <basematerials id="1">\n')
        x += [f'   <base name={quoteattr(str(materials[k].get("name") or k))} displaycolor="{_color(materials[k].get("color"))}"/>\n' for k in keys]
        x.append("  </basematerials>\n")
    next_id, items = 2, []
    for piece in pieces:
        ids = []
        for part in piece["parts"]:
            mat = f' pid="1" pindex="{keys.index(part["material"])}"' if part.get("material") in materials else ""
            x.append(f'  <object id="{next_id}" type="model" name={quoteattr(str(part["name"]))}{mat}>{_mesh_xml(part["mesh"])}</object>\n')
            ids.append(next_id)
            next_id += 1
        if len(ids) == 1:
            items.append(ids[0])
            continue
        x.append(f'  <object id="{next_id}" type="model" name={quoteattr(str(piece["name"]))}><components>'
                 + "".join(f'<component objectid="{i}"/>' for i in ids) + "</components></object>\n")
        items.append(next_id)
        next_id += 1
    x.append(" </resources>\n <build>\n" + "".join(f'  <item objectid="{i}"/>\n' for i in items) + " </build>\n</model>\n")
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", TYPES)
        z.writestr("_rels/.rels", RELS)
        z.writestr("3D/3dmodel.model", "".join(x))
    return path


def _text(s):
    e = ElementTree.Element("t")
    e.text = str(s)
    return e


def read(path):
    """What a 3MF file written by write() holds (enough to check one, not a general 3MF reader)."""
    ns = {"m": CORE}
    with zipfile.ZipFile(path) as z:
        names = set(z.namelist())
        if not {"[Content_Types].xml", "_rels/.rels", "3D/3dmodel.model"} <= names:
            raise ValueError(f"{path}: not a 3MF package")
        root = ElementTree.fromstring(z.read("3D/3dmodel.model"))
    if root.tag != f"{{{CORE}}}model" or root.get("unit") != "millimeter":
        raise ValueError(f"{path}: unexpected model element")
    title = next((e.text for e in root.findall("m:metadata", ns) if e.get("name") == "Title"), None)
    materials = [{"name": b.get("name"), "color": b.get("displaycolor")} for b in root.findall("m:resources/m:basematerials/m:base", ns)]
    objects = {o.get("id"): o for o in root.findall("m:resources/m:object", ns)}

    def part(o):
        vs = [(float(v.get("x")), float(v.get("y")), float(v.get("z"))) for v in o.findall("m:mesh/m:vertices/m:vertex", ns)]
        tris = o.findall("m:mesh/m:triangles/m:triangle", ns)
        for t in tris:
            if not all(0 <= int(t.get(k)) < len(vs) for k in ("v1", "v2", "v3")):
                raise ValueError(f"{path}: triangle points past the vertex list")
        lo = [min(v[i] for v in vs) for i in range(3)]
        hi = [max(v[i] for v in vs) for i in range(3)]
        mat = materials[int(o.get("pindex"))]["name"] if o.get("pid") else None
        return {"name": o.get("name"), "material": mat, "vertices": len(vs), "triangles": len(tris), "bounds": [lo, hi]}

    pieces = []
    for item in root.findall("m:build/m:item", ns):
        o = objects[item.get("objectid")]
        comps = o.findall("m:components/m:component", ns)
        pieces.append({"name": o.get("name"), "parts": [part(objects[c.get("objectid")]) for c in comps] if comps else [part(o)]})
    return {"title": title, "materials": materials, "pieces": pieces}
