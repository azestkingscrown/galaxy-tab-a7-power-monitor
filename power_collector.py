#!/usr/bin/env python3
"""
Galaxy Tab A7 Chroot Ubuntu 전력 모니터링 데몬
- 1분마다 배터리 sysfs 값을 읽어 CSV로 저장합니다.
- 충전 중: current_ma 양수(+), 방전 중: 음수(-)
"""

import time
import os
import sys
from datetime import datetime

# Galaxy Tab A7 sysfs 경로 자동 탐색
POSSIBLE_PATHS = [
    "/sys/class/power_supply/battery",
    "/sys/class/power_supply/sec-battery",
    "/sys/class/power_supply/BAT0",
]

BAT_PATH = None
for p in POSSIBLE_PATHS:
    if os.path.isdir(p):
        BAT_PATH = p
        break

LOG_FILE = os.path.expanduser("~/power_log.csv")

print(f"✅ 배터리 경로: {BAT_PATH or '❌ 찾을 수 없음'}")
print(f"📝 로그 파일  : {LOG_FILE}")

if not BAT_PATH:
    print("❌ 배터리 경로를 찾지 못했습니다. /sys/class/power_supply/ 를 확인하세요.")
    sys.exit(1)


def read_int(filename):
    """sysfs 파일에서 정수 값을 읽어 반환. 실패 시 None 반환."""
    path = os.path.join(BAT_PATH, filename)
    try:
        with open(path, "r") as f:
            return int(f.read().strip())
    except Exception as e:
        print(f"  [WARN] {path} 읽기 실패: {e}")
        return None


def read_str(filename):
    """sysfs 파일에서 문자열 값을 읽어 반환."""
    path = os.path.join(BAT_PATH, filename)
    try:
        with open(path, "r") as f:
            return f.read().strip()
    except Exception as e:
        print(f"  [WARN] {path} 읽기 실패: {e}")
        return "Unknown"


# CSV 헤더 초기화
if not os.path.exists(LOG_FILE) or os.path.getsize(LOG_FILE) == 0:
    with open(LOG_FILE, "w") as f:
        f.write("timestamp,status,capacity_pct,voltage_v,current_ma,power_w\n")

print("🔄 1분 간격으로 전력 데이터 수집 중... (Ctrl+C로 종료)\n")

while True:
    try:
        # 1. 배터리 상태 (Charging / Discharging / Full)
        status = read_str("status")

        # 2. 배터리 잔량 (%)
        cap = read_int("capacity")
        if cap is None:
            cap = 0

        # 3. 전압 (uV 단위 → V 변환)
        voltage_raw = read_int("voltage_now")
        if voltage_raw is None:
            voltage_v = 0.0
        elif voltage_raw > 100000:   # uV 단위
            voltage_v = voltage_raw / 1_000_000.0
        else:                        # mV 단위
            voltage_v = voltage_raw / 1_000.0

        # 4. 전류 (uA 단위 → mA 변환, 부호 보존)
        #    삼성 커널: 방전 시 음수(-), 충전 시 양수(+)
        current_raw = read_int("current_now")
        if current_raw is None:
            current_ma = 0.0
        elif abs(current_raw) > 100000:  # uA 단위
            current_ma = current_raw / 1_000.0
        else:                             # mA 단위
            current_ma = float(current_raw)

        # 5. 소비 전력 (W) = 전압 × |전류| (항상 양수)
        power_w = voltage_v * (abs(current_ma) / 1_000.0)

        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        # ── 이상값(글리치) 필터 ──────────────────────────────
        # Galaxy Tab A7 물리 한계: 최대 충전 15W, 방전 최대 ~10W
        # 30W 또는 전류 5000mA 초과 시 커널 글리치로 간주하고 무시
        MAX_POWER_W   = 30.0
        MAX_CURRENT_MA = 5000.0
        if power_w > MAX_POWER_W or abs(current_ma) > MAX_CURRENT_MA:
            print(f"[{now}] ⚠️  글리치 감지 → SKIP "
                  f"(current={current_ma:+.1f}mA, power={power_w:.1f}W)")
            time.sleep(60)
            continue
        # ────────────────────────────────────────────────────

        line = f"{now},{status},{cap},{voltage_v:.3f},{current_ma:.1f},{power_w:.3f}"

        with open(LOG_FILE, "a") as f:
            f.write(line + "\n")

        print(f"[{now}] {status:12s} | 🔋{cap}% | {voltage_v:.3f}V | {current_ma:+.1f}mA | {power_w:.3f}W")

    except Exception as e:
        print(f"[ERROR] {e}")

    time.sleep(60)
