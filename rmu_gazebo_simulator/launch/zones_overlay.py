"""Render rmul_2027_zones ROI polygons as a static Gazebo model.

The zone catalogue (``rmul_2027_zones/config/zones.yaml``) stays the single
source of truth; this helper is called by ``bringup_sim.launch.py`` before
Gazebo starts, so the world always reflects the checked-in zones.

Each non-field zone becomes one flat ``polyline`` visual placed at its
``render_z``. The model is written to a cache directory and exposed through
``GZ_SIM_RESOURCE_PATH`` as ``model://rmul_2027_zones``.
"""

import os
import xml.etree.ElementTree as ET

import yaml

_COLORS = {
    "supply": (0.20, 0.55, 0.95),
    "workbench": (0.95, 0.55, 0.15),
    "highland": (0.95, 0.85, 0.20),
    "highland_control": (0.90, 0.25, 0.85),
    "center_control": (0.20, 0.80, 0.35),
    "tunnel": (0.20, 0.85, 0.85),
    "tunnel_roof": (0.65, 0.65, 0.65),
}
_RED = (0.90, 0.15, 0.15)
_BLUE = (0.15, 0.30, 0.95)


def _color(zone):
    side = zone.get("side")
    zone_type = zone.get("type")
    if zone_type in ("supply", "tunnel", "tunnel_roof"):
        return _RED if side == "red" else _BLUE
    return _COLORS.get(zone_type, (0.8, 0.8, 0.8))


def _num(value):
    return f"{float(value):.6g}"


def write_zones_model(zones_file, output_dir):
    """Write ``<output_dir>/rmul_2027_zones/{model.sdf,model.config}``."""
    with open(zones_file, encoding="utf-8") as stream:
        document = yaml.safe_load(stream)
    zones = document.get("zones") or []

    model = ET.Element("sdf", {"version": "1.9"})
    model_el = ET.SubElement(model, "model", {"name": "rmul_2027_zones"})
    ET.SubElement(model_el, "static").text = "true"
    link = ET.SubElement(model_el, "link", {"name": "zones"})

    for zone in zones:
        if zone.get("type") == "field":
            continue
        points = zone.get("polygon") or []
        if len(points) < 3:
            continue
        visual = ET.SubElement(
            link, "visual", {"name": f"zone_{zone['id']}"}
        )
        z = zone.get("render_z", zone.get("surface_z", 0.0)) or 0.0
        ET.SubElement(visual, "pose").text = f"0 0 {_num(z)} 0 0 0"
        ET.SubElement(visual, "cast_shadows").text = "false"
        ET.SubElement(visual, "transparency").text = "0.55"
        geometry = ET.SubElement(visual, "geometry")
        polyline = ET.SubElement(geometry, "polyline")
        ET.SubElement(polyline, "height").text = "0.002"
        for x, y in points:
            ET.SubElement(polyline, "point").text = f"{_num(x)} {_num(y)}"
        color = _color(zone)
        material = ET.SubElement(visual, "material")
        for tag in ("ambient", "diffuse", "emissive"):
            ET.SubElement(material, tag).text = (
                f"{color[0]:.3f} {color[1]:.3f} {color[2]:.3f} 1"
            )
        ET.SubElement(material, "specular").text = "0 0 0 1"

    model_dir = os.path.join(output_dir, "rmul_2027_zones")
    os.makedirs(model_dir, exist_ok=True)
    ET.indent(model, space="  ")
    ET.ElementTree(model).write(
        os.path.join(model_dir, "model.sdf"),
        encoding="utf-8",
        xml_declaration=True,
    )

    config = ET.Element("model")
    ET.SubElement(config, "name").text = "RMUL 2027 ROI zones"
    ET.SubElement(config, "version").text = "1.0"
    ET.SubElement(config, "sdf", {"version": "1.9"}).text = "model.sdf"
    ET.SubElement(config, "description").text = (
        "Generated from rmul_2027_zones/config/zones.yaml; do not edit."
    )
    ET.indent(config, space="  ")
    ET.ElementTree(config).write(
        os.path.join(model_dir, "model.config"),
        encoding="utf-8",
        xml_declaration=True,
    )
    return model_dir


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("zones_file")
    parser.add_argument("output_dir")
    args = parser.parse_args()
    print(write_zones_model(args.zones_file, args.output_dir))
