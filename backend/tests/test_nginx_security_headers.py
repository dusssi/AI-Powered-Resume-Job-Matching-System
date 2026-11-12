from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[2]
NGINX_CONFIG = REPO_ROOT / "frontend" / "nginx.conf"


def test_nginx_sets_browser_security_headers_on_app_responses():
    config = NGINX_CONFIG.read_text(encoding="utf-8")
    server_block = config.split("server {", 1)[1].split("\n}", 1)[0]

    for header in (
        "Strict-Transport-Security",
        "X-Content-Type-Options",
        "Referrer-Policy",
        "X-Frame-Options",
        "Permissions-Policy",
        "Content-Security-Policy",
    ):
        assert f"add_header {header} " in server_block


def test_nginx_repeats_security_headers_for_cached_static_assets():
    config = NGINX_CONFIG.read_text(encoding="utf-8")
    asset_block = config.split("location ~* \\.", 1)[1].split("\n    }", 1)[0]

    for header in (
        "Strict-Transport-Security",
        "X-Content-Type-Options",
        "Referrer-Policy",
        "X-Frame-Options",
        "Permissions-Policy",
        "Content-Security-Policy",
    ):
        assert f"add_header {header} " in asset_block
