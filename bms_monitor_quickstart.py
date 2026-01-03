"""
BMS モニタリングシステム - クイックスタートガイド
5分で始められるセットアップ手順
"""

import subprocess
import sys
from pathlib import Path


def print_header(text):
    print("\n" + "=" * 60)
    print(f"  {text}")
    print("=" * 60 + "\n")


def print_step(num, text):
    print(f"【ステップ {num}】 {text}")
    print("-" * 60)


def main():
    print_header("BMS モニタリングシステム - クイックスタート")
    
    # ステップ 1: 依存パッケージ確認
    print_step(1, "依存パッケージのインストール")
    
    print("必要なパッケージをインストールしています...")
    print()
    
    packages_to_install = [
        'pyserial>=3.5',
        'matplotlib>=3.8.0',
        'pandas>=2.0.0',
        'numpy>=1.20.0',
        'pillow>=10.0.0'
    ]
    
    for package in packages_to_install:
        print(f"  インストール中: {package}")
        subprocess.check_call(
            [sys.executable, '-m', 'pip', 'install', package, '--quiet']
        )
    
    print("\n✓ すべてのパッケージがインストールされました")
    print()
    
    # ステップ 2: 環境チェック
    print_step(2, "環境チェック")
    
    print("セットアップチェックを実行しています...")
    result = subprocess.run(
        [sys.executable, 'bms_monitor_setup_check.py'],
        capture_output=False
    )
    
    if result.returncode != 0:
        print("\n❌ セットアップチェックが失敗しました")
        return False
    
    print()
    
    # ステップ 3: テスト実行
    print_step(3, "機能テスト")
    
    print("シミュレーターモードでテストを実行しています...")
    print("(これには数秒かかります)")
    print()
    
    result = subprocess.run(
        [sys.executable, 'bms_monitor_test.py'],
        capture_output=False
    )
    
    if result.returncode != 0:
        print("\n❌ テストが失敗しました")
        return False
    
    print()
    
    # ステップ 4: 起動手順
    print_step(4, "アプリケーション起動")
    
    print("""
【シミュレーターモード（推奨：まずはこれをテスト）】

  python bms_monitor_simulator.py

  → リアルデバイスなしでアプリケーションをテストできます
  → グラフやログ記録機能を確認できます


【本番モード（実デバイス接続）】

  python bms_monitor_main.py

  → USB デバイスに接続します
  → 設定タブで COM ポートを確認してください
  → デフォルト: COM3, 9600 bps, スレーブID: 1


初期設定手順:
  1. アプリケーション起動
  2. 「設定」タブを開く
  3. COM ポート、ボーレート、スレーブID を確認
  4. 「設定を保存」をクリック
  5. 「リアルタイム監視」タブで「接続」をクリック
    """)
    
    print()
    print_header("セットアップ完了！")
    
    print("""
✓ インストール完了
✓ 環境チェック合格
✓ 機能テスト合格

次のステップ:

1. ドキュメント参照
   → BMS_MONITOR_README.md

2. シミュレーターでテスト
   → python bms_monitor_simulator.py

3. 実デバイス接続
   → python bms_monitor_main.py
   → 設定タブで COM ポート確認
   → 接続をクリック

トラブルが発生した場合:
  → BMS_MONITOR_README.md のトラブルシューティング参照
  → コンソール出力でエラーメッセージを確認
    """)
    
    return True


if __name__ == "__main__":
    try:
        success = main()
        sys.exit(0 if success else 1)
    except Exception as e:
        print(f"\n❌ エラーが発生しました: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
