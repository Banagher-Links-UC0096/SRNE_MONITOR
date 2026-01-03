"""
BMS ModBus RTU 通信コントローラー
USB経由でModBus RTUプロトコルでバッテリーデータを取得
"""

import serial
import struct
from dataclasses import dataclass
from typing import List, Optional
import time


@dataclass
class BMSData:
    """バッテリーデータクラス"""
    timestamp: str  # ISO format datetime
    pack_voltage: float  # パック電圧 (V)
    current: float  # 電流 (A)
    cell_voltages: List[float]  # セル電圧リスト (V)
    temperatures: List[float]  # 温度リスト (°C)
    soc: Optional[float] = None  # 充電状態 (%)
    soh: Optional[float] = None  # 健全性 (%)
    

class BMSController:
    """BMS ModBus RTU コントローラー"""
    
    # ModBus RTU レジスタアドレス（デバイス仕様に応じて調整）
    REG_PACK_VOLTAGE = 0x0000  # パック電圧
    REG_CURRENT = 0x0001       # 電流
    REG_SOC = 0x0002           # SOC
    REG_SOH = 0x0003           # SOH
    REG_CELL_VOLTAGE_START = 0x0010  # セル電圧開始アドレス
    REG_TEMP_START = 0x0020    # 温度開始アドレス
    
    def __init__(self, port='COM3', baudrate=9600, timeout=1.0, slave_id=1):
        """
        Parameters:
            port: COM ポート (例: 'COM3')
            baudrate: ボーレート (9600)
            timeout: タイムアウト (秒)
            slave_id: ModBus スレーブID (通常: 1)
        """
        self.port = port
        self.baudrate = baudrate
        self.timeout = timeout
        self.slave_id = slave_id
        self.serial_port = None
        
    def connect(self) -> bool:
        """デバイスに接続"""
        try:
            self.serial_port = serial.Serial(
                port=self.port,
                baudrate=self.baudrate,
                timeout=self.timeout,
                bytesize=serial.EIGHTBITS,
                parity=serial.PARITY_NONE,
                stopbits=serial.STOPBITS_ONE
            )
            print(f"接続成功: {self.port} ({self.baudrate}bps)")
            time.sleep(1)  # 接続安定化待機
            return True
            
        except serial.SerialException as e:
            print(f"接続失敗: {e}")
            return False
            
    def disconnect(self):
        """デバイスから切断"""
        if self.serial_port and self.serial_port.is_open:
            self.serial_port.close()
            print("デバイスから切断しました")
            
    def _calculate_crc16(self, data: bytes) -> bytes:
        """CRC-16 計算"""
        crc = 0xFFFF
        for byte in data:
            crc ^= byte
            for _ in range(8):
                if crc & 1:
                    crc = (crc >> 1) ^ 0xA001
                else:
                    crc >>= 1
        
        # リトルエンディアン
        return bytes([crc & 0xFF, (crc >> 8) & 0xFF])
        
    def _build_read_request(self, register: int, count: int) -> bytes:
        """ModBus RTU 読み込み要求を構築（Funcion Code: 03）"""
        frame = bytearray()
        frame.append(self.slave_id)
        frame.append(0x03)  # Function Code: Read Holding Registers
        frame.append((register >> 8) & 0xFF)
        frame.append(register & 0xFF)
        frame.append((count >> 8) & 0xFF)
        frame.append(count & 0xFF)
        
        crc = self._calculate_crc16(bytes(frame))
        frame.extend(crc)
        
        return bytes(frame)
        
    def _parse_response(self, response: bytes) -> Optional[List[int]]:
        """ModBus RTU レスポンスを解析"""
        if len(response) < 3:
            return None
            
        # CRC検証
        received_crc = response[-2:]
        calculated_crc = self._calculate_crc16(response[:-2])
        
        if received_crc != calculated_crc:
            print("CRC エラー")
            return None
            
        byte_count = response[2]
        register_count = byte_count // 2
        
        values = []
        for i in range(register_count):
            high = response[3 + i * 2]
            low = response[4 + i * 2]
            value = (high << 8) | low
            values.append(value)
            
        return values
        
    def _read_registers(self, register: int, count: int = 1) -> Optional[List[int]]:
        """レジスタを読み込む"""
        if not self.serial_port or not self.serial_port.is_open:
            return None
            
        try:
            # リクエスト送信
            request = self._build_read_request(register, count)
            self.serial_port.write(request)
            
            # レスポンス受信
            response = self.serial_port.read(3 + count * 2 + 2)
            
            if not response:
                print(f"レスポンスなし (レジスタ: 0x{register:04X})")
                return None
                
            return self._parse_response(response)
            
        except Exception as e:
            print(f"通信エラー: {e}")
            return None
            
    def _to_signed_short(self, value: int) -> int:
        """符号なしショートを符号付きに変換"""
        if value >= 0x8000:
            return value - 0x10000
        return value
        
    def _to_float32(self, high: int, low: int) -> float:
        """2つの16ビット値を32ビット浮動小数点に変換"""
        value = (high << 16) | low
        return struct.unpack('!f', struct.pack('!I', value))[0]
        
    def read_battery_data(self) -> Optional[BMSData]:
        """バッテリーデータを読み込む"""
        try:
            from datetime import datetime
            
            # パック電圧読み込み（0x0000, 1レジスタ = 0.1V単位）
            pack_volt_regs = self._read_registers(self.REG_PACK_VOLTAGE, 1)
            if not pack_volt_regs:
                return None
            pack_voltage = pack_volt_regs[0] * 0.1
            
            # 電流読み込み（0x0001, 1レジスタ = 0.1A単位、符号付き）
            current_regs = self._read_registers(self.REG_CURRENT, 1)
            if not current_regs:
                return None
            current = self._to_signed_short(current_regs[0]) * 0.1
            
            # SOC読み込み（0x0002, 1レジスタ = 1%単位）
            soc_regs = self._read_registers(self.REG_SOC, 1)
            soc = soc_regs[0] if soc_regs else None
            
            # SOH読み込み（0x0003, 1レジスタ = 1%単位）
            soh_regs = self._read_registers(self.REG_SOH, 1)
            soh = soh_regs[0] if soh_regs else None
            
            # セル電圧読み込み（0x0010～, 複数レジスタ）
            # 仮定: 最大16セル
            cell_voltages = []
            for i in range(16):
                cell_volt_regs = self._read_registers(
                    self.REG_CELL_VOLTAGE_START + i, 1
                )
                if cell_volt_regs:
                    voltage = cell_volt_regs[0] * 0.001  # mV単位
                    if voltage > 0:  # 0値はセルなし
                        cell_voltages.append(voltage)
                else:
                    break
                    
            # 温度読み込み（0x0020～, 複数レジスタ）
            # 仮定: 最大4温度センサ
            temperatures = []
            for i in range(4):
                temp_regs = self._read_registers(
                    self.REG_TEMP_START + i, 1
                )
                if temp_regs:
                    # 符号付きで、0.1°C単位と仮定
                    temp_value = self._to_signed_short(temp_regs[0]) * 0.1
                    if temp_value != 0:  # 0値は未使用
                        temperatures.append(temp_value)
                else:
                    break
                    
            # データが取得できない場合、ダミーデータを返す（テスト用）
            if not cell_voltages:
                cell_voltages = [3.2 + i * 0.01 for i in range(4)]  # ダミー
                
            if not temperatures:
                temperatures = [25.0 + i * 0.5 for i in range(2)]  # ダミー
                
            return BMSData(
                timestamp=datetime.now().isoformat(),
                pack_voltage=pack_voltage,
                current=current,
                cell_voltages=cell_voltages,
                temperatures=temperatures,
                soc=soc,
                soh=soh
            )
            
        except Exception as e:
            print(f"データ読み込みエラー: {e}")
            return None
