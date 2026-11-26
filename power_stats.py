#!/usr/bin/env python3
"""
터미널에서 바로 확인하는 전력 소비 요약 스크립트
"""

import os
import sys
import pandas as pd

LOG_FILE = os.path.expanduser("~/power_log.csv")

if not os.path.exists(LOG_FILE) or os.path.getsize(LOG_FILE) == 0:
    print("❌ 수집된 전력 로그가 없습니다. 먼저 power_collector.py를 실행해 주세요.")
    sys.exit(0)

try:
    df = pd.read_csv(LOG_FILE, parse_dates=['timestamp'])
    if df.empty:
        print("❌ 로그 파일에 데이터가 없습니다.")
        sys.exit(0)
    df.set_index('timestamp', inplace=True)
    df['Wh'] = df['power_w'] / 60.0

    print("=" * 45)
    print(" 📊 Galaxy Tab A7 (Chroot) 전력 소비 요약")
    print("=" * 45)

    # 1. 최근 측정 상태
    latest = df.iloc[-1]
    print(f"⏱️  마지막 측정 시간 : {df.index[-1]}")
    print(f"🔋 현재 배터리 잔량 : {latest['capacity_pct']}%")
    print(f"⚡ 현재 소비 전력   : {latest['power_w']:.2f} W ({latest['current_ma']:.1f} mA)")
    print("-" * 45)

    # 2. 오늘 사용량
    today_str = pd.Timestamp.now().strftime("%Y-%m-%d")
    today_df = df[df.index.strftime("%Y-%m-%d") == today_str]
    today_wh = today_df['Wh'].sum() if not today_df.empty else 0
    print(f"📅 오늘 누적 사용량 : {today_wh:.1f} Wh ({today_wh/1000:.3f} kWh)")

    # 3. 이번 달 사용량 및 전기요금
    month_str = pd.Timestamp.now().strftime("%Y-%m")
    month_df = df[df.index.strftime("%Y-%m") == month_str]
    month_kwh = (month_df['Wh'].sum() / 1000.0) if not month_df.empty else 0
    est_cost = month_kwh * 120.0
    print(f"🗓️  이번 달 누적    : {month_kwh:.3f} kWh")
    print(f"💰 예상 전기 요금   : 약 {est_cost:.1f} 원 (120원/kWh 기준)")
    print("-" * 45)

    # 4. 최근 7일 사용량 요약
    daily = df['Wh'].resample('D').sum().tail(7)
    print("[ 최근 7일 일별 사용량 (Wh) ]")
    for date, wh in daily.items():
        print(f" • {date.strftime('%Y-%m-%d (%a)')}: {wh:6.1f} Wh")
    print("=" * 45)

except Exception as e:
    print(f"❌ 데이터 분석 중 오류: {e}")
