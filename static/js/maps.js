(() => {
    const icon = provider => L.divIcon({
        className: 'ks-pin' + (provider ? ' provider' : ''), iconSize: [22, 22]
    });
    function mapFor(root, center) {
        const canvas = root.querySelector('.ks-map');
        const error = root.querySelector('[data-map-error]');
        if (!window.L || !navigator.onLine) {
            error.textContent = 'Map unavailable. You can still use the form.';
            canvas.hidden = true;
            return null;
        }
        const map = L.map(canvas, {scrollWheelZoom: false}).setView(center || [27.708, 85.324], center ? 15 : 12);
        L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
            maxZoom: 19,
            // Identify the site to OpenStreetMap without sharing the booking URL.
            referrerPolicy: 'strict-origin-when-cross-origin',
            attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap contributors</a>'
        }).on('tileerror', () => {
            error.textContent = 'OpenStreetMap could not load part of the map. Check your connection and browser privacy settings, then reload the page.';
        }).addTo(map);
        return map;
    }

    // Booking pins are only present on authorized pages. Load tiles on demand.
    document.querySelectorAll('.ks-route').forEach(root => {
        let map;
        root.addEventListener('toggle', () => {
            if (!root.open) return;
            const pin = JSON.parse(root.dataset.pin);
            if (!map) {
                map = mapFor(root, pin);
                if (map) L.marker(pin, {icon: icon(false), title: 'Service location'}).addTo(map);
            }
            if (map) map.invalidateSize();
        });
    });

    const root = document.querySelector('[data-picker]');
    if (!root) return;
    const find = selector => root.querySelector(selector);
    const read = id => JSON.parse(document.getElementById(id).textContent);
    const mode = root.dataset.picker;
    const origin = read('search-origin') || null;
    const providers = read('service-markers') || [];
    const base = read('service-base') || null;
    const initial = mode === 'provider' ? base : mode === 'browse' ? origin : null;
    const map = mapFor(root, initial || origin || providers[0]?.point);
    const status = find('[data-status]');
    const apply = find('[data-apply]');
    let marker, draft;
    function select(pin, source = 'manual', accuracy = null, changed = true) {
        const [latitude, longitude] = pin;
        draft = {latitude, longitude, source, accuracy};
        if (map && !marker) {
            marker = L.marker(pin, {icon: icon(false), draggable: true, title: 'Selected location'}).addTo(map);
            marker.on('dragend', () => {
                const p = marker.getLatLng().wrap();
                select([p.lat, p.lng]);
            });
        }
        if (marker) marker.setLatLng(pin);
        if (apply) apply.disabled = !changed;
        else for (const [name, value] of Object.entries(draft)) {
            find('[name="' + name + '"]').value = value ?? '';
        }
        if (changed) {
            if (mode === 'provider') find('[name=pin_unchanged]').value = '0';
            status.textContent = (accuracy ? 'GPS accuracy ±' + Math.round(accuracy) + ' m. ' : 'Pin selected. ') +
                (apply ? 'Press Use selected pin to update distances.' : mode === 'provider' ? 'Save to confirm.' : 'Enable sharing below to include this pin.');
        }
    }
    if (initial) select(initial, root.dataset.source || 'manual', null, false);
    if (map) {
        map.on('click', e => {
            const p = e.latlng.wrap();
            select([p.lat, p.lng]);
        });
        const points = initial ? [initial] : [];
        for (const provider of providers) {
            points.push(provider.point);
            const popup = document.createElement('div');
            popup.textContent = provider.name + (provider.area ? ' · ' + provider.area : '') + (provider.distance == null ? '' : ' · ≈ ' + provider.distance + ' km away');
            const link = document.createElement('a');
            link.href = provider.url;
            link.textContent = 'View profile';
            popup.append(link);
            const pin = L.marker(provider.point, {icon: icon(true), title: provider.name, alt: provider.name})
                .bindPopup(popup).addTo(map);
            const focus = document.querySelector('[data-focus="' + provider.id + '"]');
            if (focus) {
                focus.hidden = false;
                focus.onclick = () => {
                    map.getContainer().scrollIntoView({block:'center'});
                    map.setView(provider.point, 16);
                    pin.openPopup();
                };
            }
        }
        if (points.length > 1) map.fitBounds(points, {padding:[36,36], maxZoom:16});
    }

    async function save(clear = false) {
        if (!clear && !draft) return;
        status.textContent = 'Updating location…';
        try {
            const response = await fetch(root.dataset.save, {
                method:'POST',
                headers:{'Content-Type':'application/json', 'X-CSRFToken':find('[name=csrfmiddlewaretoken]').value},
                body: JSON.stringify(clear ? {clear:true} : {...draft, remember:find('[data-remember]').checked})
            });
            const result = await response.json();
            if (!response.ok || !result.success) throw new Error();
            window.location.reload();
        } catch {
            status.textContent = 'Could not update your location. Refresh and try again.';
        }
    }
    if (apply) apply.onclick = () => save();
    if (find('[data-clear]')) find('[data-clear]').onclick = () => save(true);
    if (find('[data-reuse]')) find('[data-reuse]').onclick = () => {
        select(origin);
        if (map) map.setView(origin, 16);
    };
    const gps = find('[data-gps]');
    gps.onclick = () => {
        if (!navigator.geolocation || !window.isSecureContext) {
            status.textContent = 'GPS requires a supported browser on HTTPS or localhost. Choose a pin on the map.';
            return;
        }
        gps.disabled = true;
        status.textContent = 'Finding your position…';
        navigator.geolocation.getCurrentPosition(({coords}) => {
            gps.disabled = false;
            const pin = [coords.latitude, coords.longitude];
            select(pin, 'gps', coords.accuracy);
            if (map) map.setView(pin, 16);
            if (apply) save();
        }, error => {
            gps.disabled = false;
            status.textContent = (error.code === 1 ? 'Location permission denied.' :
                error.code === 3 ? 'Location request timed out.' : 'Position unavailable.') +
                ' Choose a pin on the map or retry.';
        }, {enableHighAccuracy:true, timeout:15000, maximumAge:0});
    };
    if (mode === 'booking') {
        const consent = find('[name=share_booking_location]');
        root.closest('form').addEventListener('submit', event => {
            if (consent.checked && !draft) {
                event.preventDefault();
                status.textContent = 'Choose a pin first or uncheck location sharing.';
                consent.focus();
            }
        });
    }
})();
