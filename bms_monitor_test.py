"""
BMS モニタリング - シミュレーターモード自動テスト
GUI をバックグラウンドで実行してデータ取得をテスト
"""

import tkinter as tk
from bms_monitor_simulator import BMSMonitorSimulator
import threading
import time


def test_simulator():
    """シミュレーターの自動テスト"""
    
    root = tk.Tk()
    root.withdraw()  # ウィンドウを非表示
    
    app = BMSMonitorSimulator(root)
    
    print("▶ シミュレーターテスト開始")
    print()
    
    # デバイス接続テスト
    print("【テスト 1】デバイス接続テスト")
    if app.bms_controller.connect():
        print("✓ シミュレーターに接続しました")
    else:
        print("❌ 接続に失敗しました")
        return False
    
    print()
    
    # データ読み込みテスト
    print("【テスト 2】データ読み込みテスト")
    
    for i in range(1, 6):
        data = app.bms_controller.read_battery_data()
        if data:
            print(f"  サンプル {i}:")
            print(f"    パック電圧: {data.pack_voltage:.2f} V")
            print(f"    電流: {data.current:.2f} A")
            print(f"    SOC: {data.soc:.1f} %")
            print(f"    SOH: {data.soh:.1f} %")
            print(f"    セル数: {len(data.cell_voltages)}")
            print(f"    温度センサ数: {len(data.temperatures)}")
        else:
            print(f"  サンプル {i}: ❌ データ読み込み失敗")
            return False
        
        time.sleep(0.1)
    
    print()
    
    # CSV ログテスト
    print("【テスト 3】CSV ログ記録テスト")
    from pathlib import Path
    from bms_logger import CSVLogger
    
    log_dir = Path(r"C:\Users\papa\Documents\python\bms_logs")
    log_file = log_dir / "test_log.csv"
    
    try:
        logger = CSVLogger(str(log_file))
        
        for i in range(3):
            data = app.bms_controller.read_battery_data()
            logger.log_data(data)
        
        logger.close()
        
        if log_file.exists():
            file_size = log_file.stat().st_size
            print(f"✓ ログファイルを作成しました")
            print(f"  ファイルパス: {log_file}")
            print(f"  ファイルサイズ: {file_size} bytes")
        else:
            print("❌ ログファイルが作成されませんでした")
            return False
            
    except Exception as e:
        print(f"❌ ログ記録エラー: {e}")
        return False
    
    print()
    
    # 切断テスト
    print("【テスト 4】デバイス切断テスト")
    app.bms_controller.disconnect()
    print("✓ デバイスから切断しました")
    
    print()
    
    root.destroy()
    
    print("=" * 60)
    print("✓ すべてのテストが成功しました！")
    print("=" * 60)
    print()
    print("GUIアプリケーションは以下のコマンドで起動できます:")
    print()
    print("【本番モード】")
    print("  python bms_monitor_main.py")
    print()
    print("【シミュレーターモード】")
    print("  python bms_monitor_simulator.py")
    print()
    
    return True


if __name__ == "__main__":
    import sys
    
    try:
        success = test_simulator()
        sys.exit(0 if success else 1)
    except Exception as e:
        print(f"❌ テストエラー: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
