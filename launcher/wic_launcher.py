import os
import sys
import json
import shutil
import zipfile
import hashlib
import secrets
import datetime
import subprocess
import urllib.request
import webview

def get_game_root():
    if getattr(sys, "frozen", False):
        exe_dir = os.path.dirname(os.path.abspath(sys.executable))
        if os.path.exists(os.path.join(exe_dir, "rise.exe")):
            return exe_dir
    default_root = r"c:\Games\Rise of Nations"
    if os.path.exists(os.path.join(default_root, "rise.exe")):
        return default_root
    return os.path.dirname(os.path.abspath(__file__))

def get_ui_path():
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        base = sys._MEIPASS
    else:
        base = os.path.dirname(os.path.abspath(__file__))
    return os.path.join(base, "ui", "index.html")

GAME_ROOT   = get_game_root()
MOD_ROOT    = os.path.join(GAME_ROOT, "mods", "WIC Modern Times 1950-2020 EE")
UPDATES_P   = os.path.join(MOD_ROOT, "Data", "updates.json")
RISE_EXE    = os.path.join(GAME_ROOT, "rise.exe")
DATA_DIR    = os.path.join(GAME_ROOT, "launcher_data")
USERS_P     = os.path.join(DATA_DIR, "users.json")
UPD_CFG_P   = os.path.join(DATA_DIR, "updater_config.json")
PATCH_OUT   = os.path.join(GAME_ROOT, "WIC_Yamalar")
os.makedirs(DATA_DIR, exist_ok=True)

def now_str():
    return datetime.datetime.now().strftime("%d.%m.%Y • %H:%M:%S")

def hash_password(password, salt_hex=None):
    if not salt_hex:
        salt_hex = secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), bytes.fromhex(salt_hex), 120000)
    return salt_hex, dk.hex()

def verify_password(password, salt_hex, expected_hex):
    _, calc = hash_password(password, salt_hex)
    return secrets.compare_digest(calc, expected_hex)

def parse_ver(v):
    nums = []
    for part in str(v).lower().lstrip("v").replace("-", ".").split("."):
        try:
            nums.append(int("".join(ch for ch in part if ch.isdigit()) or "0"))
        except Exception:
            nums.append(0)
    return tuple(nums)

def load_users_db():
    if os.path.exists(USERS_P):
        try:
            with open(USERS_P, "r", encoding="utf-8") as f:
                db = json.load(f)
            if isinstance(db, dict) and "users" in db:
                return db
        except Exception:
            pass
    return {"users": {}, "last_username": ""}

def save_users_db(db):
    os.makedirs(DATA_DIR, exist_ok=True)
    with open(USERS_P, "w", encoding="utf-8") as f:
        json.dump(db, f, ensure_ascii=False, indent=2)

DEFAULT_MANIFEST_URL = "https://raw.githubusercontent.com/jackkerry27-a11y/WIC-Modern-Times-2026/main/manifest.json"

def load_updater_cfg():
    default = {"manifest_url": DEFAULT_MANIFEST_URL, "auto_check_on_start": True, "last_checked": ""}
    if os.path.exists(UPD_CFG_P):
        try:
            with open(UPD_CFG_P, "r", encoding="utf-8") as f:
                loaded = json.load(f)
                default.update(loaded)
        except Exception:
            pass
    if not (default.get("manifest_url") or "").strip():
        default["manifest_url"] = DEFAULT_MANIFEST_URL
    return default

def save_updater_cfg(cfg):
    os.makedirs(DATA_DIR, exist_ok=True)
    with open(UPD_CFG_P, "w", encoding="utf-8") as f:
        json.dump(cfg, f, ensure_ascii=False, indent=2)

class LauncherAPI:
    def __init__(self):
        self._win = None
        self._current_user = None
        self._remote_manifest = None

    def attach(self, win):
        self._win = win

    def _push_progress(self, pct, msg):
        if self._win:
            try:
                safe_msg = json.dumps(msg, ensure_ascii=False)
                self._win.evaluate_js(f"window.onUpdateProgress && window.onUpdateProgress({int(pct)}, {safe_msg});")
            except Exception:
                pass

    def get_auth_boot(self):
        db = load_users_db()
        # Persistent session: auto-login registered user unless they explicitly clicked Logout
        sess_user = db.get("active_session_user")
        if sess_user is None and db.get("last_username"):
            sess_user = db.get("last_username")
        auto_ok = False
        if sess_user and sess_user.lower() in db["users"]:
            u = db["users"][sess_user.lower()]
            u["last_login"] = now_str()
            db["active_session_user"] = u["username"]
            save_users_db(db)
            self._current_user = u["username"]
            auto_ok = True
        return {
            "has_users": len(db["users"]) > 0,
            "user_count": len(db["users"]),
            "last_username": db.get("last_username", ""),
            "auto_logged_in": auto_ok,
            "current_user": self._get_public_profile(db, self._current_user) if self._current_user else None,
        }

    def _get_public_profile(self, db, uname):
        if not uname:
            return None
        key = uname.lower()
        u = db["users"].get(key)
        if not u:
            return None
        return {
            "username": u["username"],
            "rank": u.get("rank", "KOMUTAN"),
            "created_at": u.get("created_at", ""),
            "last_login": u.get("last_login", ""),
            "last_game_launch": u.get("last_game_launch", ""),
            "launch_count": u.get("launch_count", 0),
            "active": (self._current_user and self._current_user.lower() == key),
        }

    def register_user(self, username, password, rank="KOMUTAN"):
        uname = (username or "").strip()
        pwd = password or ""
        if len(uname) < 3 or len(uname) > 20:
            return {"ok": False, "error": "Kullanıcı adı 3 ile 20 karakter arasında olmalı."}
        if len(pwd) < 4:
            return {"ok": False, "error": "Şifre en az 4 karakter olmalı."}
        db = load_users_db()
        key = uname.lower()
        if key in db["users"]:
            return {"ok": False, "error": "Bu kullanıcı adı zaten kayıtlı! Giriş yapabilirsin."}
        salt, h = hash_password(pwd)
        ts = now_str()
        db["users"][key] = {
            "username": uname,
            "rank": (rank or "KOMUTAN").strip().upper(),
            "salt": salt,
            "pw_hash": h,
            "created_at": ts,
            "last_login": ts,
            "last_game_launch": "",
            "launch_count": 0,
        }
        db["last_username"] = uname
        db["active_session_user"] = uname
        save_users_db(db)
        self._current_user = uname
        return {"ok": True, "profile": self._get_public_profile(db, uname)}

    def login_user(self, username, password):
        uname = (username or "").strip()
        pwd = password or ""
        db = load_users_db()
        key = uname.lower()
        u = db["users"].get(key)
        if not u or not verify_password(pwd, u["salt"], u["pw_hash"]):
            return {"ok": False, "error": "Kullanıcı adı veya şifre hatalı!"}
        u["last_login"] = now_str()
        db["last_username"] = u["username"]
        db["active_session_user"] = u["username"]
        save_users_db(db)
        self._current_user = u["username"]
        return {"ok": True, "profile": self._get_public_profile(db, u["username"])}

    def logout_user(self):
        self._current_user = None
        db = load_users_db()
        db["active_session_user"] = ""
        save_users_db(db)
        return {"ok": True}

    def get_state(self):
        db = load_users_db()
        cfg = load_updater_cfg()
        data = {
            "launcher_version": "2026.20",
            "updates": [],
            "rise_exe_ok": os.path.exists(RISE_EXE),
            "rise_exe_path": RISE_EXE,
            "inventory": [],
            "current_user": self._get_public_profile(db, self._current_user),
            "commanders": [
                self._get_public_profile(db, u["username"])
                for u in sorted(
                    db["users"].values(),
                    key=lambda x: (x["username"].lower() != (self._current_user or "").lower(), x.get("last_game_launch", "") == "", x.get("last_login", "")),
                )
            ],
            "updater_cfg": cfg,
            "remote_update": self._remote_manifest,
        }
        if os.path.exists(UPDATES_P):
            try:
                with open(UPDATES_P, "r", encoding="utf-8") as f:
                    loaded = json.load(f)
                data["launcher_version"] = loaded.get("launcher_version", data["launcher_version"])
                data["updates"] = loaded.get("updates", [])
            except Exception as e:
                data["updates"] = [{"version": "HATA", "date": "", "title": "updates.json okunamadı", "tags": ["UYARI"], "highlights": [str(e)]}]

        checks = [
            ("Oyun Motoru (rise.exe)",            RISE_EXE,                                                      "Ana çalıştırılabilir motor"),
            ("Ana Menü (Obsidyen & Altın)",       os.path.join(MOD_ROOT, r"art\topmenu_ui_nato.tga"),            "Konsept C 3 durumlu altın butonlar"),
            ("5 TSK Özel Kuvvet Slaytı",          os.path.join(MOD_ROOT, r"art\topmenu_slide_4.tga"),            "PÖH • JÖH • SAT • Bordo & Mavi Bereliler"),
            ("Skirmish Setup (Obsidyen & Altın)", os.path.join(MOD_ROOT, r"art\setupwin_tactical_ui.tga"),       "Lobi & oyun kurulum arayüzü"),
            ("Maç Başlangıç Ekranı (Konsept 2)",  os.path.join(MOD_ROOT, r"art\loading_bg_tactical.tga"),        "Sinematik alt konsol + Ankara radarı"),
            ("24 Özel Türkiye 2026 Binası",       os.path.join(MOD_ROOT, r"art\baykar_tr2026.tga"),              "Türkiye -EINDIAN- özel mimari seti"),
            ("12 Modern Patlama & Duman VFX",     os.path.join(MOD_ROOT, r"art\Explosion.tga"),                  "Patlama, MLRS dumanı, şok dalgası & izli mermi"),
            ("Explosion00 Sheet (Unity Labs)",    os.path.join(MOD_ROOT, r"art\explosion00_sheet.tga"),          "Unity Labs CC0 patlama flipbook, 512x512, 16 kare"),
            ("Explosion01 Sheet (Unity Labs)",    os.path.join(MOD_ROOT, r"art\explosion01_sheet.tga"),          "Unity Labs CC0 büyük patlama flipbook"),
            ("Explosion02 Sheet (Unity Labs)",    os.path.join(MOD_ROOT, r"art\explosion02_sheet.tga"),          "Unity Labs CC0 orta patlama flipbook"),
            ("FireBall01 Sheet (Unity Labs)",     os.path.join(MOD_ROOT, r"art\fireball01_sheet.tga"),           "Unity Labs CC0 namlu alevi / ateş efekti"),
            ("FireBall02 Sheet (Unity Labs)",     os.path.join(MOD_ROOT, r"art\fireball02_sheet.tga"),           "Unity Labs CC0 büyük ateş topu flipbook"),
            ("WispySmoke01 Sheet (Unity Labs)",   os.path.join(MOD_ROOT, r"art\wispysmoke01_sheet.tga"),         "Unity Labs CC0 füze duman izi flipbook"),
            ("Flame02 Sheet (Unity Labs)",        os.path.join(MOD_ROOT, r"art\flame02_sheet.tga"),              "Unity Labs CC0 yanma döngüsü flipbook"),
            ("Flame03 Sheet (Unity Labs)",        os.path.join(MOD_ROOT, r"art\flame03_sheet.tga"),              "Unity Labs CC0 küçük alev flipbook"),
            ("Spark Sheet (Kenney CC0)",         os.path.join(MOD_ROOT, r"art\wic_spark_sheet.tga"),          "CC0 kıvılcım / zırh çarpması flipbook"),
            ("Dense Smoke Sheet (Kenney CC0)",   os.path.join(MOD_ROOT, r"art\wic_smoke_dense_sheet.tga"),    "CC0 yoğun duman flipbook"),
            ("Muzzle Sheet (Kenney CC0)",        os.path.join(MOD_ROOT, r"art\wic_muzzle_new_sheet.tga"),     "CC0 namlu alevi flipbook"),
            ("EMP Sheet (Kenney CC0)",           os.path.join(MOD_ROOT, r"art\wic_emp_sheet.tga"),            "CC0 elektrik / EMP flipbook"),
            ("Shockwave Sheet (Kenney CC0)",     os.path.join(MOD_ROOT, r"art\wic_shockwave_sheet.tga"),      "CC0 şok halkası flipbook"),
            ("Splash Sheet (Kenney CC0)",        os.path.join(MOD_ROOT, r"art\wic_splash_sheet.tga"),         "CC0 su sıçraması flipbook"),
            ("Global Chain Sheet (2026.18)",     os.path.join(MOD_ROOT, r"art\wic_global_chain_sheet.tga"),   "16 kare global patlama zinciri"),
            ("Shockwave Ring Sheet (2026.18)",   os.path.join(MOD_ROOT, r"art\wic_shockwave_ring_sheet.tga"), "16 kare genişleyen şok halkası"),
            ("Napalm Strike Sheet (2026.19)",    os.path.join(MOD_ROOT, r"art\wic_napalm_strike_sheet.tga"),   "CC0 tabanlı napalm / bina yangını atlas"),
            ("Fuel Drum Blast Sheet (2026.19)",  os.path.join(MOD_ROOT, r"art\wic_fuel_drum_blast_sheet.tga"), "CC0 tabanlı varil patlaması atlas"),
            ("Collapse Heavy SFX (2026.19)",     os.path.join(MOD_ROOT, r"sounds\wic_collapse_heavy.wav"),     "Ağır yıkım / bina çökmesi sesi"),
            ("ABD Binaları USA-Only (2026.20)",    os.path.join(MOD_ROOT, r"art\abd2026x\LIBRARY.tga"),              "ABD özel binaları sadece USA/COLONIAL; sızma/hiza fix"),
            ("2026 Büyük Savaş & Hava Dengesi",   os.path.join(MOD_ROOT, r"Data\rules.xml"),                     "20 uçak/üs • 65 karo tepki • 3200 nüfus"),
            ("47 Taktik Menü & UI Ses Efekti",    os.path.join(MOD_ROOT, r"sounds\game_entry.wav"),              "44.1 kHz Stereo modern askeri UI SFX"),
            ("Özel Taktik Müzikler (2 Parça)",    os.path.join(MOD_ROOT, r"sounds\tracks\Tactical_Ratnik.wav"),  "Ratnik & Hostiles mastering WAV"),
        ]
        data["inventory"] = [{"name": nm, "detail": det, "ok": os.path.exists(fp)} for nm, fp, det in checks]
        return data

    def launch_game(self):
        if not os.path.exists(RISE_EXE):
            return {"ok": False, "error": f"rise.exe bulunamadı: {RISE_EXE}"}
        try:
            subprocess.Popen([RISE_EXE], cwd=GAME_ROOT)
            ts = now_str()
            if self._current_user:
                db = load_users_db()
                u = db["users"].get(self._current_user.lower())
                if u:
                    u["last_game_launch"] = ts
                    u["launch_count"] = int(u.get("launch_count", 0)) + 1
                    save_users_db(db)
            return {"ok": True, "last_game_launch": ts}
        except Exception as e:
            return {"ok": False, "error": str(e)}

    def save_updater_settings(self, manifest_url, auto_check=True):
        cfg = load_updater_cfg()
        cfg["manifest_url"] = (manifest_url or "").strip()
        cfg["auto_check_on_start"] = bool(auto_check)
        save_updater_cfg(cfg)
        return {"ok": True, "cfg": cfg}

    def check_for_updates(self):
        cfg = load_updater_cfg()
        url = (cfg.get("manifest_url") or "").strip()
        local_ver = "2026.20"
        if os.path.exists(UPDATES_P):
            try:
                local_ver = json.load(open(UPDATES_P, encoding="utf-8")).get("launcher_version", local_ver)
            except Exception:
                pass
        if not url:
            return {"ok": False, "status": "no_url", "local_version": local_ver,
                    "message": "Otomatik internet güncellemesi için önce Güncelleme Sunucusu URL'si (GitHub manifest.json) gir veya Yerel Yama (.zip) yükle."}
        try:
            if url.lower().startswith("http://") or url.lower().startswith("https://"):
                req = urllib.request.Request(url, headers={"User-Agent": "WIC2026Launcher/1.0"})
                with urllib.request.urlopen(req, timeout=12) as resp:
                    manifest = json.loads(resp.read().decode("utf-8"))
            elif os.path.exists(url):
                with open(url, "r", encoding="utf-8") as f:
                    manifest = json.load(f)
            else:
                return {"ok": False, "status": "error", "message": "Güncelleme adresi bulunamadı!"}

            cfg["last_checked"] = now_str()
            save_updater_cfg(cfg)

            remote_ver = str(manifest.get("version", "0"))
            has_update = parse_ver(remote_ver) > parse_ver(local_ver)
            self._remote_manifest = {
                "version": remote_ver,
                "date": manifest.get("date", ""),
                "title": manifest.get("title", f"WIC Güncelleme v{remote_ver}"),
                "zip_url": manifest.get("zip_url", ""),
                "sha256": manifest.get("sha256", ""),
                "highlights": manifest.get("highlights", []),
                "has_update": has_update,
            }
            return {
                "ok": True,
                "status": "update_available" if has_update else "up_to_date",
                "local_version": local_ver,
                "remote": self._remote_manifest,
                "message": f"Yeni güncelleme hazır: v{remote_ver}!" if has_update else f"Oyun güncel (v{local_ver}).",
            }
        except Exception as e:
            return {"ok": False, "status": "error", "message": f"Sunucuya erişilemedi: {e}"}

    def _apply_patch_zip(self, zip_path):
        self._push_progress(75, "Yama dosyaları oyun klasörüne uygulanıyor...")
        applied = 0
        with zipfile.ZipFile(zip_path, "r") as zf:
            names = [n for n in zf.namelist() if not n.endswith("/")]
            for idx, name in enumerate(names):
                norm = name.replace("\\", "/").lstrip("/")
                if ".." in norm.split("/"):
                    continue
                if norm.lower().startswith("mod/"):
                    dst = os.path.join(MOD_ROOT, *norm[4:].split("/"))
                elif norm.lower().startswith("root/"):
                    dst = os.path.join(GAME_ROOT, *norm[5:].split("/"))
                else:
                    dst = os.path.join(GAME_ROOT, *norm.split("/"))
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                with zf.open(name) as src_f, open(dst, "wb") as out_f:
                    shutil.copyfileobj(src_f, out_f)
                applied += 1
                if idx % 10 == 0:
                    pct = 75 + int(22 * (idx + 1) / max(1, len(names)))
                    self._push_progress(pct, f"Kuruluyor: {os.path.basename(dst)} ({applied}/{len(names)})")
        self._push_progress(100, f"Yama tamamlandı! ({applied} dosya güncellendi)")
        return applied

    def download_and_install_update(self):
        if not self._remote_manifest or not self._remote_manifest.get("zip_url"):
            return {"ok": False, "error": "İndirilecek güncelleme bulunamadı. Önce kontrol et."}
        zip_url = self._remote_manifest["zip_url"]
        expected_sha = (self._remote_manifest.get("sha256") or "").strip().lower()
        tmp_zip = os.path.join(DATA_DIR, "pending_patch.zip")
        try:
            self._push_progress(8, "Güncelleme paketi indiriliyor...")
            if zip_url.lower().startswith("http://") or zip_url.lower().startswith("https://"):
                req = urllib.request.Request(zip_url, headers={"User-Agent": "WIC2026Launcher/1.0"})
                with urllib.request.urlopen(req, timeout=60) as resp, open(tmp_zip, "wb") as out:
                    total = int(resp.headers.get("Content-Length") or 0)
                    done = 0
                    while True:
                        chunk = resp.read(65536)
                        if not chunk:
                            break
                        out.write(chunk)
                        done += len(chunk)
                        if total > 0:
                            pct = 8 + int(60 * done / total)
                            self._push_progress(pct, f"İndiriliyor... {done / (1024*1024):.1f} / {total / (1024*1024):.1f} MB")
            elif os.path.exists(zip_url):
                shutil.copy2(zip_url, tmp_zip)
            else:
                return {"ok": False, "error": "Yama paketi adresine ulaşılamadı."}

            if expected_sha:
                self._push_progress(70, "SHA-256 güvenlik doğrulaması yapılıyor...")
                h = hashlib.sha256()
                with open(tmp_zip, "rb") as f:
                    for ch in iter(lambda: f.read(65536), b""):
                        h.update(ch)
                if h.hexdigest().lower() != expected_sha:
                    os.remove(tmp_zip)
                    return {"ok": False, "error": "SHA-256 doğrulaması başarısız!"}

            applied = self._apply_patch_zip(tmp_zip)
            try:
                os.remove(tmp_zip)
            except Exception:
                pass
            self._remote_manifest["has_update"] = False
            return {"ok": True, "applied_files": applied, "version": self._remote_manifest["version"]}
        except Exception as e:
            return {"ok": False, "error": f"Güncelleme hatası: {e}"}

    def install_local_patch_zip(self):
        if not self._win:
            return {"ok": False, "error": "Pencere hazır değil."}
        chosen = self._win.create_file_dialog(
            webview.OPEN_DIALOG, allow_multiple=False, file_types=("WIC Yama Paketi (*.zip)",),
        )
        if not chosen:
            return {"ok": False, "cancelled": True}
        try:
            applied = self._apply_patch_zip(chosen[0])
            return {"ok": True, "applied_files": applied, "file": os.path.basename(chosen[0])}
        except Exception as e:
            return {"ok": False, "error": f"Yama kurulum hatası: {e}"}

    def create_shareable_patch(self):
        os.makedirs(PATCH_OUT, exist_ok=True)
        upd = {"launcher_version": "2026.20", "updates": []}
        if os.path.exists(UPDATES_P):
            upd = json.load(open(UPDATES_P, encoding="utf-8"))
        ver = upd.get("launcher_version", "2026.20")
        zip_name = f"WIC_Yama_v{ver}.zip"
        zip_path = os.path.join(PATCH_OUT, zip_name)

        rel_mod_files = [
            r"Data\updates.json", r"Data\topmenu.xml", r"Data\setupwin.xml", r"Data\interface.xml",
            r"Data\sound.xml", r"Data\rules.xml", r"Data\buildingrules.xml", r"Data\building_graphics.xml",
            r"Data\unitrules.xml", r"Data\unit_graphics.xml", r"Data\effects_graphics.xml",
            r"art\iface_units_06.tga", r"art\iface_units_06_half.tga",
            r"art\TFX_KAAN.BH3", r"art\TFX_KAAN.tga",
            r"art\F16_TURK_HD.BH3", r"art\F16_TURK_HD.tga",
            r"art\T129_ATAK_V2.BH3", r"art\T129_ATAK_V2.tga",
            r"art\UH60_TURK_HD.BH3", r"art\UH60_TURK_HD.tga",
            r"art\BMC_KIRPI_II.BH3", r"art\BMC_KIRPI_II.tga",
            r"art\T155_FIRTINA_II.BH3", r"art\T155_FIRTINA_II.tga",
            r"art\AH1W_COBRA_HD.BH3", r"art\AH1W_COBRA_HD.tga",
            r"art\JEEP_TURK_HD.BH3", r"art\JEEP_TURK_HD.tga",
            r"art\LEOPARD2_REV_HD.BH3", r"art\LEOPARD2_REV_HD.tga",
            r"art\M109_PALADIN_HD.BH3", r"art\M109_PALADIN_HD.tga",
            r"art\T90AM_HD.BH3", r"art\T90AM_HD.tga",
            r"art\topmenu_ui_nato.tga", r"art\topmenu_overlay_nato.tga", r"art\empty_transparent.tga",
            r"art\setupwin_tactical_ui.tga", r"art\loading_bg_tactical.tga", r"art\loading_ui_tactical.tga",
            r"art\topmenu_slide_1.tga", r"art\topmenu_slide_2.tga", r"art\topmenu_slide_3.tga",
            r"art\topmenu_slide_4.tga", r"art\topmenu_slide_5.tga",
            r"art\Explosion.tga", r"art\DebrisSmoke.tga", r"art\MissileSmoke.tga", r"art\SmokeTrail.tga",
            r"art\MLRSTrails.tga", r"art\MissileGlow.tga", r"art\missileflare.tga",
            r"art\StealthBombShockwave.tga", r"art\FighterMuzzleFlash.tga", r"art\BattleshipBlast.tga",
            r"art\tracer.tga", r"art\tracer2.tga",
            r"art\explosion00_sheet.tga", r"art\explosion01_sheet.tga", r"art\explosion02_sheet.tga",
            r"art\fireball01_sheet.tga", r"art\fireball02_sheet.tga", r"art\wispysmoke01_sheet.tga",
            r"art\flame02_sheet.tga", r"art\flame03_sheet.tga",
            r"art\wic_spark_sheet.tga", r"art\wic_smoke_dense_sheet.tga", r"art\wic_muzzle_new_sheet.tga",
            r"art\wic_emp_sheet.tga", r"art\wic_shockwave_sheet.tga", r"art\wic_splash_sheet.tga",
            r"art\wic_global_chain_sheet.tga", r"art\wic_shockwave_ring_sheet.tga",
            r"Data\soundfiles.xml", r"Data\soundtypes.xml",
            r"art\mountain_blend.tga", r"art\tree_t_bark.tga",
            r"terrain art\Roads\Modern_Road_Pieces.tga", r"terrain art\tilesets\dirty\grass.tga",
            r"terrain art\rivers\bigturb.tga", r"terrain art\sand_sea1.tga",
            r"terrain art\t_flat_land_grass_thick_01.tga", r"art\topmenu_bg_nato.tga",
            r"art\wic_napalm_strike_sheet.tga", r"art\wic_fuel_drum_blast_sheet.tga",
            r"sounds\wic_collapse_heavy.wav", r"sounds\AC130_engine_old.wav",
            r"sounds\AC130_30mm_old_1.wav", r"sounds\AC130_30mm_old_2.wav",
            r"sounds\\20mm_01.wav", r"sounds\\20mm_02.wav",
            r"sounds\\AK472.wav", r"sounds\\AK473.wav",
            r"sounds\\AK475.wav", r"sounds\\AK742.wav",
            r"sounds\\AK744.wav", r"sounds\\AT41.wav",
            r"sounds\\AT42.wav", r"sounds\\Apache_30mm.wav",
            r"sounds\\AutoCannon.wav", r"sounds\\BM30_fire.wav",
            r"sounds\\BMP2_fire1.wav", r"sounds\\Barret.wav",
            r"sounds\\Bullet_Shot_Hit1.wav", r"sounds\\Bullet_Shot_Hit10.wav",
            r"sounds\\Bullet_Shot_Hit11.wav", r"sounds\\Bullet_Shot_Hit2.wav",
            r"sounds\\Bullet_Shot_Hit3.wav", r"sounds\\Bullet_Shot_Hit4.wav",
            r"sounds\\Bullet_Shot_Hit5.wav", r"sounds\\Bullet_Shot_Hit6.wav",
            r"sounds\\Bullet_Shot_Hit7.wav", r"sounds\\Bullet_Shot_Hit8.wav",
            r"sounds\\Bullet_Shot_Hit9.wav", r"sounds\\DSHK_Tank.wav",
            r"sounds\\Dragunov.wav", r"sounds\\M2_Tank.wav",
            r"sounds\\M42.wav", r"sounds\\PKM1.wav",
            r"sounds\\PKM2.wav", r"sounds\\PKM3.wav",
            r"sounds\\PKM4.wav", r"sounds\\PKM5.wav",
            r"sounds\\PKP_Tank.wav", r"sounds\\SAW1.wav",
            r"sounds\\SAW2.wav", r"sounds\\SAW_Tank.wav",
            r"sounds\\Scar1.wav", r"sounds\\Scar2.wav",
            r"sounds\\Uzi.wav", r"sounds\\Vulcan.wav",
            r"sounds\\coltassaultrifle1.wav", r"sounds\\coltassaultrifle2.wav",
            r"sounds\\gatling.wav", r"sounds\\machinegunak471.wav",
            r"sounds\\machinegunak472.wav", r"sounds\\machinegunak473.wav",
            r"sounds\\machinegunm161.wav", r"sounds\\machinegunm162.wav",
            r"sounds\\machinegunm163.wav", r"sounds\\machinegunrandom.wav",
            r"sounds\\minigun_30_cal.wav", r"sounds\\shotgun.wav",
            r"sounds\\sniper_cock.wav", r"sounds\\sniper_fire.wav",
            r"sounds\\Cbattlea.wav", r"sounds\\Cbattleb.wav",
            r"sounds\\PzKpfwVIB_88mm_kwk43.wav", r"sounds\\PzKpfwVI_88mm_kwk36.wav",
            r"sounds\\PzKpfwVI_move.wav", r"sounds\\RPG1.wav",
            r"sounds\\RPG2.wav", r"sounds\\RPG3.wav",
            r"sounds\\T14_fire1.wav", r"sounds\\T14_fire2.wav",
            r"sounds\\Tracks\Ukraine war (1).wav", r"sounds\\Tracks\Ukraine war (2).wav",
            r"sounds\\Tracks\Ukraine war (3).wav", r"sounds\\Tracks\Ukraine war (4).wav",
            r"sounds\\Tracks\Ukraine war (5).wav", r"sounds\\b1bis_75mm_SA35_L17.wav",
            r"sounds\\chito_75mm_type3.wav", r"sounds\\effect_resource_lost.wav",
            r"sounds\\effect_spy_steal_resource.wav", r"sounds\\effect_spy_stole_resource.wav",
            r"sounds\\firefly_76mm_17pdr.wav", r"sounds\\fr_ack__movingsir.wav",
            r"sounds\\fr_ack_readysir.wav", r"sounds\\honi1_75mm_type99.wav",
            r"sounds\\humber_mk4_37mm_bofors.wav", r"sounds\\jap_ack_banzai.wav",
            r"sounds\\jap_ack_tank_1.wav", r"sounds\\jap_ack_tank_2.wav",
            r"sounds\\katusha_1.wav", r"sounds\\katusha_2.wav",
            r"sounds\\katusha_3.wav", r"sounds\\katusha_4.wav",
            r"sounds\\kv2_152mm_m10t.wav", r"sounds\\kv2_move.wav",
            r"sounds\\m4_75mm_m3.wav", r"sounds\\t34_85mm_zis53.wav",
            r"sounds\\t34_move.wav", r"sounds\\truck02_move.wav",
            r"sounds\\tfx_kaan_roar.wav", r"sounds\\tfx_kaan_select.wav",
            r"sounds\jet.wav", r"sounds\jet_roar.wav", r"sounds\plane_roar.wav",
            r"sounds\airplaneackjetsmall.wav", r"sounds\jetmisslefire.wav", r"sounds\jetmisslefire_new.wav",
            r"sounds\helicopter_hover.wav", r"sounds\helicopter_roar.wav", r"sounds\ch47_chinook_hover.wav",
            r"sounds\helicopter_select_alt.wav", r"sounds\ch47_chinook_select.wav", r"sounds\helicopter_rocket_alt.wav",
        ]
        sfx_bk = os.path.join(MOD_ROOT, r"Data\backup_rebalance_original\upgrade_tactical_ui_sfx\mod")
        if os.path.isdir(sfx_bk):
            for fn in os.listdir(sfx_bk):
                if fn.lower().endswith(".wav"):
                    rel_mod_files.append(os.path.join("sounds", fn))
        for trk in ("Tactical_Ratnik.wav", "Tactical_Hostiles.wav"):
            rel_mod_files.append(os.path.join("sounds", "tracks", trk))

        count = 0
        with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
            for rel in sorted(set(rel_mod_files)):
                mp = os.path.join(MOD_ROOT, rel)
                rp = os.path.join(GAME_ROOT, rel)
                if os.path.exists(mp):
                    zf.write(mp, "mod/" + rel.replace("\\", "/"))
                    count += 1
                if os.path.exists(rp) and not rel.lower().endswith("updates.json"):
                    zf.write(rp, "root/" + rel.replace("\\", "/"))

        h = hashlib.sha256()
        with open(zip_path, "rb") as f:
            for ch in iter(lambda: f.read(65536), b""):
                h.update(ch)
        sha = h.hexdigest()

        latest = upd["updates"][0] if upd.get("updates") else {}
        manifest = {
            "version": ver,
            "date": latest.get("date", now_str()),
            "title": latest.get("title", f"WIC Modern Times v{ver}"),
            "zip_url": f"https://github.com/jackkerry27-a11y/WIC-Modern-Times-2026/releases/download/v{ver}/{zip_name}",
            "sha256": sha,
            "highlights": latest.get("highlights", []),
        }
        man_path = os.path.join(PATCH_OUT, "manifest.json")
        with open(man_path, "w", encoding="utf-8") as f:
            json.dump(manifest, f, ensure_ascii=False, indent=2)
        os.startfile(PATCH_OUT)
        return {"ok": True, "zip_path": zip_path, "manifest_path": man_path, "size_mb": round(os.path.getsize(zip_path) / (1024 * 1024), 1), "files": count}

    def open_folder(self, kind):
        targets = {
            "game": GAME_ROOT, "mod": MOD_ROOT, "updates": UPDATES_P,
            "backups": os.path.join(MOD_ROOT, r"Data\backup_rebalance_original"),
            "friend": os.path.join(GAME_ROOT, "WIC_Turkiye_Guncelleme_Paketi"),
            "patches": PATCH_OUT,
        }
        p = targets.get(kind, GAME_ROOT)
        if kind == "patches":
            os.makedirs(p, exist_ok=True)
        if os.path.exists(p):
            os.startfile(p)
            return {"ok": True}
        return {"ok": False}

    def minimize_window(self):
        if self._win:
            self._win.minimize()

    def close_window(self):
        if self._win:
            self._win.destroy()

def main():
    api = LauncherAPI()
    ui_file = get_ui_path()
    win = webview.create_window(
        title="WIC Modern Times 2026 — Launcher",
        url=ui_file,
        js_api=api,
        width=1240,
        height=740,
        resizable=False,
        frameless=True,
        easy_drag=False,
        background_color="#07090d",
    )
    api.attach(win)
    webview.start(debug=False)

if __name__ == "__main__":
    main()
