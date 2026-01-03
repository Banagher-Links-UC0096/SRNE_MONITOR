"""
BMS CSV ログ記録モジュール
バッテリーデータを CSV ファイルに記録
"""

import csv
from pathlib import Path
from typing import List
from bms_modbus_controller import BMSData


class CSVLogger:
    """BMS データの CSV ログ記録"""
    
    def __init__(self, log_file_path: str):
        """
        Parameters:
            log_file_path: ログファイルのパス
        """
        self.log_file_path = Path(log_file_path)
        self.file_handle = None
        self.csv_writer = None
        self.is_header_written = False
        
        # ファイルを開く
        self._open_file()
        
    def _open_file(self):
        """ログファイルをオープン"""
        try:
            # ファイルが存在しなければ作成
            self.log_file_path.parent.mkdir(parents=True, exist_ok=True)
            
            # 追加モードでオープン
            self.file_handle = open(
                self.log_file_path,
                'a',
                newline='',
                encoding='utf-8'
            )
            self.csv_writer = csv.writer(self.file_handle)
            
            # ファイルが空かチェック
            if self.log_file_path.stat().st_size == 0:
                self._write_header()
            
            print(f"ログファイルオープン: {self.log_file_path}")
            
        except Exception as e:
            print(f"ログファイルオープンエラー: {e}")
            
    def _write_header(self):
        """CSVヘッダーを書き込む"""
        try:
            headers = [
                'Timestamp',
                'Pack Voltage (V)',
                'Current (A)',
                'SOC (%)',
                'SOH (%)',
                'Cell Voltages (V)',
                'Temperatures (°C)'
            ]
            self.csv_writer.writerow(headers)
            self.file_handle.flush()
            self.is_header_written = True
            
        except Exception as e:
            print(f"ヘッダー書き込みエラー: {e}")
            
    def log_data(self, data: BMSData):
        """バッテリーデータをログに記録"""
        if not self.csv_writer:
            return
            
        try:
            # セル電圧を文字列に変換
            cell_voltages_str = ', '.join([f"{v:.3f}" for v in data.cell_voltages])
            
            # 温度を文字列に変換
            temperatures_str = ', '.join([f"{t:.1f}" for t in data.temperatures])
            
            # 1行を書き込む
            row = [
                data.timestamp,
                f"{data.pack_voltage:.2f}",
                f"{data.current:.2f}",
                f"{data.soc}" if data.soc is not None else "N/A",
                f"{data.soh}" if data.soh is not None else "N/A",
                cell_voltages_str,
                temperatures_str
            ]
            
            self.csv_writer.writerow(row)
            self.file_handle.flush()
            
        except Exception as e:
            print(f"データ記録エラー: {e}")
            
    def close(self):
        """ログファイルをクローズ"""
        try:
            if self.file_handle:
                self.file_handle.close()
                print(f"ログファイルをクローズしました: {self.log_file_path}")
                
        except Exception as e:
            print(f"ファイルクローズエラー: {e}")
            
    def __del__(self):
        """デストラクタ"""
        self.close()
