#!/usr/bin/env python3
"""
Galaxy Tab A7 전력 소비 대시보드 백엔드 (Flask API + SvelteKit 정적 서빙)
"""

import base64
import hashlib
import os
import re
from flask import Flask, jsonify, request, send_from_directory
import pandas as pd

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
FRONTEND_BUILD_DIR = os.path.join(BASE_DIR, "frontend", "build")

app = Flask(__name__, static_folder=FRONTEND_BUILD_DIR, static_url_path="")
LOG_FILE = os.path.expanduser("~/power_log.csv")


def _compute_inline_script_hashes():
    index_path = os.path.join(FRONTEND_BUILD_DIR, "index.html")
    if not os.path.isfile(index_path):
        return []
    with open(index_path, "r", encoding="utf-8") as f:
        html = f.read()
    hashes = []
    for script_body in re.findall(r"<script>(.*?)</script>", html, flags=re.DOTALL):
        digest = hashlib.sha256(script_body.encode("utf-8")).digest()
        b64 = base64.b64encode(digest).decode("ascii")
        hashes.append(f"'sha256-{b64}'")
    return hashes


_SCRIPT_HASHES = _compute_inline_script_hashes()
_SCRIPT_SRC = " ".join(["'self'", *_SCRIPT_HASHES])
_CSP_HEADER = "; ".join([
    "default-src 'none'",
    "base-uri 'self'",
    "form-action 'self'",
    "frame-ancestors 'none'",
    "object-src 'none'",
    f"script-src {_SCRIPT_SRC}",
    "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com",
    "font-src 'self' https://fonts.gstatic.com",
    "connect-src 'self'",
    "img-src 'self' data:",
])


_CACHE = {"key": None, "payload": None}


@app.after_request
def add_security_headers(response):
    response.headers["Content-Security-Policy"] = _CSP_HEADER
    response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Cross-Origin-Opener-Policy"] = "same-origin"
    response.headers["Cross-Origin-Resource-Policy"] = "same-origin"
    response.headers["Permissions-Policy"] = "geolocation=(), microphone=(), camera=()"
    if response.status_code == 200 and request.path.startswith("/_app/immutable/"):
        response.headers["Cache-Control"] = "public, max-age=31536000, immutable"
    return response


@app.route("/")
def index():
    return send_from_directory(FRONTEND_BUILD_DIR, "index.html")


@app.route("/<path:path>")
def serve_spa(path):
    target = os.path.join(FRONTEND_BUILD_DIR, path)
    if os.path.isfile(target):
        return send_from_directory(FRONTEND_BUILD_DIR, path)
    return send_from_directory(FRONTEND_BUILD_DIR, "index.html")


@app.route("/api/data")
def get_data():
    if not os.path.exists(LOG_FILE) or os.path.getsize(LOG_FILE) == 0:
        return jsonify({
            "last_update": "로그 파일 없음",
            "today_wh": 0,
            "month_kwh": 0,
            "month_cost": 0,
            "now_power": 0,
            "now_battery": 0,
            "now_status": "Unknown",
            "now_voltage": 0,
            "now_current_ma": 0,
            "daily_labels": [],
            "daily_values": [],
            "rt_labels": [],
            "rt_values": [],
        })

    try:
        st = os.stat(LOG_FILE)
        cache_key = (st.st_mtime_ns, st.st_size)
        if _CACHE["key"] == cache_key and _CACHE["payload"] is not None:
            return jsonify(_CACHE["payload"])

        df = pd.read_csv(LOG_FILE)

        # ── 이상값(글리치) 전체 필터 ──────────────────────────────
        # Tab A7 물리 한계 30W 초과 샘플은 커널 글리치로 간주
        df = df[df["power_w"] <= 30.0]
        # ──────────────────────────────────────────────────

        if df.empty:
            return jsonify({"error": "유효한 데이터가 없습니다."}), 500

        wh = df["power_w"] / 60.0
        ts_str = df["timestamp"].astype(str)

        # 최근 상태
        latest = df.iloc[-1]
        now_power = float(latest["power_w"])
        now_battery = int(latest["capacity_pct"])
        now_status = str(latest["status"]) if "status" in latest else "Unknown"
        now_voltage = float(latest["voltage_v"]) if "voltage_v" in latest else 0.0
        now_current_ma = float(latest["current_ma"]) if "current_ma" in latest else 0.0
        last_update = str(ts_str.iloc[-1])

        # 오늘 / 이번 달 사용량 (문자열 prefix 비교로 고속 집계)
        now_ts = pd.Timestamp.now()
        today_str = now_ts.strftime("%Y-%m-%d")
        month_str = now_ts.strftime("%Y-%m")

        today_wh = float(wh[ts_str.str.startswith(today_str)].sum())
        month_kwh = float(wh[ts_str.str.startswith(month_str)].sum() / 1000.0)
        month_cost = month_kwh * 120.0  # kWh 당 120원 계산

        # 최근 7일 일별 데이터 (날짜 문자열 기준 groupby)
        day_series = wh.groupby(ts_str.str.slice(0, 10)).sum().tail(7)
        daily_labels = [d[5:].replace("-", "/") for d in day_series.index]
        daily_values = [round(float(v), 1) for v in day_series.values]

        # 최근 실시간 그래프 (글리치 이미 필터된 상태)
        rt_df = df.tail(144)  # 최근 144개 포인트
        rt_labels = [str(t)[11:16] for t in rt_df["timestamp"].values]
        rt_values = [round(float(v), 2) for v in rt_df["power_w"].values]

        payload = {
            "last_update": last_update,
            "today_wh": today_wh,
            "month_kwh": month_kwh,
            "month_cost": month_cost,
            "now_power": now_power,
            "now_battery": now_battery,
            "now_status": now_status,
            "now_voltage": now_voltage,
            "now_current_ma": now_current_ma,
            "daily_labels": daily_labels,
            "daily_values": daily_values,
            "rt_labels": rt_labels,
            "rt_values": rt_values,
        }
        _CACHE["key"] = cache_key
        _CACHE["payload"] = payload
        return jsonify(payload)
    except Exception as e:
        return jsonify({"error": str(e)}), 500


if __name__ == "__main__":
    print("🚀 웹 대시보드 서버 시작: http://0.0.0.0:5000")
    app.run(host="0.0.0.0", port=5000, debug=False)
