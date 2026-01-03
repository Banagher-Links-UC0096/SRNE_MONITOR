"""
BMS モニタリングシステム - インストール&テストガイド
"""

import sys
import subprocess
from pathlib import Path


def check_python_version():
    """Python バージョン確認"""
    if sys.version_info < (3, 8):
        print("❌ Python 3.8 以上が必要です")
        return False
    print(f"✓ Python {sys.version_info.major}.{sys.version_info.minor}")
    return True


def check_packages():
    """必須パッケージ確認"""
    required_packages = [
        'tkinter',
        'matplotlib',
        'pandas',
        'serial',  # pyserial
        'PIL'  # pillow
    ]
    
    missing_packages = []
    
    for package in required_packages:
        try:
            if package == 'serial':
                import serial
            elif package == 'PIL':
                from PIL import Image
            else:
                __import__(package)
            print(f"✓ {package}")
        except ImportError:
            missing_packages.append(package)
            print(f"❌ {package}")
    
    if missing_packages:
        print(f"\n不足しているパッケージをインストール:")
        print(f"  pip install pyserial pillow")
        return False
    
    return True


def check_files():
    """ファイル確認"""
    required_files = [
        'bms_monitor_main.py',
        'bms_monitor_simulator.py',
        'bms_modbus_controller.py',
        'bms_logger.py',
        'bms_monitor_requirements.txt',
        'BMS_MONITOR_README.md'
    ]
    
    missing_files = []
    
    for filename in required_files:
        filepath = Path(__file__).parent / filename
        if filepath.exists():
            print(f"✓ {filename}")
        else:
            missing_files.append(filename)
            print(f"❌ {filename}")
    
    if missing_files:
        print(f"\n不足しているファイル: {', '.join(missing_files)}")
        return False
    
    return True


def check_log_directory():
    """ログディレクトリ確認"""
    log_dir = Path(r"C:\Users\papa\Documents\python\bms_logs")
    
    if not log_dir.exists():
        try:
            log_dir.mkdir(parents=True, exist_ok=True)
            print(f"✓ ログディレクトリを作成しました: {log_dir}")
        except Exception as e:
            print(f"❌ ログディレクトリ作成エラー: {e}")
            return False
    else:
        print(f"✓ ログディレクトリ: {log_dir}")
    
    return True


def run_syntax_check():
    """構文チェック"""
    files_to_check = [
        'bms_monitor_main.py',
        'bms_monitor_simulator.py',
        'bms_modbus_controller.py',
        'bms_logger.py'
    ]
    
    for filename in files_to_check:
        filepath = Path(__file__).parent / filename
        try:
            with open(filepath, 'r', encoding='utf-8') as f:
                compile(f.read(), filename, 'exec')
            print(f"✓ {filename} - OK")
        except SyntaxError as e:
            print(f"❌ {filename} - エラー: {e}")
            return False
    
    return True


def main():
    print("=" * 60)
    print("BMS モニタリングシステム - セットアップチェック")
    print("=" * 60)
    print()
    
    print("【1】Python バージョンチェック")
    if not check_python_version():
        return False
    print()
    
    print("【2】必須パッケージチェック")
    if not check_packages():
        print("\n⚠️  パッケージをインストールしてください:")
        print("  pip install -r bms_monitor_requirements.txt")
        return False
    print()
    
    print("【3】ファイルチェック")
    if not check_files():
        return False
    print()
    
    print("【4】ログディレクトリチェック")
    if not check_log_directory():
        return False
    print()
    
    print("【5】構文チェック")
    if not run_syntax_check():
        return False
    print()
    
    print("=" * 60)
    print("✓ すべてのチェックが完了しました！")
    print("=" * 60)
    print()
    print("使用方法:")
    print()
    print("【本番モード（実際のハードウェア接続）】")
    print("  python bms_monitor_main.py")
    print()
    print("【シミュレーターモード（テスト用）】")
    print("  python bms_monitor_simulator.py")
    print()
    print("詳細は BMS_MONITOR_README.md を参照してください。")
    print()
    
    return True


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
