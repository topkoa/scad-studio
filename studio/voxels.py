"""Turn closed meshes into a grid of small cubes. Shared by the circuit solver (studio.circuits) and the
free-space search (studio.space)."""


def voxelize(np, tris, origin, shape, h):
    """Which grid cubes have their centre inside the closed mesh `tris` (m, 3, 3): a ray up every column,
    inside between an odd and an even crossing."""
    nx, ny, nz = shape
    cx = origin[0] + (np.arange(nx) + 0.5) * h + h * 3.7e-4          # nudged off any edge that lies on a grid line
    cy = origin[1] + (np.arange(ny) + 0.5) * h + h * 5.3e-4
    toggles = np.zeros((nx * ny, nz + 1), np.int32)
    for t in tris:
        (x0, y0, z0), (x1, y1, z1), (x2, y2, z2) = t
        den = (y1 - y2) * (x0 - x2) + (x2 - x1) * (y0 - y2)
        if abs(den) < 1e-12:
            continue
        i0 = max(0, int(np.floor((min(x0, x1, x2) - origin[0]) / h - 0.5)))
        i1 = min(nx - 1, int(np.ceil((max(x0, x1, x2) - origin[0]) / h - 0.5)))
        j0 = max(0, int(np.floor((min(y0, y1, y2) - origin[1]) / h - 0.5)))
        j1 = min(ny - 1, int(np.ceil((max(y0, y1, y2) - origin[1]) / h - 0.5)))
        if i1 < i0 or j1 < j0:
            continue
        X, Y = np.meshgrid(cx[i0:i1 + 1], cy[j0:j1 + 1], indexing="ij")
        a = ((y1 - y2) * (X - x2) + (x2 - x1) * (Y - y2)) / den
        b = ((y2 - y0) * (X - x2) + (x0 - x2) * (Y - y2)) / den
        c = 1 - a - b
        ins = (a >= 0) & (b >= 0) & (c >= 0)
        if not ins.any():
            continue
        ii, jj = np.nonzero(ins)
        z = a[ins] * z0 + b[ins] * z1 + c[ins] * z2
        k = np.clip(np.ceil((z - origin[2]) / h - 0.5).astype(int), 0, nz)          # first cube centre above the crossing
        np.add.at(toggles, ((i0 + ii) * ny + (j0 + jj), k), 1)
    return (np.cumsum(toggles[:, :nz], axis=1) % 2 == 1).reshape(nx, ny, nz)
