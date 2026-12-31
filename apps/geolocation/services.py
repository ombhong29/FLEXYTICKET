import json


def is_point_inside_ring(longitude, latitude, ring):
    """
    Check whether a point is inside a GeoJSON linear ring.

    GeoJSON coordinates use [longitude, latitude].
    """
    inside = False

    if len(ring) < 4:
        return False

    j = len(ring) - 1

    for i in range(len(ring)):
        xi, yi = ring[i]
        xj, yj = ring[j]

        intersects = (
            (yi > latitude) != (yj > latitude)
            and longitude < (
                (xj - xi) * (latitude - yi)
                / (yj - yi)
                + xi
            )
        )

        if intersects:
            inside = not inside

        j = i

    return inside


def is_point_inside_polygon(longitude, latitude, polygon):
    """
    The first ring is the exterior boundary.
    Additional rings represent holes.
    """
    if not polygon:
        return False

    if not is_point_inside_ring(longitude, latitude, polygon[0]):
        return False

    for hole in polygon[1:]:
        if is_point_inside_ring(longitude, latitude, hole):
            return False

    return True


def is_point_inside_geojson(longitude, latitude, geojson):
    """
    Supports GeoJSON Polygon and MultiPolygon.
    """
    if isinstance(geojson, str):
        geojson = json.loads(geojson)

    geometry = geojson.get("geometry", geojson)

    geometry_type = geometry.get("type")
    coordinates = geometry.get("coordinates", [])

    if geometry_type == "Polygon":
        return is_point_inside_polygon(
            longitude, latitude, coordinates
        )

    if geometry_type == "MultiPolygon":
        return any(
            is_point_inside_polygon(longitude, latitude, polygon)
            for polygon in coordinates
        )

    return False