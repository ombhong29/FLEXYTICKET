
document.addEventListener("DOMContentLoaded", function () {

    const mapElement = document.getElementById("geofence-map");
    const geoJsonInput = document.getElementById("id_boundary_geojson");

    if (!mapElement || !geoJsonInput || typeof L === "undefined") {
        return;
    }

    // Initialize map
    const map = L.map("geofence-map").setView([21.1458, 79.0882], 12);

    // OpenStreetMap tiles
    L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
        attribution: '&copy; OpenStreetMap contributors',
        maxZoom: 19
    }).addTo(map);

    // Layer containing city polygons
    const drawnItems = new L.FeatureGroup();
    map.addLayer(drawnItems);

    // Load existing GeoJSON
    if (geoJsonInput.value.trim()) {
        try {
            const existingData = JSON.parse(geoJsonInput.value);

            const existingLayer = L.geoJSON(existingData, {
                style: {
                    color: "#ff4d67",
                    weight: 3,
                    fillColor: "#ff4d67",
                    fillOpacity: 0.2
                }
            });

            existingLayer.eachLayer(function (layer) {
                drawnItems.addLayer(layer);
            });

            if (drawnItems.getLayers().length) {
                map.fitBounds(drawnItems.getBounds(), {
                    padding: [25, 25]
                });
            }

        } catch (error) {
            console.error("Invalid existing GeoJSON:", error);
            alert("Existing boundary GeoJSON is invalid.");
        }
    }

    // Drawing and editing controls
    const drawControl = new L.Control.Draw({

        draw: {
            polygon: {
                allowIntersection: false,
                showArea: true,
                shapeOptions: {
                    color: "#ff4d67",
                    fillColor: "#ff4d67",
                    fillOpacity: 0.2
                }
            },

            rectangle: false,
            circle: false,
            circlemarker: false,
            marker: false,
            polyline: false
        },

        edit: {
            featureGroup: drawnItems,
            remove: true
        }
    });

    map.addControl(drawControl);

    // Add newly drawn polygon
    map.on(L.Draw.Event.CREATED, function (event) {
        drawnItems.clearLayers();
        drawnItems.addLayer(event.layer);
        updateGeoJSON();
    });

    // Save edited polygon
    map.on(L.Draw.Event.EDITED, function () {
        updateGeoJSON();
    });

    // Save deleted polygon
    map.on(L.Draw.Event.DELETED, function () {
        updateGeoJSON();
    });

    // Convert polygon layer to GeoJSON
    function updateGeoJSON() {

        const geoJSON = drawnItems.toGeoJSON();

        if (geoJSON.features.length === 0) {
            geoJsonInput.value = "";
            return;
        }

        // Save one Polygon or MultiPolygon directly
        if (geoJSON.features.length === 1) {
            geoJsonInput.value = JSON.stringify(
                geoJSON.features[0].geometry
            );
        } else {
            const polygons = geoJSON.features
                .map(feature => feature.geometry)
                .filter(geometry => geometry.type === "Polygon");

            geoJsonInput.value = JSON.stringify({
                type: "MultiPolygon",
                coordinates: polygons.flatMap(
                    geometry => [geometry.coordinates]
                )
            });
        }
    }

    // Refresh map dimensions after admin layout loads
    setTimeout(function () {
        map.invalidateSize();
    }, 300);

});
