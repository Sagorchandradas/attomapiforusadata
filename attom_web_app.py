from flask import Flask, request, render_template_string
import requests
import math

app = Flask(__name__)

ATTOM_API_KEY = "61b6366271262bc324347107670304b9"

def haversine(lat1, lon1, lat2, lon2):
    R = 3958.8  # miles
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = math.sin(dphi/2)**2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda/2)**2
    return 2 * R * math.atan2(math.sqrt(a), math.sqrt(1 - a))

@app.route("/", methods=["GET", "POST"])
def index():
    ip_info = None
    properties = []
    error = None
    json_data = None
    user_ip = None

    if request.method == "POST":
        user_ip = request.form.get("ip")
    else:
        user_ip = request.headers.get('X-Forwarded-For', request.remote_addr)

    if user_ip:
        try:
            ipinfo_url = f"https://ipinfo.io/{user_ip}/json"
            ip_data = requests.get(ipinfo_url, timeout=10).json()
            ip_info = ip_data

            if "loc" not in ip_data:
                error = "⚠️ Location not found for this IP."
            else:
                lat, lon = map(float, ip_data["loc"].split(","))
                attom_url = f"https://api.gateway.attomdata.com/propertyapi/v1.0.0/property/snapshot?latitude={lat}&longitude={lon}&radius=2"
                headers = {"apikey": ATTOM_API_KEY}
                res = requests.get(attom_url, headers=headers, timeout=15)

                if res.status_code == 200:
                    json_data = res.json()
                    props = json_data.get("property", [])

                    for p in props:
                        addr = p.get("address", {})
                        loc_lat = p.get("location", {}).get("latitude")
                        loc_lon = p.get("location", {}).get("longitude")
                        if loc_lat is None or loc_lon is None:
                            continue

                        try:
                            dist = round(haversine(lat, lon, float(loc_lat), float(loc_lon)), 2)
                        except:
                            dist = None

                        zip_code = addr.get("zip") or addr.get("postal") or "N/A"
                        city = addr.get("city") or addr.get("locality") or "N/A"
                        state = addr.get("state") or addr.get("countrySubd") or "N/A"

                        properties.append({
                            "street": addr.get("line1") or addr.get("oneLine") or "N/A",
                            "city": city,
                            "state": state,
                            "zip": zip_code,
                            "distance": dist,
                            "owner": p.get("owner") or None,
                            "latitude": float(loc_lat),
                            "longitude": float(loc_lon)
                        })
                else:
                    error = f"ATTOM Error {res.status_code}: {res.text}"

        except Exception as e:
            error = f"❌ Error: {e}"

    html = """
    <!doctype html>
    <html lang="en">
    <head>
        <meta charset="utf-8">
        <title>IP → Nearby Property Finder</title>
        <link href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.0/dist/css/bootstrap.min.css" rel="stylesheet">
        <link rel="stylesheet" href="https://unpkg.com/leaflet/dist/leaflet.css" />
        <script src="https://unpkg.com/leaflet/dist/leaflet.js"></script>
        <script src="https://unpkg.com/leaflet.markercluster/dist/leaflet.markercluster.js"></script>
        <link rel="stylesheet" href="https://unpkg.com/leaflet.markercluster/dist/MarkerCluster.css" />
        <link rel="stylesheet" href="https://unpkg.com/leaflet.markercluster/dist/MarkerCluster.Default.css" />
        <style>
            body { background: #f7f9fc; }
            .container { margin-top: 40px; }
            .map-container { height: 500px; border-radius: 10px; margin-top: 20px; }
            .table thead { background-color: #007bff; color: white; }
            pre.json-view { background: #212121; color: #f7f7f7; padding: 10px; border-radius: 5px; overflow-x: auto; max-height: 400px; display: none; }
        </style>
    </head>
    <body>
    <div class="container">
        <h2 class="text-center text-primary mb-4">🏠 IP → Nearby Property Finder</h2>
        <form method="POST" class="d-flex justify-content-center mb-4">
            <input type="text" name="ip" class="form-control w-50 me-2" placeholder="Enter IP address" value="{{ ip_info.get('ip','') if ip_info else '' }}">
            <button class="btn btn-primary">Search</button>
        </form>

        {% if error %}
            <div class="alert alert-danger text-center">{{ error }}</div>
        {% endif %}

        {% if ip_info %}
            <div class="card p-3 mb-4">
                <h5>🌐 IP Info</h5>
                <ul class="mb-0">
                    <li><b>IP:</b> {{ ip_info.get('ip','-') }}</li>
                    <li><b>City:</b> {{ ip_info.get('city','-') }}</li>
                    <li><b>Region:</b> {{ ip_info.get('region','-') }}</li>
                    <li><b>Country:</b> {{ ip_info.get('country','-') }}</li>
                    <li><b>Location:</b> {{ ip_info.get('loc','-') }}</li>
                </ul>
            </div>
        {% endif %}

        {% if properties %}
            <div class="card p-3">
                <h5>📍 Nearby Properties (within 2 miles)</h5>
                <table class="table table-striped mt-3">
                    <thead>
                        <tr>
                            <th>#</th>
                            <th>Street</th>
                            <th>City</th>
                            <th>State</th>
                            <th>ZIP</th>
                            <th>Distance (mi)</th>
                            <th>Owner</th>
                        </tr>
                    </thead>
                    <tbody>
                        {% for p in properties %}
                        <tr>
                            <td>{{ loop.index }}</td>
                            <td>{{ p.street }}</td>
                            <td>{{ p.city }}</td>
                            <td>{{ p.state }}</td>
                            <td>{{ p.zip }}</td>
                            <td>{{ p.distance }}</td>
                            <td>{{ p.owner or 'null' }}</td>
                        </tr>
                        {% endfor %}
                    </tbody>
                </table>
            </div>

            <button class="btn btn-secondary mt-3" onclick="toggleJSON()">Show / Hide Raw JSON</button>

            <div class="card p-3 mt-3">
                <h5>📝 Raw JSON Data</h5>
                <pre id="jsonBlock" class="json-view">{{ json_data | tojson(indent=4) }}</pre>
            </div>

            <div id="map" class="map-container mt-3"></div>
        {% endif %}
    </div>

    {% if properties %}
    <script>
        function toggleJSON() {
            var jsonBlock = document.getElementById("jsonBlock");
            jsonBlock.style.display = (jsonBlock.style.display === "block") ? "none" : "block";
        }

        function initMap() {
            var map = L.map('map').setView([{{ properties[0].latitude }}, {{ properties[0].longitude }}], 12);
            L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
                attribution: '&copy; OpenStreetMap contributors'
            }).addTo(map);

            var markers = L.markerClusterGroup();

            {% for p in properties %}
                var marker = L.marker([{{ p.latitude }}, {{ p.longitude }}]).bindPopup(
                    "<b>Street:</b> {{ p.street }}<br>" +
                    "<b>City:</b> {{ p.city }}<br>" +
                    "<b>State:</b> {{ p.state }}<br>" +
                    "<b>ZIP:</b> {{ p.zip }}<br>" +
                    "<b>Distance:</b> {{ p.distance }} mi<br>" +
                    "<b>Owner:</b> {{ p.owner or 'null' }}"
                );
                markers.addLayer(marker);
            {% endfor %}

            map.addLayer(markers);
        }

        window.onload = initMap;
    </script>
    {% endif %}
    </body>
    </html>
    """

    return render_template_string(html, ip_info=ip_info, properties=properties, error=error, json_data=json_data)


if __name__ == "__main__":
    app.run(debug=True)
