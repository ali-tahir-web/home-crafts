"""
HOME CRAFTS - complete online catalogue + admin dashboard (Python + Streamlit + Supabase).

  Customer website : the home page          Admin dashboard : add  ?page=admin  to the address
  Data and images are stored online in Supabase (free), so nothing is lost when the app restarts.
  Secrets needed: SUPABASE_URL and SUPABASE_KEY (see README.md).
"""
from __future__ import annotations

import importlib.util
import os
import subprocess
import sys


def _ensure_packages() -> None:
    for module, package in (("streamlit", "streamlit"), ("PIL", "pillow"), ("supabase", "supabase")):
        if importlib.util.find_spec(module) is None:
            print(f"Installing {package} ...")
            subprocess.check_call([sys.executable, "-m", "pip", "install", package])


_ensure_packages()

import base64
import hashlib
import hmac
import html
import io
import json
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote

import streamlit as st
from PIL import Image, ImageOps, UnidentifiedImageError

# If started with plain "python home_crafts.py", relaunch through Streamlit.
try:
    from streamlit.runtime.scriptrunner import get_script_run_ctx
    _inside_streamlit = get_script_run_ctx(suppress_warning=True) is not None
except Exception:
    _inside_streamlit = True
if not _inside_streamlit:
    sys.exit(subprocess.call([sys.executable, "-m", "streamlit", "run", os.path.abspath(__file__)]))

st.set_page_config(
    page_title="HOME CRAFTS | Beautiful Gifts, Made Special",
    page_icon="🏺",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# =============================================================================
# 1. CONFIGURATION
# =============================================================================
DEFAULT_SETTINGS = {
    "business_name": "HOME CRAFTS",
    "hero_heading": "Beautiful Gifts, Made Special.",
    "hero_intro": "Thoughtfully handcrafted, fully customizable gifts and home decor, made with care and delivered with love.",
    "promo_message": "",
    "whatsapp_number": "923XXXXXXXXX",
    "currency": "Rs.",
    "business_description": "HOME CRAFTS creates personalized gifts and elegant home decor pieces that turn special moments into lasting memories.",
    "contact_phone": "", "contact_email": "", "contact_address": "",
    "instagram": "", "facebook": "", "tiktok": "",
    "logo_url": "", "hero_image_url": "",
}
ALLOWED_IMAGE_TYPES = ["jpg", "jpeg", "png", "webp"]
MAX_IMAGE_MB = 5
SESSION_HOURS = 4
Image.MAX_IMAGE_PIXELS = 40_000_000



def secret(key: str, default=None):
    """Read from Streamlit Secrets first, then environment variables."""
    try:
        if key in st.secrets:
            return st.secrets[key]
    except Exception:
        pass
    return os.environ.get(key, default)


SUPABASE_URL = secret("SUPABASE_URL")
SUPABASE_KEY = secret("SUPABASE_KEY")  # service_role key: used on the server only, never sent to visitors
BUCKET = secret("STORAGE_BUCKET", "product-images")
CACHE_SECONDS = 20

# =============================================================================
# 2. STYLING
# =============================================================================
BASE_CSS = """
@import url('https://fonts.googleapis.com/css2?family=Playfair+Display:wght@500;600;700&family=Inter:wght@400;500;600&display=swap');
:root{--primary:#202124;--cream:#F7F3ED;--accent:#C5A46D;--bg:#FCFAF7;--text:#292929;--muted:#77736E;--success:#27865A;--border:#E8E1D8;}
html,body,.stApp{font-family:'Inter',system-ui,-apple-system,'Segoe UI',sans-serif;color:var(--text);}
.stApp{background:var(--bg);}
.block-container{max-width:1200px;padding:1rem 1rem 3rem;}
#MainMenu,footer{visibility:hidden;}
.hc-serif,.hc-h1,.hc-section-title{font-family:'Playfair Display',Georgia,serif;color:var(--primary);}
a{color:inherit;}
.hc-promo{background:var(--primary);color:#fff;text-align:center;padding:9px 14px;font-size:.88rem;border-radius:10px;margin-bottom:10px;letter-spacing:.02em;}
.hc-nav{display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap;padding:12px 0 16px;border-bottom:1px solid var(--border);margin-bottom:22px;}
.hc-brand{display:flex;align-items:center;gap:10px;text-decoration:none!important;color:var(--primary)!important;}
.hc-brand img{height:44px;width:auto;border-radius:8px;}
.hc-brand-name{font-family:'Playfair Display',Georgia,serif;font-size:1.4rem;font-weight:700;letter-spacing:.1em;}
.hc-links{display:flex;gap:4px;align-items:center;flex-wrap:wrap;}
.hc-links a{text-decoration:none!important;color:var(--text)!important;padding:8px 14px;border-radius:999px;font-size:.92rem;font-weight:500;}
.hc-links a:hover{background:var(--cream);}
.hc-links a.hc-nav-cta{background:var(--primary);color:#fff!important;}
.hc-links a.hc-nav-cta:hover{background:var(--accent);}
.hc-btn{display:inline-block;background:var(--primary);color:#fff!important;padding:11px 20px;border-radius:10px;font-weight:600;font-size:.9rem;text-decoration:none!important;text-align:center;border:1px solid var(--primary);transition:all .15s;}
.hc-btn:hover{background:var(--accent);border-color:var(--accent);}
.hc-btn.ghost{background:transparent;color:var(--primary)!important;}
.hc-btn.ghost:hover{background:var(--cream);border-color:var(--accent);}
.hc-btn.wa{background:var(--success);border-color:var(--success);}
.hc-btn.wa:hover{filter:brightness(.92);}
.hc-hero{display:grid;grid-template-columns:1.1fr .9fr;gap:30px;align-items:center;background:var(--cream);border:1px solid var(--border);border-radius:24px;padding:42px;margin-bottom:38px;}
.hc-eyebrow{color:var(--accent);font-weight:600;letter-spacing:.18em;font-size:.78rem;text-transform:uppercase;margin-bottom:12px;}
.hc-h1{font-size:3.1rem;line-height:1.1;font-weight:700;margin:0 0 16px;}
.hc-hero p{color:var(--muted);font-size:1.05rem;line-height:1.7;margin:0 0 24px;}
.hc-hero-actions{display:flex;gap:12px;flex-wrap:wrap;}
.hc-hero img{width:100%;aspect-ratio:4/3;object-fit:cover;border-radius:18px;box-shadow:0 10px 30px rgba(32,33,36,.12);}
.hc-hero-ph{aspect-ratio:4/3;border-radius:18px;border:1px dashed var(--accent);display:flex;align-items:center;justify-content:center;font-size:4rem;background:var(--bg);}
.hc-section{display:flex;justify-content:space-between;align-items:flex-end;margin:34px 0 16px;gap:10px;}
.hc-section-title{font-size:1.8rem;font-weight:600;margin:0;}
.hc-section a{color:var(--accent)!important;text-decoration:none!important;font-weight:600;font-size:.9rem;white-space:nowrap;}
.hc-grid{display:grid;grid-template-columns:repeat(4,1fr);gap:18px;}
.hc-card{background:#fff;border:1px solid var(--border);border-radius:16px;overflow:hidden;box-shadow:0 2px 10px rgba(32,33,36,.05);display:flex;flex-direction:column;transition:box-shadow .2s,transform .2s;}
.hc-card:hover{box-shadow:0 10px 26px rgba(32,33,36,.10);transform:translateY(-2px);}
.hc-card-img{display:block;aspect-ratio:1/1;background:var(--cream);overflow:hidden;}
.hc-card-img img{width:100%;height:100%;object-fit:cover;display:block;}
.hc-noimg{width:100%;height:100%;display:flex;align-items:center;justify-content:center;color:var(--accent);font-size:2.4rem;}
.hc-card-body{padding:14px;display:flex;flex-direction:column;gap:6px;flex:1;}
.hc-cat{font-size:.7rem;letter-spacing:.12em;text-transform:uppercase;color:var(--muted);}
.hc-name{font-family:'Playfair Display',Georgia,serif;font-size:1.08rem;font-weight:600;color:var(--primary);line-height:1.3;}
.hc-price{font-weight:600;color:var(--primary);font-size:1.02rem;}
.hc-desc{color:var(--muted);font-size:.85rem;line-height:1.5;flex:1;}
.hc-badge{display:inline-block;width:fit-content;font-size:.72rem;font-weight:600;padding:3px 10px;border-radius:999px;}
.hc-badge.ok{background:#E6F3EC;color:var(--success);}
.hc-badge.no{background:#F1ECE6;color:var(--muted);}
.hc-actions{display:flex;flex-direction:column;gap:8px;margin-top:8px;}
.hc-actions .hc-btn{padding:9px 10px;font-size:.84rem;}
.hc-cats{display:grid;grid-template-columns:repeat(4,1fr);gap:16px;}
.hc-cat-card{display:flex;align-items:center;gap:12px;background:#fff;border:1px solid var(--border);border-radius:16px;padding:16px;text-decoration:none!important;color:var(--text)!important;transition:all .2s;}
.hc-cat-card:hover{border-color:var(--accent);box-shadow:0 6px 18px rgba(32,33,36,.08);}
.hc-cat-dot{width:42px;height:42px;border-radius:50%;background:var(--cream);color:var(--accent);display:flex;align-items:center;justify-content:center;font-family:'Playfair Display',serif;font-weight:700;font-size:1.1rem;flex-shrink:0;}
.hc-cat-name{font-weight:600;color:var(--primary);}
.hc-cat-count{font-size:.8rem;color:var(--muted);}
.hc-why{display:grid;grid-template-columns:repeat(4,1fr);gap:16px;}
.hc-why-item{background:var(--cream);border:1px solid var(--border);border-radius:16px;padding:22px;}
.hc-why-icon{font-size:1.7rem;margin-bottom:8px;}
.hc-why-title{font-family:'Playfair Display',serif;font-weight:600;color:var(--primary);font-size:1.05rem;margin-bottom:4px;}
.hc-why-text{color:var(--muted);font-size:.88rem;line-height:1.55;}
.hc-contact{background:var(--primary);color:#fff;border-radius:24px;padding:38px;margin-top:40px;display:grid;grid-template-columns:1.2fr 1fr;gap:26px;align-items:center;}
.hc-contact .hc-section-title{color:#fff;}
.hc-contact p{color:#d9d4cc;line-height:1.7;margin:8px 0 0;}
.hc-contact-list{display:flex;flex-direction:column;gap:10px;font-size:.95rem;}
.hc-contact-list a{color:var(--accent)!important;text-decoration:none!important;}
.hc-footer{margin-top:30px;padding:22px 0 6px;border-top:1px solid var(--border);color:var(--muted);font-size:.84rem;display:flex;justify-content:space-between;flex-wrap:wrap;gap:10px;}
.hc-footer a{color:var(--muted)!important;text-decoration:none!important;margin-left:12px;}
.hc-footer a:hover{color:var(--accent)!important;}
.hc-empty{text-align:center;background:#fff;border:1px dashed var(--border);border-radius:18px;padding:46px 20px;color:var(--muted);}
.hc-empty .big{font-size:2.4rem;margin-bottom:6px;}
.hc-detail-img{width:100%;border-radius:18px;border:1px solid var(--border);aspect-ratio:1/1;object-fit:cover;background:var(--cream);display:block;}
.hc-detail-title{font-family:'Playfair Display',serif;font-size:2.1rem;font-weight:700;color:var(--primary);line-height:1.2;margin:6px 0 10px;}
.hc-detail-price{font-size:1.5rem;font-weight:600;color:var(--primary);margin-bottom:12px;}
.hc-detail-box{background:var(--cream);border:1px solid var(--border);border-radius:14px;padding:16px;margin:16px 0;font-size:.92rem;line-height:1.6;}
.hc-detail-box b{color:var(--primary);}
.hc-back{display:inline-block;margin-bottom:14px;color:var(--muted)!important;text-decoration:none!important;font-size:.9rem;}
@media(max-width:1000px){.hc-grid,.hc-cats,.hc-why{grid-template-columns:repeat(3,1fr);}.hc-why,.hc-cats{grid-template-columns:repeat(2,1fr);}}
@media(max-width:800px){.hc-hero{grid-template-columns:1fr;padding:22px;}.hc-h1{font-size:2.15rem;}.hc-contact{grid-template-columns:1fr;padding:24px;}}
@media(max-width:720px){.hc-grid{grid-template-columns:repeat(2,1fr);gap:10px;}.hc-card-body{padding:10px;}.hc-name{font-size:.95rem;}.hc-desc{display:none;}.hc-section-title{font-size:1.4rem;}.hc-brand-name{font-size:1.1rem;}.hc-links a{padding:7px 10px;font-size:.85rem;}.hc-detail-title{font-size:1.6rem;}}
@media(max-width:480px){.hc-cats,.hc-why{grid-template-columns:1fr;}}
"""

CUSTOMER_ONLY_CSS = """
header[data-testid="stHeader"],[data-testid="stSidebar"],[data-testid="stSidebarCollapsedControl"],[data-testid="collapsedControl"]{display:none!important;}
"""


def inject_css(customer: bool) -> None:
    st.markdown(f"<style>{BASE_CSS}{CUSTOMER_ONLY_CSS if customer else ''}</style>", unsafe_allow_html=True)


# =============================================================================
# 3. HELPERS
# =============================================================================
def esc(value) -> str:
    """HTML-escape (also neutralises $ so Streamlit does not treat it as math)."""
    return html.escape(str(value or ""), quote=True).replace("$", "&#36;")


def _h(markup: str) -> str:
    """Minify HTML so Streamlit's markdown never mistakes it for a code block."""
    return "".join(line.strip() for line in markup.splitlines())


def html_block(markup: str) -> None:
    st.markdown(_h(markup), unsafe_allow_html=True)


def safe_url(url) -> str:
    url = (url or "").strip()
    return url if url.lower().startswith(("http://", "https://")) else ""


def money(value, currency: str) -> str:
    try:
        v = float(value or 0)
    except (TypeError, ValueError):
        v = 0.0
    number = f"{v:,.0f}" if v == int(v) else f"{v:,.2f}"
    return f"{currency} {number}"


def normalize_phone(raw: str) -> str:
    """'0300-1234567' -> '923001234567'. Returns '' when it can't be valid."""
    digits = "".join(ch for ch in str(raw or "") if ch.isdigit())
    if digits.startswith("00"):
        digits = digits[2:]
    if digits.startswith("0"):
        digits = "92" + digits[1:]
    return digits if 10 <= len(digits) <= 15 else ""


def wa_url(settings: dict, product: dict | None = None) -> str:
    """Build the wa.me link with a pre-filled message (the customer presses Send)."""
    number = "".join(ch for ch in settings["whatsapp_number"] if ch.isdigit())
    biz = settings["business_name"]
    if product:
        msg = (
            f"Hello {biz}!\n\n"
            f"I am interested in ordering the following product:\n\n"
            f"Product: {product['name']}\n"
            f"Price: {money(product['price'], settings['currency'])}\n\n"
            f"Please share further details about this product.\n\n"
            f"Thank you!"
        )
    else:
        msg = f"Hello {biz}!\n\nI would like to know more about your products.\n\nThank you!"
    return f"https://wa.me/{number}?text={quote(msg, safe='')}"


def process_image(file, max_side: int = 1200, quality: int = 80):
    """Validate an upload and return (bytes, extension, content_type). Raises ValueError."""
    name = (getattr(file, "name", "") or "").lower()
    ext = name.rsplit(".", 1)[-1] if "." in name else ""
    if ext not in ALLOWED_IMAGE_TYPES:
        raise ValueError(f"'{file.name}': only JPG, PNG or WEBP images are allowed.")
    data = file.getvalue()
    if len(data) > MAX_IMAGE_MB * 1024 * 1024:
        raise ValueError(f"'{file.name}' is larger than {MAX_IMAGE_MB} MB.")
    try:
        Image.open(io.BytesIO(data)).verify()
        img = Image.open(io.BytesIO(data))
        fmt = img.format
        img.load()
    except (UnidentifiedImageError, OSError, Exception):
        raise ValueError(f"'{file.name}' is not a valid image file.")
    if fmt not in ("JPEG", "PNG", "WEBP"):
        raise ValueError(f"'{file.name}' has an unsupported image format.")
    img = ImageOps.exif_transpose(img)
    img.thumbnail((max_side, max_side))
    has_alpha = img.mode in ("RGBA", "LA") or (img.mode == "P" and "transparency" in img.info)
    out = io.BytesIO()
    if has_alpha:
        img.convert("RGBA").save(out, "PNG", optimize=True)
        return out.getvalue(), "png", "image/png"
    img.convert("RGB").save(out, "JPEG", quality=quality, optimize=True)
    return out.getvalue(), "jpg", "image/jpeg"


def preview_uri(file) -> str:
    data, _, ctype = process_image(file, max_side=600, quality=78)
    return f"data:{ctype};base64,{base64.b64encode(data).decode()}"


def hash_password(password: str) -> str:
    salt = os.urandom(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 200_000)
    return f"pbkdf2${salt.hex()}${digest.hex()}"


def check_password(password: str, stored: str) -> bool:
    try:
        _, salt_hex, digest_hex = stored.split("$")
        digest = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt_hex), 200_000)
        return hmac.compare_digest(digest.hex(), digest_hex)
    except Exception:
        return False


# =============================================================================
# 4. DATABASE & IMAGE STORAGE (Supabase)
# =============================================================================
@st.cache_resource(show_spinner=False)
def _client(url: str, key: str):
    from supabase import create_client
    return create_client(url, key)


def db():
    return _client(SUPABASE_URL, SUPABASE_KEY)


def init_db() -> bool:
    return True


def refresh() -> None:
    """Called after every admin change so visitors see it straight away."""
    st.cache_data.clear()


def admin_logged_in() -> bool:
    ok = st.session_state.get("admin_ok") and (time.time() - st.session_state.get("admin_t", 0)) < SESSION_HOURS * 3600
    if not ok:
        st.session_state["admin_ok"] = False
    return bool(ok)


def require_admin() -> None:
    """Server-side authorization: every write passes through here."""
    if not admin_logged_in():
        raise PermissionError("Admin login required.")


@st.cache_data(ttl=CACHE_SECONDS, show_spinner=False)
def get_categories() -> list[dict]:
    rows = db().table("categories").select("*").execute().data or []
    return sorted(rows, key=lambda r: r["name"].lower())


@st.cache_data(ttl=CACHE_SECONDS, show_spinner=False)
def get_products() -> list[dict]:
    rows = db().table("products").select("*").order("created_at", desc=True).execute().data or []
    for r in rows:
        if not isinstance(r.get("extra_images"), list):
            r["extra_images"] = []
        r["price"] = float(r.get("price") or 0)
    return rows


@st.cache_data(ttl=CACHE_SECONDS, show_spinner=False)
def get_settings() -> dict:
    rows = db().table("store_settings").select("key,value").execute().data or []
    merged = dict(DEFAULT_SETTINGS)
    merged.update({r["key"]: r["value"] for r in rows if r["key"] in DEFAULT_SETTINGS and r.get("value")})
    return merged


def save_settings(values: dict) -> None:
    require_admin()
    rows = [{"key": k, "value": "" if v is None else str(v)} for k, v in values.items()]
    db().table("store_settings").upsert(rows, on_conflict="key").execute()
    refresh()


def get_admin_hash() -> str:
    rows = db().table("store_settings").select("value").eq("key", "admin_hash").execute().data or []
    return rows[0]["value"] if rows else ""


def set_admin_hash(password: str) -> None:
    db().table("store_settings").upsert([{"key": "admin_hash", "value": hash_password(password)}], on_conflict="key").execute()


def save_product(payload: dict, pid: int | None = None) -> None:
    require_admin()
    row = {k: payload[k] for k in ("name", "price", "description", "customization", "category_id", "main_image",
                                   "extra_images", "available", "featured", "best_seller")}
    row["updated_at"] = datetime.now(timezone.utc).isoformat()
    if pid:
        db().table("products").update(row).eq("id", pid).execute()
    else:
        db().table("products").insert(row).execute()
    refresh()


def delete_product(pid: int) -> None:
    require_admin()
    db().table("products").delete().eq("id", pid).execute()
    refresh()


def set_flags(pid: int, featured: bool, best: bool) -> None:
    require_admin()
    db().table("products").update({"featured": featured, "best_seller": best}).eq("id", pid).execute()
    refresh()


def move_products(ids: list[int], category_id: int | None) -> None:
    require_admin()
    db().table("products").update({"category_id": category_id}).in_("id", ids).execute()
    refresh()


def add_category(name: str) -> None:
    require_admin()
    db().table("categories").insert({"name": name}).execute()
    refresh()


def rename_category(cid: int, name: str) -> None:
    require_admin()
    db().table("categories").update({"name": name}).eq("id", cid).execute()
    refresh()


def delete_category(cid: int) -> None:
    require_admin()
    db().table("categories").delete().eq("id", cid).execute()
    refresh()


def friendly_error(exc: Exception) -> str:
    text = str(exc)
    if "duplicate" in text.lower() or "unique" in text.lower() or "23505" in text:
        return "That name already exists. Please choose a different one."
    return f"Something went wrong ({text[:160]}). Please try again."


# ---- images: uploaded to Supabase Storage, shown on the site by their public web address ----
def save_image(file, folder: str) -> str:
    require_admin()
    data, ext, ctype = process_image(file)
    path = f"{folder}/{uuid.uuid4().hex}.{ext}"
    bucket = db().storage.from_(BUCKET)
    bucket.upload(path=path, file=data, file_options={"content-type": ctype})
    return str(bucket.get_public_url(path)).rstrip("?")


def delete_images(refs) -> None:
    require_admin()
    marker = f"/{BUCKET}/"
    paths = [r.split(marker, 1)[1].split("?")[0] for r in refs if r and marker in r]
    if paths:
        try:
            db().storage.from_(BUCKET).remove(paths)
        except Exception:
            pass  # a leftover file is harmless; never block the admin


def img_url(ref: str):
    return ref if ref and ref.startswith(("http://", "https://")) else None


def img_src(ref: str, size: int = 600) -> str:
    return ref if ref and ref.startswith(("http://", "https://", "data:image/")) else ""


def product_images(p: dict) -> list[str]:
    return [r for r in [p.get("main_image")] + list(p.get("extra_images") or []) if r]


# =============================================================================
# 5. CUSTOMER COMPONENTS
# =============================================================================
def navbar(s: dict) -> None:
    if s["promo_message"]:
        html_block(f'<div class="hc-promo">{esc(s["promo_message"])}</div>')
    logo = f'<img src="{img_src(s["logo_url"], 200)}" alt="logo">' if img_src(s["logo_url"], 200) else ""
    html_block(f"""
    <div class="hc-nav">
      <a class="hc-brand" href="?" target="_self">{logo}<span class="hc-brand-name">{esc(s["business_name"])}</span></a>
      <div class="hc-links">
        <a href="?" target="_self">Home</a>
        <a href="?page=shop" target="_self">Shop</a>
        <a class="hc-nav-cta" href="{esc(wa_url(s))}" target="_blank" rel="noopener">WhatsApp</a>
      </div>
    </div>""")


def footer(s: dict) -> None:
    socials = "".join(
        f'<a href="{esc(safe_url(s[k]))}" target="_blank" rel="noopener">{label}</a>'
        for k, label in (("instagram", "Instagram"), ("facebook", "Facebook"), ("tiktok", "TikTok"))
        if safe_url(s[k])
    )
    html_block(f"""
    <div class="hc-footer">
      <div>© {datetime.now().year} {esc(s["business_name"])}. All rights reserved.</div>
      <div>{socials}<a href="?page=admin" target="_self">Admin</a></div>
    </div>""")


def product_card(p: dict, s: dict, cat_names: dict, preview: bool = False) -> str:
    href = "#" if preview or not p.get("id") else f"?product={p['id']}"
    imgs = product_images(p)
    src = img_src(imgs[0], 600) if imgs else ""
    img = (f'<img src="{src}" alt="{esc(p["name"])}" loading="lazy">' if src
           else '<div class="hc-noimg">🏺</div>')
    desc = (p.get("description") or "").strip().replace("\n", " ")
    desc = desc[:90] + ("…" if len(desc) > 90 else "")
    ok = bool(p.get("available"))
    badge = f'<span class="hc-badge {"ok" if ok else "no"}">{"Available" if ok else "Currently unavailable"}</span>'
    cat = esc(cat_names.get(p.get("category_id"), "Uncategorized"))
    return _h(f"""
    <div class="hc-card">
      <a class="hc-card-img" href="{href}" target="_self">{img}</a>
      <div class="hc-card-body">
        <div class="hc-cat">{cat}</div>
        <div class="hc-name">{esc(p["name"])}</div>
        <div class="hc-price">{esc(money(p["price"], s["currency"]))}</div>
        <div class="hc-desc">{esc(desc)}</div>
        {badge}
        <div class="hc-actions">
          <a class="hc-btn ghost" href="{href}" target="_self">View Details</a>
          <a class="hc-btn wa" href="{'#' if preview else esc(wa_url(s, p))}" target="_blank" rel="noopener">Order on WhatsApp</a>
        </div>
      </div>
    </div>""")


def product_grid(products: list[dict], s: dict, cat_names: dict) -> None:
    html_block('<div class="hc-grid">' + "".join(product_card(p, s, cat_names) for p in products) + "</div>")


def section_header(title: str, link_text: str = "", link_href: str = "") -> None:
    link = f'<a href="{link_href}" target="_self">{link_text}</a>' if link_text else ""
    html_block(f'<div class="hc-section"><div class="hc-section-title">{esc(title)}</div>{link}</div>')


def empty_state(icon: str, title: str, text: str) -> None:
    html_block(f'<div class="hc-empty"><div class="big">{icon}</div><b>{esc(title)}</b><br>{esc(text)}</div>')


WHY_US = [
    ("🎨", "Fully Customizable", "Names, colors, messages and designs tailored to your idea."),
    ("🤲", "Handcrafted Quality", "Every piece is made with attention to detail and care."),
    ("💬", "Easy WhatsApp Ordering", "Chat with us directly, no sign-ups, no complicated checkout."),
    ("🎁", "Gift-Ready", "Beautiful, thoughtful presentation for every occasion."),
]


def home_page(products, cats, s, cat_names) -> None:
    hero_img = img_src(s["hero_image_url"], 1200)
    hero_visual = (f'<img src="{hero_img}" alt="HOME CRAFTS">' if hero_img
                   else '<div class="hc-hero-ph">🎁</div>')
    html_block(f"""
    <div class="hc-hero">
      <div>
        <div class="hc-eyebrow">{esc(s["business_name"])}</div>
        <div class="hc-h1">{esc(s["hero_heading"])}</div>
        <p>{esc(s["hero_intro"])}</p>
        <div class="hc-hero-actions">
          <a class="hc-btn" href="?page=shop" target="_self">Shop Now</a>
          <a class="hc-btn ghost" href="{esc(wa_url(s))}" target="_blank" rel="noopener">Chat on WhatsApp</a>
        </div>
      </div>
      <div>{hero_visual}</div>
    </div>""")

    if not products:
        empty_state("🏺", "Our collection is on its way", "New products will appear here very soon. Message us on WhatsApp to ask about custom orders.")
    else:
        featured = [p for p in products if p.get("featured")][:8]
        if featured:
            section_header("Featured Products", "View all →", "?page=shop")
            product_grid(featured, s, cat_names)

    if cats:
        section_header("Shop by Category")
        counts = {c["id"]: sum(1 for p in products if p.get("category_id") == c["id"]) for c in cats}
        html_block('<div class="hc-cats">' + "".join(
            f'<a class="hc-cat-card" href="?page=shop&cat={c["id"]}" target="_self">'
            f'<div class="hc-cat-dot">{esc(c["name"][:1].upper())}</div>'
            f'<div><div class="hc-cat-name">{esc(c["name"])}</div>'
            f'<div class="hc-cat-count">{counts[c["id"]]} item{"s" if counts[c["id"]] != 1 else ""}</div></div></a>'
            for c in cats) + "</div>")

    if products:
        best = [p for p in products if p.get("best_seller")][:4]
        if best:
            section_header("Best Sellers")
            product_grid(best, s, cat_names)
        section_header("New Arrivals", "Browse all →", "?page=shop")
        product_grid(products[:4], s, cat_names)

    section_header("Why Choose Us")
    html_block('<div class="hc-why">' + "".join(
        f'<div class="hc-why-item"><div class="hc-why-icon">{i}</div><div class="hc-why-title">{esc(t)}</div>'
        f'<div class="hc-why-text">{esc(d)}</div></div>' for i, t, d in WHY_US) + "</div>")

    lines = []
    if s["contact_phone"]:
        lines.append(f"📞 {esc(s['contact_phone'])}")
    if s["contact_email"]:
        lines.append(f"✉️ {esc(s['contact_email'])}")
    if s["contact_address"]:
        lines.append(f"📍 {esc(s['contact_address'])}")
    lines.append(f'💬 <a href="{esc(wa_url(s))}" target="_blank" rel="noopener">Message us on WhatsApp</a>')
    html_block(f"""
    <div class="hc-contact">
      <div>
        <div class="hc-section-title">Let's Create Something Special</div>
        <p>{esc(s["business_description"])}</p>
      </div>
      <div class="hc-contact-list">{"".join(f"<div>{l}</div>" for l in lines)}</div>
    </div>""")


SORTS = ["Newest first", "Price: Low to High", "Price: High to Low", "Name: A to Z"]


def shop_page(products, cats, s, cat_names) -> None:
    section_header("Our Collection")
    query = st.text_input("Search", placeholder="🔍  Search products by name…", label_visibility="collapsed", key="shop_q")
    c1, c2, c3 = st.columns([2, 2, 1.4])
    cat_ids = [None] + [c["id"] for c in cats]
    try:
        start = int(st.query_params.get("cat"))
    except (TypeError, ValueError):
        start = None
    with c1:
        cat = st.selectbox("Category", cat_ids, index=cat_ids.index(start) if start in cat_ids else 0,
                           format_func=lambda i: "All categories" if i is None else cat_names[i], key="shop_cat")
    with c2:
        sort = st.selectbox("Sort by", SORTS, key="shop_sort")
    with c3:
        only_avail = st.toggle("Available only", key="shop_avail")

    items = list(products)
    if query.strip():
        items = [p for p in items if query.strip().lower() in p["name"].lower()]
    if cat:
        items = [p for p in items if p.get("category_id") == cat]
    if only_avail:
        items = [p for p in items if p.get("available")]
    if sort == "Price: Low to High":
        items.sort(key=lambda p: float(p["price"] or 0))
    elif sort == "Price: High to Low":
        items.sort(key=lambda p: float(p["price"] or 0), reverse=True)
    elif sort == "Name: A to Z":
        items.sort(key=lambda p: p["name"].lower())

    if not products:
        empty_state("🏺", "No products yet", "Our catalogue is being prepared. Please check back soon!")
    elif not items:
        empty_state("🔎", "No matching products", "Try a different search or clear the filters.")
    else:
        st.caption(f"{len(items)} product{'s' if len(items) != 1 else ''}")
        product_grid(items, s, cat_names)


def product_detail(p, s, cat_names) -> None:
    html_block('<a class="hc-back" href="?page=shop" target="_self">← Back to catalogue</a>')
    imgs = product_images(p)
    left, right = st.columns([1.1, 1], gap="large")
    with left:
        slot = st.container()
        idx = 0
        if len(imgs) > 1:
            idx = st.radio("Photos", list(range(len(imgs))), horizontal=True,
                           format_func=lambda i: f"Photo {i + 1}", key=f"gal_{p['id']}", label_visibility="collapsed")
        with slot:
            if imgs:
                html_block(f'<img class="hc-detail-img" src="{img_src(imgs[idx], 1100)}" alt="{esc(p["name"])}">')
            else:
                html_block('<div class="hc-detail-img"><div class="hc-noimg" style="height:100%;min-height:260px">🏺</div></div>')
    with right:
        ok = bool(p.get("available"))
        desc = esc(p.get("description") or "No description available yet.").replace("\n", "<br>")
        custom = ""
        if (p.get("customization") or "").strip():
            custom = f'<div class="hc-detail-box"><b>✨ Customization</b><br>{esc(p["customization"]).replace(chr(10), "<br>")}</div>'
        html_block(f"""
        <div class="hc-cat">{esc(cat_names.get(p.get("category_id"), "Uncategorized"))}</div>
        <div class="hc-detail-title">{esc(p["name"])}</div>
        <div class="hc-detail-price">{esc(money(p["price"], s["currency"]))}</div>
        <span class="hc-badge {"ok" if ok else "no"}">{"Available" if ok else "Currently unavailable"}</span>
        <div style="margin:18px 0;color:var(--text);line-height:1.7">{desc}</div>
        {custom}
        <a class="hc-btn wa" style="display:block" href="{esc(wa_url(s, p))}" target="_blank" rel="noopener">Order on WhatsApp</a>
        <div style="color:var(--muted);font-size:.8rem;margin-top:10px">WhatsApp opens with your message ready. Just press Send to start your inquiry.</div>
        """)


def customer_view() -> None:
    inject_css(customer=True)
    try:
        with st.spinner("Loading…"):
            settings, cats, products = get_settings(), get_categories(), get_products()
    except Exception as exc:
        st.error("We couldn't load the store right now. Please try again in a moment.")
        with st.expander("Technical details"):
            st.code(str(exc))
        st.info("Store owner: check your Supabase keys in Secrets and that the setup SQL was run.")
        return

    cat_names = {c["id"]: c["name"] for c in cats}
    navbar(settings)
    qp = st.query_params
    pid = qp.get("product")
    if pid:
        match = next((p for p in products if str(p["id"]) == str(pid)), None)
        if match:
            product_detail(match, settings, cat_names)
        else:
            empty_state("🔎", "Product not found", "This product may have been removed.")
            html_block('<p style="text-align:center"><a class="hc-btn" href="?page=shop" target="_self">Browse the catalogue</a></p>')
    elif qp.get("page") == "shop":
        shop_page(products, cats, settings, cat_names)
    else:
        home_page(products, cats, settings, cat_names)
    footer(settings)


# =============================================================================
# 6. ADMIN
# =============================================================================
def admin_login() -> None:
    inject_css(customer=False)
    first_time = not get_admin_hash()
    html_block(f'<div style="max-width:420px;margin:60px auto 0;text-align:center"><div class="hc-section-title" style="font-size:2rem">HOME CRAFTS</div><div style="color:var(--muted);margin-bottom:10px">{"Create your admin password" if first_time else "Admin sign in"}</div></div>')
    _, mid, _ = st.columns([1, 1.2, 1])
    with mid:
        locked_until = st.session_state.get("lock_until", 0)
        if time.time() < locked_until:
            st.error(f"Too many attempts. Try again in {int(locked_until - time.time())} seconds.")
            return
        if first_time:
            with st.form("setup"):
                st.info("First visit: choose a password for the admin dashboard (at least 8 characters).")
                pw1 = st.text_input("New password", type="password")
                pw2 = st.text_input("Repeat password", type="password")
                go = st.form_submit_button("Create password and sign in")
            if go:
                if len(pw1) < 8:
                    st.error("Password must be at least 8 characters.")
                elif pw1 != pw2:
                    st.error("The two passwords do not match.")
                else:
                    set_admin_hash(pw1)
                    st.session_state.update(admin_ok=True, admin_t=time.time(), fails=0)
                    st.rerun()
        else:
            with st.form("login"):
                pw = st.text_input("Password", type="password")
                go = st.form_submit_button("Sign in")
            if go:
                if check_password(pw, get_admin_hash()):
                    st.session_state.update(admin_ok=True, admin_t=time.time(), fails=0)
                    st.rerun()
                fails = st.session_state.get("fails", 0) + 1
                st.session_state["fails"] = fails
                if fails >= 5:
                    st.session_state.update(lock_until=time.time() + 60, fails=0)
                st.error("Incorrect password.")
        st.markdown('<p style="text-align:center"><a href="?" target="_self">← Back to store</a></p>', unsafe_allow_html=True)


def flash(kind: str, msg: str) -> None:
    st.session_state["flash"] = (kind, msg)


def show_flash() -> None:
    item = st.session_state.pop("flash", None)
    if item:
        (st.success if item[0] == "success" else st.error)(item[1])


def admin_dashboard(products, cats, s) -> None:
    st.subheader("Dashboard")
    if "X" in s["whatsapp_number"]:
        st.warning("Your WhatsApp number is still the placeholder. Set it under **Settings** so customers can reach you.")
    avail = sum(1 for p in products if p.get("available"))
    cols = st.columns(4)
    cols[0].metric("Total products", len(products))
    cols[1].metric("Available", avail)
    cols[2].metric("Unavailable", len(products) - avail)
    cols[3].metric("Categories", len(cats))
    st.markdown("##### Recently added")
    if not products:
        st.info("No products yet. Add your first one under **Products**.")
        return
    names = {c["id"]: c["name"] for c in cats}
    st.dataframe([{
        "Product": p["name"], "Category": names.get(p.get("category_id"), "-"),
        "Price": money(p["price"], s["currency"]), "Available": "Yes" if p["available"] else "No",
        "Added": (p.get("created_at") or "")[:10],
    } for p in products[:5]], hide_index=True)


def product_editor(existing: dict | None, s: dict) -> None:
    """Shared Add / Edit form with live preview."""
    mode = "edit" if existing else "add"
    pid = existing["id"] if existing else "new"
    nonce = st.session_state.get("nonce", 0)
    key = lambda n: f"{mode}_{pid}_{n}_{nonce}"
    ex = existing or {}
    cats = get_categories()
    cat_names = {c["id"]: c["name"] for c in cats}
    cat_ids = [None] + [c["id"] for c in cats]

    name = st.text_input("Product name *", value=ex.get("name", ""), max_chars=120, key=key("name"))
    c1, c2 = st.columns(2)
    price = c1.number_input(f"Price ({s['currency']}) *", min_value=0.0, step=50.0,
                            value=float(ex.get("price") or 0), key=key("price"))
    cat = c2.selectbox("Category", cat_ids,
                       index=cat_ids.index(ex.get("category_id")) if ex.get("category_id") in cat_ids else 0,
                       format_func=lambda i: "— No category —" if i is None else cat_names[i], key=key("cat"))
    description = st.text_area("Description", value=ex.get("description") or "", height=130, max_chars=3000, key=key("desc"))
    customization = st.text_area("Customization information", value=ex.get("customization") or "", height=80,
                                 max_chars=1000, placeholder="e.g. Add any name or message. Delivery in 3-5 days.", key=key("cust"))
    t1, t2, t3 = st.columns(3)
    available = t1.toggle("Available", value=bool(ex.get("available", True)), key=key("avail"))
    featured = t2.toggle("Featured", value=bool(ex.get("featured", False)), key=key("feat"))
    best = t3.toggle("Best seller", value=bool(ex.get("best_seller", False)), key=key("best"))

    if ex.get("main_image") and img_url(ex["main_image"]):
        st.caption("Current main image")
        st.image(img_url(ex["main_image"]), width=140)
    main_file = st.file_uploader("Main image (JPG/PNG/WEBP, max 5 MB)" + (" - upload to replace" if existing else ""),
                                 type=ALLOWED_IMAGE_TYPES, key=key("main"))
    extras_now = list(ex.get("extra_images") or [])
    remove = []
    if extras_now:
        st.caption("Current additional images")
        thumbs = st.columns(min(len(extras_now), 5))
        for i, ref in enumerate(extras_now):
            data = img_url(ref)
            if data:
                thumbs[i % len(thumbs)].image(data, width=90, caption=f"Image {i + 1}")
        remove = st.multiselect("Remove additional images", extras_now,
                                format_func=lambda r: f"Image {extras_now.index(r) + 1}", key=key("rm"))
    extra_files = st.file_uploader("Additional images (you can select several)", type=ALLOWED_IMAGE_TYPES,
                                   accept_multiple_files=True, key=key("extra"))

    st.markdown("##### Preview")
    prev = {"id": None, "name": name or "Product name", "price": price, "description": description,
            "available": available, "category_id": cat, "main_image": ex.get("main_image"), "extra_images": []}
    try:
        if main_file:
            prev["main_image"] = preview_uri(main_file)
    except ValueError as err:
        st.error(str(err))
    pc, _ = st.columns([1, 2])
    with pc:
        html_block('<div style="max-width:260px">' + product_card(prev, s, cat_names, preview=True) + "</div>")

    if st.button("💾 Save changes" if existing else "🚀 Publish product", type="primary", key=key("save")):
        if not name.strip():
            st.error("Please enter a product name.")
            return
        if price <= 0:
            st.error("Please enter a price greater than zero.")
            return
        try:
            with st.spinner("Saving…"):
                main_ref, old_main = ex.get("main_image"), None
                if main_file:
                    old_main, main_ref = main_ref, save_image(main_file, "products")
                kept = [r for r in extras_now if r not in remove]
                new_extra = [save_image(f, "products") for f in extra_files]
                save_product({
                    "name": name.strip(), "price": price, "description": description.strip(),
                    "customization": customization.strip(), "category_id": cat, "main_image": main_ref,
                    "extra_images": kept + new_extra, "available": available, "featured": featured,
                    "best_seller": best}, existing["id"] if existing else None)
                delete_images(remove + ([old_main] if old_main else []))
        except ValueError as err:
            st.error(str(err))
            return
        except Exception as err:
            st.error(friendly_error(err))
            return
        flash("success", f"✅ '{name.strip()}' was {'updated' if existing else 'published'} successfully.")
        st.session_state["nonce"] = nonce + 1
        st.session_state.pop("edit_id", None)
        st.rerun()


def admin_products(products, cats, s) -> None:
    st.subheader("Products")
    cat_names = {c["id"]: c["name"] for c in cats}
    tab_list, tab_add = st.tabs(["Product list", "➕ Add new product"])
    with tab_add:
        product_editor(None, s)
    with tab_list:
        editing = next((p for p in products if p["id"] == st.session_state.get("edit_id")), None)
        if editing:
            st.markdown(f"#### Editing: {editing['name']}")
            product_editor(editing, s)
            if st.button("Cancel editing"):
                st.session_state.pop("edit_id", None)
                st.rerun()
            st.divider()
        q = st.text_input("Search products", key="admin_q", placeholder="Search by name…")
        shown = [p for p in products if q.lower() in p["name"].lower()]
        if not products:
            st.info("No products yet. Use the **Add new product** tab.")
        elif not shown:
            st.info("No products match your search.")
        for p in shown:
            c = st.columns([1, 4, 2, 1, 1])
            data = img_url(p.get("main_image"))
            if data:
                c[0].image(data, width=64)
            else:
                c[0].markdown("🏺")
            tags = " ".join(t for t, on in (("⭐ Featured", p.get("featured")), ("🔥 Best seller", p.get("best_seller"))) if on)
            c[1].markdown(f"**{p['name']}**  \n{cat_names.get(p.get('category_id'), 'Uncategorized')} {tags}")
            c[2].markdown(f"{money(p['price'], s['currency'])}  \n{'🟢 Available' if p['available'] else '⚪ Unavailable'}")
            if c[3].button("Edit", key=f"e_{p['id']}"):
                st.session_state["edit_id"] = p["id"]
                st.rerun()
            if c[4].button("Delete", key=f"d_{p['id']}"):
                st.session_state["del_id"] = p["id"]
                st.rerun()
            if st.session_state.get("del_id") == p["id"]:
                st.warning(f"Delete **{p['name']}** permanently? This cannot be undone.")
                y, n, _ = st.columns([1, 1, 4])
                if y.button("Yes, delete", type="primary", key=f"y_{p['id']}"):
                    try:
                        delete_product(p["id"])
                        delete_images([p.get("main_image")] + list(p.get("extra_images") or []))
                        flash("success", f"🗑️ '{p['name']}' was deleted.")
                    except Exception as err:
                        flash("error", friendly_error(err))
                    st.session_state.pop("del_id", None)
                    st.rerun()
                if n.button("Cancel", key=f"n_{p['id']}"):
                    st.session_state.pop("del_id", None)
                    st.rerun()


def admin_categories(products, cats) -> None:
    st.subheader("Categories")
    with st.form("add_cat", clear_on_submit=True):
        new = st.text_input("New category name", max_chars=60)
        if st.form_submit_button("Add category"):
            if not new.strip():
                st.error("Please enter a category name.")
            else:
                try:
                    add_category(new.strip())
                    flash("success", f"✅ Category '{new.strip()}' created.")
                    st.rerun()
                except Exception as err:
                    st.error(friendly_error(err))
    if not cats:
        st.info("No categories yet. Create your first one above.")
        return
    st.markdown("##### Rename or delete")
    for c in cats:
        count = sum(1 for p in products if p.get("category_id") == c["id"])
        col = st.columns([3, 1, 1])
        val = col[0].text_input(f"{count} product(s)", value=c["name"], key=f"cn_{c['id']}", max_chars=60)
        col[1].write("")
        if col[1].button("Save", key=f"cs_{c['id']}"):
            if not val.strip():
                st.error("Category name cannot be empty.")
            else:
                try:
                    rename_category(c["id"], val.strip())
                    flash("success", "✅ Category renamed.")
                    st.rerun()
                except Exception as err:
                    st.error(friendly_error(err))
        col[2].write("")
        if col[2].button("Delete", key=f"cd_{c['id']}"):
            st.session_state["del_cat"] = c["id"]
            st.rerun()
        if st.session_state.get("del_cat") == c["id"]:
            st.warning(f"Delete category **{c['name']}**? Its {count} product(s) will become uncategorized.")
            y, n, _ = st.columns([1, 1, 4])
            if y.button("Yes, delete", type="primary", key=f"cy_{c['id']}"):
                try:
                    delete_category(c["id"])
                    flash("success", "🗑️ Category deleted.")
                except Exception as err:
                    flash("error", friendly_error(err))
                st.session_state.pop("del_cat", None)
                st.rerun()
            if n.button("Cancel", key=f"cx_{c['id']}"):
                st.session_state.pop("del_cat", None)
                st.rerun()

    if products:
        st.markdown("##### Assign products to a category")
        names = {c["id"]: c["name"] for c in cats}
        chosen = st.multiselect("Products", [p["id"] for p in products],
                                format_func=lambda i: next(p["name"] for p in products if p["id"] == i), key="assign_p")
        target = st.selectbox("Move to", [None] + list(names),
                              format_func=lambda i: "— No category —" if i is None else names[i], key="assign_c")
        if st.button("Apply", key="assign_go"):
            if not chosen:
                st.error("Select at least one product.")
            else:
                try:
                    move_products(chosen, target)
                    flash("success", f"✅ {len(chosen)} product(s) updated.")
                    st.rerun()
                except Exception as err:
                    st.error(friendly_error(err))


def admin_homepage(products, s) -> None:
    st.subheader("Homepage")
    with st.form("home_form"):
        heading = st.text_input("Main heading", value=s["hero_heading"], max_chars=100)
        intro = st.text_area("Introduction text", value=s["hero_intro"], max_chars=400)
        promo = st.text_input("Promotional message (shown at the top of every page; leave empty to hide)",
                              value=s["promo_message"], max_chars=140)
        if s["hero_image_url"] and img_url(s["hero_image_url"]):
            st.caption("Current hero banner")
            st.image(img_url(s["hero_image_url"]), width=260)
        hero_file = st.file_uploader("Upload / replace hero banner", type=ALLOWED_IMAGE_TYPES)
        ids = [p["id"] for p in products]
        label = lambda i: next(p["name"] for p in products if p["id"] == i)
        feat = st.multiselect("Featured products", ids, default=[p["id"] for p in products if p.get("featured")], format_func=label)
        best = st.multiselect("Best-selling products", ids, default=[p["id"] for p in products if p.get("best_seller")], format_func=label)
        go = st.form_submit_button("Save homepage", type="primary")
    if go:
        if not heading.strip():
            st.error("The heading cannot be empty.")
            return
        try:
            with st.spinner("Saving…"):
                vals = {"hero_heading": heading.strip(), "hero_intro": intro.strip(), "promo_message": promo.strip()}
                if hero_file:
                    new_ref = save_image(hero_file, "site")
                    delete_images([s["hero_image_url"]])
                    vals["hero_image_url"] = new_ref
                save_settings(vals)
                for p in products:
                    wf, wb = p["id"] in feat, p["id"] in best
                    if wf != bool(p.get("featured")) or wb != bool(p.get("best_seller")):
                        set_flags(p["id"], wf, wb)
            flash("success", "✅ Homepage updated.")
            st.rerun()
        except ValueError as err:
            st.error(str(err))
        except PermissionError:
            raise
        except Exception as err:
            st.error(friendly_error(err))


def admin_settings(s) -> None:
    st.subheader("Store settings")
    with st.form("settings_form"):
        biz = st.text_input("Business name", value=s["business_name"], max_chars=60)
        wa = st.text_input("WhatsApp number (with country code, e.g. 923001234567)", value=s["whatsapp_number"])
        currency = st.text_input("Currency symbol", value=s["currency"], max_chars=8)
        desc = st.text_area("Business description", value=s["business_description"], max_chars=500)
        c1, c2 = st.columns(2)
        phone = c1.text_input("Contact phone", value=s["contact_phone"])
        email = c2.text_input("Contact email", value=s["contact_email"])
        addr = st.text_input("Address", value=s["contact_address"])
        i1, i2, i3 = st.columns(3)
        ig = i1.text_input("Instagram URL", value=s["instagram"])
        fb = i2.text_input("Facebook URL", value=s["facebook"])
        tk = i3.text_input("TikTok URL", value=s["tiktok"])
        if s["logo_url"] and img_url(s["logo_url"]):
            st.caption("Current logo")
            st.image(img_url(s["logo_url"]), width=120)
        logo = st.file_uploader("Upload / replace logo", type=ALLOWED_IMAGE_TYPES)
        go = st.form_submit_button("Save settings", type="primary")
    if go:
        number = normalize_phone(wa)
        if not biz.strip():
            st.error("Business name cannot be empty.")
        elif not number:
            st.error("Please enter a valid WhatsApp number, e.g. 923001234567.")
        elif not currency.strip():
            st.error("Currency cannot be empty.")
        elif any(u.strip() and not safe_url(u) for u in (ig, fb, tk)):
            st.error("Social links must start with http:// or https://")
        else:
            try:
                with st.spinner("Saving…"):
                    vals = {"business_name": biz.strip(), "whatsapp_number": number, "currency": currency.strip(),
                            "business_description": desc.strip(), "contact_phone": phone.strip(),
                            "contact_email": email.strip(), "contact_address": addr.strip(),
                            "instagram": ig.strip(), "facebook": fb.strip(), "tiktok": tk.strip()}
                    if logo:
                        new_ref = save_image(logo, "site")
                        delete_images([s["logo_url"]])
                        vals["logo_url"] = new_ref
                    save_settings(vals)
                flash("success", "✅ Settings saved.")
                st.rerun()
            except ValueError as err:
                st.error(str(err))
            except PermissionError:
                raise
            except Exception as err:
                st.error(friendly_error(err))

    st.markdown("##### Change admin password")
    with st.form("pw_form", clear_on_submit=True):
        old = st.text_input("Current password", type="password")
        new1 = st.text_input("New password (min. 8 characters)", type="password")
        new2 = st.text_input("Repeat new password", type="password")
        change = st.form_submit_button("Change password")
    if change:
        if not check_password(old, get_admin_hash()):
            st.error("Current password is incorrect.")
        elif len(new1) < 8 or new1 != new2:
            st.error("New passwords must match and be at least 8 characters.")
        else:
            set_admin_hash(new1)
            st.success("Password changed.")


def admin_view() -> None:
    inject_css(customer=False)
    if not admin_logged_in():
        admin_login()
        return
    s, cats, products = get_settings(), get_categories(), get_products()
    with st.sidebar:
        st.markdown(f"### {s['business_name']}")
        st.caption("Admin dashboard")
        section = st.radio("Menu", ["📊 Dashboard", "🛍️ Products", "🗂️ Categories", "🏠 Homepage", "⚙️ Settings"],
                           label_visibility="collapsed", key="admin_section")
        st.divider()
        st.markdown('<a href="?" target="_self">🌐 View store</a>', unsafe_allow_html=True)
        if st.button("Sign out"):
            st.session_state.clear()
            st.rerun()
    show_flash()
    try:
        if section.endswith("Dashboard"):
            admin_dashboard(products, cats, s)
        elif section.endswith("Products"):
            admin_products(products, cats, s)
        elif section.endswith("Categories"):
            admin_categories(products, cats)
        elif section.endswith("Homepage"):
            admin_homepage(products, s)
        else:
            admin_settings(s)
    except PermissionError:
        st.warning("Your session expired. Please sign in again.")
        st.rerun()


# =============================================================================
# 7. ENTRY POINT
# =============================================================================
def main() -> None:
    missing = [k for k, v in (("SUPABASE_URL", SUPABASE_URL), ("SUPABASE_KEY", SUPABASE_KEY)) if not v]
    if missing:
        inject_css(customer=False)
        st.title("HOME CRAFTS: setup baqi hai")
        st.warning("Ye Secrets abhi set nahi hue: " + ", ".join(missing))
        st.info("Streamlit Cloud: App -> Settings -> Secrets mein SUPABASE_URL aur SUPABASE_KEY paste karein. "
                "Computer par chalane ke liye `.streamlit/secrets.toml` file banayein (README dekhein).")
        return
    if st.query_params.get("page") == "admin":
        admin_view()
    else:
        customer_view()


main()
