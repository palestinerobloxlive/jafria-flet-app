import flet as ft, requests, json, hashlib
from datetime import datetime, timedelta

CITIES = {
    "🇵🇰 Nationwide": [("Rawalpindi","Pakistan"),("Islamabad","Pakistan"),("Karachi","Pakistan"),("Lahore","Pakistan"),("Peshawar","Pakistan"),("Quetta","Pakistan"),("Multan","Pakistan"),("Skardu","Pakistan")],
    "🌾 Rural Towns": [("Bhakkar","Pakistan"),("Darya Khan","Pakistan"),("Behal","Pakistan"),("Mankera","Pakistan"),("Kalur Kot","Pakistan"),("Layyah","Pakistan"),("Mianwali","Pakistan"),("Chakwal","Pakistan")],
    "🌍 Worldwide": [("Najaf","Iraq"),("Karbala","Iraq"),("Qom","Iran"),("Mashhad","Iran"),("London","United Kingdom"),("Tokyo","Japan"),("New York","United States"),("Dubai","United Arab Emirates")],
}

# 1. Helper: scramble passwords with SHA-256 so plain text is never saved
def hash_pw(password):
    return hashlib.sha256(password.encode()).hexdigest()

def main(page: ft.Page):
    page.title = "Fiqh-e-Jafria Namaz Timings"
    page.theme_mode = ft.ThemeMode.DARK
    page.scroll = ft.ScrollMode.AUTO

    # 2. Helpers: read/write JSON data to local storage (works offline on EXE & APK)
    def load_db(key, default):
        raw = page.client_storage.get(key)
        return json.loads(raw) if raw else default

    def save_db(key, value):
        page.client_storage.set(key, json.dumps(value))

    # 3. Fetch & cache 30 days of Fiqh-e-Jafria timings (method=0 is Qum / Jafria)
    def get_30d_timings(city, country, force=False):
        cache = load_db("timings_cache", {})
        loc_key = f"{city.lower()}|{country.lower()}"
        loc_data = cache.get(loc_key, {})
        today = datetime.now().date()

        days_ahead = sum(1 for i in range(30) if (today + timedelta(days=i)).strftime("%Y-%m-%d") in loc_data)
        if not force and days_ahead >= 15:
            return loc_data, True, days_ahead

        online = False
        months = sorted({(today.year, today.month), ((today + timedelta(days=30)).year, (today + timedelta(days=30)).month)})
        for y, m in months:
            try:
                api_url = "https://api.aladhan.com" + f"/v1/calendarByCity/{y}/{m}"
                res = requests.get(api_url, params={"city": city, "country": country, "method": 0}, timeout=10).json()
                if res.get("code") == 200:
                    for d in res["data"]:
                        iso = datetime.strptime(d["date"]["gregorian"]["date"], "%d-%m-%Y").strftime("%Y-%m-%d")
                        t, h = d["timings"], d["date"]["hijri"]
                        loc_data[iso] = {
                            "t": {k: t[k].split()[0] for k in ["Imsak","Fajr","Sunrise","Dhuhr","Sunset","Maghrib","Midnight"]},
                            "h": f"{h['day']} {h['month']['en']} {h['year']} AH"
                        }
                    online = True
            except Exception:
                pass

        if online:
            cache[loc_key] = loc_data
            save_db("timings_cache", cache)
        total_cached = sum(1 for i in range(30) if (today + timedelta(days=i)).strftime("%Y-%m-%d") in loc_data)
        return loc_data, online, total_cached

    # 4. Screen A: Login & Create Account
    def show_login_screen():
        page.clean()
        reg_dd = ft.Dropdown(label="Region", value="🇵🇰 Nationwide", options=[ft.dropdown.Option(k) for k in CITIES])
        city_dd = ft.Dropdown(label="City", value="Rawalpindi, Pakistan")

        def update_cities(e=None):
            city_dd.options = [ft.dropdown.Option(f"{c}, {cn}") for c, cn in CITIES[reg_dd.value]]
            city_dd.value = city_dd.options[0].key
            page.update()

        reg_dd.on_change = update_cities
        update_cities()

        error_text = ft.Text(color=ft.Colors.RED_400)

        def finish_login(email, name):
            city, country = [x.strip() for x in city_dd.value.split(",")]
            save_db("session", {"email": email, "name": name, "city": city, "country": country})
            show_timings_screen(email, name, city, country)

        # Google Sign-In fields
        g_name = ft.TextField(label="Google Full Name")
        g_email = ft.TextField(label="Gmail Address")
        g_box = ft.Container(visible=False, padding=10, border=ft.border.all(1, ft.Colors.BLUE_400), border_radius=8, content=ft.Column([
            g_name, g_email,
            ft.ElevatedButton("Sign In with Google", on_click=lambda e: finish_login(g_email.value.strip().lower(), g_name.value.strip()) if g_name.value.strip() and "@" in g_email.value else setattr(error_text, "value", "Enter name and Gmail.") or page.update())
        ]))

        # Password Login & Create Account fields
        l_email, l_pass = ft.TextField(label="Email"), ft.TextField(label="Password", password=True)
        s_name, s_email, s_pass = ft.TextField(label="Full Name"), ft.TextField(label="Email"), ft.TextField(label="Password (4+ chars)", password=True)

        def handle_login(e):
            users = load_db("users", {})
            em = l_email.value.strip().lower()
            if em in users and users[em]["pw"] == hash_pw(l_pass.value):
                finish_login(em, users[em]["name"])
            else:
                error_text.value = "Wrong email or password."
                page.update()

        def handle_signup(e):
            users = load_db("users", {})
            em = s_email.value.strip().lower()
            if s_name.value.strip() and "@" in em and len(s_pass.value) >= 4 and em not in users:
                users[em] = {"name": s_name.value.strip(), "pw": hash_pw(s_pass.value)}
                save_db("users", users)
                finish_login(em, s_name.value.strip())
            else:
                error_text.value = "Fill all fields (4+ char password) with a new email."
                page.update()

        page.add(
            ft.Text("🕌 Fiqh-e-Jafria Namaz Timings", size=24, weight=ft.FontWeight.BOLD),
            ft.Container(padding=10, border=ft.border.all(1, ft.Colors.OUTLINE), border_radius=8, content=ft.Column([reg_dd, city_dd])),
            ft.ElevatedButton("🔵 Continue with Google", on_click=lambda e: setattr(g_box, "visible", not g_box.visible) or page.update(), width=500),
            g_box, error_text,
            ft.Tabs(selected_index=0, height=260, tabs=[
                ft.Tab(text="🔑 Login", content=ft.Column([l_email, l_pass, ft.ElevatedButton("Log In", on_click=handle_login)], spacing=8)),
                ft.Tab(text="✨ Create Account", content=ft.Column([s_name, s_email, s_pass, ft.ElevatedButton("Create Account", on_click=handle_signup)], spacing=8)),
            ])
        )

    # 5. Screen B: Logged-in Namaz Timings Dashboard
    def show_timings_screen(email, name, city, country, force=False):
        page.clean()
        today_str = datetime.now().strftime("%Y-%m-%d")
        loc_data, online, cached_days = get_30d_timings(city, country, force)
        entry = loc_data.get(today_str)

        def logout(e):
            page.client_storage.remove("session")
            show_login_screen()

        page.add(
            ft.Row([ft.Text(f"👋 Hello, {name.split()[0]}!", size=26, weight=ft.FontWeight.BOLD), ft.OutlinedButton("Log Out", on_click=logout)], alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
            ft.Text(f"📅 {entry['h'] if entry else 'Jafria Timings'} • {city}, {country}"),
            ft.Row([
                ft.Text(f"{'🟢 Online' if online else '🟠 Offline Mode'} • 📥 {cached_days} days saved"),
                ft.ElevatedButton("🔄 Refresh 30d", on_click=lambda e: show_timings_screen(email, name, city, country, True))
            ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
            ft.Divider()
        )

        if entry:
            t = entry["t"]
            labels = [("Imsaak","Imsak"),("Fajr","Fajr"),("Sunrise","Sunrise"),("Dhuhr / Asr","Dhuhr"),("Sunset","Sunset"),("Maghrib / Isha","Maghrib"),("Midnight","Midnight")]
            cards = [
                ft.Container(padding=12, bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST, border_radius=10, width=130, content=ft.Column([
                    ft.Text(lbl, size=12, color=ft.Colors.OUTLINE),
                    ft.Text(t[key], size=18, weight=ft.FontWeight.BOLD)
                ])) for lbl, key in labels
            ]
            page.add(ft.Text("🕰️ Today's Fiqh-e-Jafria Timings", size=16, weight=ft.FontWeight.BOLD), ft.Row(cards, wrap=True))
        else:
            page.add(ft.Text("⚠️ Connect to the internet once while logged in to download 30 days of timings.", color=ft.Colors.AMBER_400))

    # Auto-login if session exists
    saved_session = load_db("session", None)
    if saved_session:
        show_timings_screen(saved_session["email"], saved_session["name"], saved_session["city"], saved_session["country"])
    else:
        show_login_screen()

ft.app(target=main)
